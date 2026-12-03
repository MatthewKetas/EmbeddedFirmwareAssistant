import json
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch

import httpx
from fastapi.testclient import TestClient
from openai import APIConnectionError

from app_prototype.backend.app import app, rag


BOARD_XML = b"""<device xmlns="urn:example:svd">
  <name>Demo Board</name><version>1</version>
  <peripherals><peripheral><name>GPIO_TEST</name><baseAddress>0x4000</baseAddress>
    <registers><register><name>MODE_TEST</name><addressOffset>0x04</addressOffset></register></registers>
  </peripheral></peripherals>
</device>"""


class LocalAppTests(unittest.TestCase):
    def test_board_import_persists_and_grounds_chat_with_history(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(rag.board_map, "DB_PATH", Path(directory, "boards.sqlite")),
            patch.object(rag, "QDRANT_PATH", Path(directory, "qdrant")),
            patch.object(rag, "open_chat_stream") as open_stream,
        ):
            stream = MagicMock()
            open_stream.return_value = (stream, 0, {})
            stream.__enter__.return_value = [
                MagicMock(choices=[MagicMock(delta=MagicMock(content=text))])
                for text in ("Re", "ply")
            ]

            with TestClient(app, base_url="http://localhost") as client:
                self.assertEqual(client.post("/api/boards", files={"file": ("invalid.xml", b"<not-svd/>")}).status_code, 422)
                self.assertEqual(client.post("/api/boards", files={"file": ("dtd.xml", b"<!DOCTYPE device><device/>")}).status_code, 422)
                uploaded = client.post("/api/boards", files={"file": ("board.xml", BOARD_XML)},
                                       headers={"Origin": "http://127.0.0.1:3000"})
                self.assertEqual(uploaded.status_code, 200, uploaded.text)
                board = uploaded.json()
                self.assertEqual(client.post("/api/boards", files={"file": ("board.xml", BOARD_XML)}).json(), board)
                changed = BOARD_XML.replace(b"0x04", b"0x08")
                self.assertEqual(client.post("/api/boards", files={"file": ("board.xml", changed)}).status_code, 422)
                rejected = client.post("/api/boards", files={"file": ("board.xml", BOARD_XML)},
                                       headers={"Origin": "https://example.test"})
                self.assertEqual(rejected.status_code, 403)

            with TestClient(app, base_url="http://localhost") as client:
                self.assertIn(board, client.get("/api/boards").json())
                self.assertEqual(client.get("/api/health").json(), {
                    "status": "healthy", "models": {"datasheet": rag.LEXICAL_MODEL, "code": rag.CODE_MODEL},
                })
                history = [{"role": "user", "content": "first question"}, {"role": "assistant", "content": "first answer"}]
                response = client.post("/api/chat", json={
                    "board_id": board["id"], "prompt": "What is MODE_TEST?",
                    "history": history * (rag.HISTORY_TURNS + 1),
                })
                self.assertEqual([json.loads(line) for line in response.text.splitlines()], [
                    {"text": "Re"}, {"text": "ply"}, {"done": True, "model": rag.LEXICAL_MODEL, "sources": []},
                ])
                messages, model = open_stream.call_args.args
                self.assertEqual(model, rag.LEXICAL_MODEL)
                self.assertEqual(messages[:-1], history * rag.HISTORY_TURNS)
                self.assertIn("GPIO_TEST.MODE_TEST, offset 0x04", messages[-1]["content"])


    def test_context_commands_add_board_context_without_running_chat(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(rag.board_map, "DB_PATH", Path(directory, "boards.sqlite")),
            patch.object(rag, "QDRANT_PATH", Path(directory, "qdrant")),
            patch.object(rag, "open_chat_stream") as open_stream,
            TestClient(app, base_url="http://localhost") as client,
        ):
            def command(prompt, board_id="esp-32"):
                return client.post("/api/chat", json={"prompt": prompt, "board_id": board_id})

            self.assertIn("No documents or code", command("/list").text)
            self.assertEqual(command("/add ../../README.md").status_code, 422)
            self.assertEqual(command("/code ..").status_code, 422)

            def ingest(path, board_id):
                self.assertEqual(Path(path).name, "ESP32.pdf")
                rag.ensure_collection()
                rag.qdrant.upsert(rag.COLLECTION, [rag.PointStruct(
                    id=1, vector=[1.0] * rag.EMBED_DIM,
                    payload={"source": Path(path).name, "board_id": board_id, "text": "PDF passage"},
                )])
                return 1

            with patch.object(rag, "ingest", side_effect=ingest):
                self.assertIn("Indexed 1 passages from ESP32.pdf", command("/add ESP32.pdf").text)
            self.assertIn("ESP32.pdf", command("/list").text)
            self.assertNotIn("ESP32.pdf", command("/list", "arduino-uno").text)
            self.assertIn("Saved led_gpio", command("/remember led_gpio=GPIO25").text)
            self.assertIn("led_gpio = GPIO25", rag.board_map.context("esp-32", "LED"))
            open_stream.assert_not_called()


