"""Local web API for the firmware assistant."""

import json
import logging
import sys
import xml.etree.ElementTree as ET
from contextlib import asynccontextmanager, closing
from pathlib import Path
from threading import Lock
from typing import Literal

from defusedxml.common import DefusedXmlException
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response, StreamingResponse
from openai import APIConnectionError, APIStatusError, OpenAIError
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from RAG import rag

REPO_ROOT = rag.SCRIPT_DIR.parent
MAX_BOARD_BYTES = 16 * 1024 * 1024
FRONTEND_ORIGINS = {
    f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (3000, 4173)
}
chat_lock = Lock()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app):
    with (
        rag.OpenAI(base_url=rag.BASE_URL, api_key=rag.API_KEY, timeout=180, max_retries=0) as client,
        closing(rag.QdrantClient(path=rag.QDRANT_PATH, force_disable_check_same_thread=True)) as library,
    ):
        rag.client, rag.qdrant = client, library
        try:
            yield
        finally:
            rag.client = rag.qdrant = None


app = FastAPI(title="Hardware Copilot", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]"])


@app.middleware("http")
async def local_writes_only(request: Request, call_next):
    origin = request.headers.get("origin")
    if request.method == "POST" and origin and origin not in FRONTEND_ORIGINS:
        return JSONResponse({"detail": "Open the local frontend to use this API."}, status_code=403)
    return await call_next(request)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    board_id: str
    prompt: str
    history: list[ChatMessage] = Field(default_factory=list)


class RegisterCalcRequest(BaseModel):
    register: str
    fields: dict[str, int]


@app.get("/api/health")
def health_check():
    return {"status": "healthy", "models": {"datasheet": rag.LEXICAL_MODEL, "code": rag.CODE_MODEL}}


@app.post("/api/models/prepare")
def prepare_models():
    errors = []
    with chat_lock:
        try:
            installed = {model.id for model in rag.client.models.list(timeout=5)}
        except APIConnectionError as exc:
            raise HTTPException(503, f"Could not reach Lemonade at {rag.BASE_URL}. Start Lemonade and retry.") from exc
        except OpenAIError as exc:
            raise HTTPException(503, f"Could not list Lemonade models: {str(exc)[:300]}") from exc

        for model in (rag.EMBED_MODEL, rag.LEXICAL_MODEL):
            if model not in installed:
                errors.append(f"{model} is missing from Lemonade. Download or import it in Lemonade.")
                continue
            try:
                rag.load_model(model)
            except rag.ModelLoadError as exc:
                errors.append(str(exc))

    if errors:
        raise HTTPException(503, " ".join(errors))
    return {"status": "ready"}


@app.get("/api/boards")
def list_boards():
    return rag.board_map.list_boards()


@app.post("/api/boards")
def upload_board(file: UploadFile):
    data = file.file.read(MAX_BOARD_BYTES + 1)
    if len(data) > MAX_BOARD_BYTES:
        raise HTTPException(413, "Board XML must be 16 MB or smaller.")
    try:
        return rag.board_map.import_board(data)
    except (ET.ParseError, DefusedXmlException, LookupError) as exc:
        raise HTTPException(422, "Choose a valid CMSIS-SVD XML file without a DTD.") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def context_path(root: Path, argument: str) -> Path:
    path = (root / argument.strip().strip("\"'")).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Choose a path inside the allowed directory for this command.")
    return path


def run_context_command(prompt: str, board_id: str) -> str:
    command, *arguments = prompt.split(maxsplit=1)
    argument = arguments[0].strip() if arguments else ""
    match command.lower():
        case "/add":
            path = context_path(rag.DOCS_DIR, argument)
            if not path.is_file() or path.suffix.lower() != ".pdf":
                raise ValueError("Usage: /add <PDF filename in RAG/datasheets>")
            count = rag.ingest(str(path), board_id)
            if count == 0:
                raise ValueError(f"No text could be indexed from {path.name}.")
            return f"Indexed {count} passages from {path.name} for this board."
        case "/code":
            path = context_path(REPO_ROOT, argument)
            if not argument or not path.is_dir():
                raise ValueError("Usage: /code <directory inside the repository>")
            source = rag.ingest_code(str(path), board_id)
            if source not in rag.list_sources(board_id=board_id):
                raise ValueError(f"No C or header files could be indexed from {path.relative_to(REPO_ROOT)}.")
            return f"Indexed C sources from {path.relative_to(REPO_ROOT)} for this board."
        case "/list":
            sources = rag.list_sources(board_id=board_id)
            names = [str(Path(source).relative_to(REPO_ROOT)) if Path(source).is_relative_to(REPO_ROOT) else source
                     for source in sources]
            return "Indexed for this board:\n" + "\n".join(names) if names else "No documents or code are indexed for this board."
        case "/remember":
            key = rag.board_map.save_fact(board_id, argument)
            return f"Saved {key} for this board."
        case "/help":
            return ("/add <PDF> — index a file from RAG/datasheets\n"
                    "/code <directory> — index C sources inside this repository\n"
                    "/list — show indexed sources for this board\n"
                    "/remember key=value — save a confirmed board fact")
        case _:
            raise ValueError("Unknown command. Type /help or open the command menu.")