class ModelPreparationTests(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(ExitStack())
        directory = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(patch.object(rag, "QDRANT_PATH", Path(directory, "qdrant")))
        sdk = stack.enter_context(patch.object(rag, "OpenAI")).return_value.__enter__.return_value
        self.list_models = sdk.models.list
        self.list_models.return_value = [
            SimpleNamespace(id=model) for model in (rag.EMBED_MODEL, rag.LEXICAL_MODEL, rag.CODE_MODEL)
        ]
        self.load = stack.enter_context(patch.object(rag.httpx, "post"))
        self.load.return_value = httpx.Response(200, json={"status": "success"})
        self.api = stack.enter_context(TestClient(app, base_url="http://localhost"))

    def test_prepares_embedding_and_default_chat_with_the_configured_options(self):
        response = self.api.post("/api/models/prepare", headers={"Origin": "http://127.0.0.1:3000"})

        self.assertEqual(response.json(), {"status": "ready"})
        self.list_models.assert_called_once_with(timeout=5)
        self.assertEqual(self.load.call_args_list, [
            call(f"{rag.BASE_URL}/load", json={"model_name": rag.EMBED_MODEL}, timeout=120),
            call(f"{rag.BASE_URL}/load", json={
                "model_name": rag.LEXICAL_MODEL,
                "ctx_size": rag.MODEL_OPTIONS[rag.LEXICAL_MODEL]["ctx_size"],
            }, timeout=120),
        ])

    def test_missing_embedding_model_does_not_prevent_warming_chat_or_retrying(self):
        self.list_models.return_value = [SimpleNamespace(id=rag.LEXICAL_MODEL)]
        response = self.api.post("/api/models/prepare")

        self.assertEqual(response.status_code, 503)
        self.assertIn(rag.EMBED_MODEL, response.json()["detail"])
        self.assertEqual(self.load.call_count, 1)
        self.assertEqual(self.load.call_args.kwargs["json"]["model_name"], rag.LEXICAL_MODEL)

        self.list_models.return_value.append(SimpleNamespace(id=rag.EMBED_MODEL))
        self.assertEqual(self.api.post("/api/models/prepare").json(), {"status": "ready"})

    def test_reports_connection_and_model_load_failures(self):
        self.list_models.side_effect = APIConnectionError(request=httpx.Request("GET", f"{rag.BASE_URL}/models"))
        response = self.api.post("/api/models/prepare")

        self.assertEqual(response.status_code, 503)
        self.assertIn(rag.BASE_URL, response.json()["detail"])
        self.load.assert_not_called()

        self.list_models.side_effect = None
        self.load.side_effect = [
            httpx.Response(200, json={"status": "success"}),
            httpx.Response(500, json={"error": "Failed to allocate model"}),
        ]
        response = self.api.post("/api/models/prepare")

        self.assertEqual(response.status_code, 503)
        self.assertIn(rag.LEXICAL_MODEL, response.json()["detail"])
        self.assertIn("Failed to allocate model", response.json()["detail"])