@app.post("/api/chat")
def chat_endpoint(req: ChatRequest):
    if not req.prompt.strip():
        raise HTTPException(422, "Enter a message.")
    if not any(board["id"] == req.board_id for board in rag.board_map.list_boards()):
        raise HTTPException(404, "This board is missing from the local board database.")

    prompt_text = req.prompt.strip()
    if prompt_text.startswith("/") and not prompt_text.startswith("//"):
        try:
            with chat_lock:
                result = run_context_command(prompt_text, req.board_id)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except (OpenAIError, RuntimeError, OSError) as exc:
            logger.exception("Context command failed")
            raise HTTPException(502, f"Context command failed: {str(exc)[:400]}") from exc
        return Response(json.dumps({"text": result}) + '\n{"done": true}\n', media_type="application/x-ndjson")

    def generate():
        model = rag.EMBED_MODEL
        try:
            history = rag.recent([message.model_dump() for message in req.history])
            board_context = rag.board_map.context(req.board_id, req.prompt)
            # Keep another request from switching the loaded model during a reply.
            with chat_lock:
                hits = rag.retrieve(req.prompt, board_id=req.board_id)
                if rag.pick_model(hits) == rag.CODE_MODEL:
                    hits = rag.fit_code_context(req.prompt, hits, history, board_context)
                prompt = req.prompt
                if hits or board_context:
                    prompt = rag.build_rag_prompt(prompt, hits, board_context)
                messages = [*history, {"role": "user", "content": prompt}]
                model = rag.pick_model(hits)
                stream, _, _ = rag.open_chat_stream(messages, model)
                with stream as chunks:
                    for chunk in chunks:
                        if chunk.choices and (text := chunk.choices[0].delta.content):
                            yield json.dumps({"text": text}) + "\n"
            sources = list(dict.fromkeys(rag.source_label(hit.payload) for hit in hits))
            yield json.dumps({"done": True, "model": model, "sources": sources}) + "\n"
        except (OpenAIError, RuntimeError, OSError) as exc:
            logger.exception("Local chat failed")
            if isinstance(exc, rag.ModelLoadError):
                detail = str(exc)
            elif isinstance(exc, APIConnectionError):
                detail = f"Could not reach Lemonade at {rag.BASE_URL} while using {model}."
            elif isinstance(exc, APIStatusError):
                detail = f"Lemonade could not run {model} (HTTP {exc.status_code}): {exc.message[:300]}"
            else:
                detail = "Could not complete the local reply. Check the Python API log for details."
            yield json.dumps({"error": detail}) + "\n"

    return StreamingResponse(generate(), media_type="application/x-ndjson")


@app.post("/api/index-svd")
async def parse_svd_file(file: UploadFile = File(...)):
    """Parses CMSIS-SVD XML files into structured register maps & bitfields"""
    content = await file.read()
    root = ET.fromstring(content)
    peripherals = []
    
    for periph_elem in root.findall(".//peripheral"):
        name = periph_elem.findtext("name", "")
        base_addr = periph_elem.findtext("baseAddress", "0x00000000")
        desc = periph_elem.findtext("description", "")
        registers = []
        
        for reg_elem in periph_elem.findall(".//register"):
            r_name = reg_elem.findtext("name", "")
            r_offset = reg_elem.findtext("addressOffset", "0x0")
            r_reset = reg_elem.findtext("resetValue", "0x0")
            fields = []
            
            for field_elem in reg_elem.findall(".//field"):
                f_name = field_elem.findtext("name", "")
                f_offset = int(field_elem.findtext("bitOffset", "0"))
                f_width = int(field_elem.findtext("bitWidth", "1"))
                fields.append({
                    "name": f_name,
                    "bitStart": f_offset,
                    "bitEnd": f_offset + f_width - 1,
                    "access": field_elem.findtext("access", "RW"),
                    "description": field_elem.findtext("description", "")
                })
            
            registers.append({
                "name": r_name,
                "offset": r_offset,
                "resetValue": r_reset,
                "fields": fields
            })
            
        peripherals.append({
            "name": name,
            "baseAddress": base_addr,
            "description": desc,
            "registers": registers
        })
        
    return {"peripherals": peripherals, "count": len(peripherals)}

@app.post("/api/registers/calculate")
def calculate_register(req: RegisterCalcRequest):
    """Calculates composite 32-bit register value from named bitfields"""
    total_value = 0
    breakdown = {}
    for name, val in req.fields.items():
        total_value |= val
        breakdown[name] = f"0x{val:08X}"
    return {
        "register": req.register,
        "hex_value": f"0x{total_value:08X}",
        "decimal_value": total_value,
        "binary_string": f"{total_value:032b}",
        "breakdown": breakdown
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
