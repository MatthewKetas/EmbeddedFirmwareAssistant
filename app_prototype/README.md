# Hardware Copilot

Run the Stitch frontend and the Python firmware assistant locally. Use Node.js 22.12 or newer and the Python environment you use for `RAG/rag.py`.

1. Start Lemonade on port 13305. Download or import `Gemma-4-E4B-it-GGUF`, `Qwen3-Embedding-8B-GGUF` and, for code questions, `Qwen3.6-35B-A3B-GGUF` into Lemonade.
2. From the repository root, start the Python API.

   ```sh
   .venv/bin/python -m pip install -r app_prototype/backend/requirements.txt
   .venv/bin/python -m uvicorn app_prototype.backend.app:app --host 127.0.0.1 --port 8000
   ```

3. In a second terminal, from the repository root, start the frontend.

   ```sh
   cd app_prototype
   npm ci
   npm run dev
   ```

4. Open [Hardware Copilot on localhost](http://127.0.0.1:3000). Pick a project or create a named project for any installed board. Use **New chat** for a separate conversation and the **+** by **Projects** to import a CMSIS-SVD `.xml` or `.svd` file.

Opening the UI warms the configured embedding model and Gemma for datasheet and general questions. The chat loads Qwen when retrieved passages include code. Lemonade defaults to one resident chat model, so switching between Gemma and Qwen can take time. If startup reports a missing model or an unavailable server, fix it in Lemonade and select **Retry model loading**.

Projects and conversations are kept in the open page and reset on reload. Boards and their register definitions are saved in the existing SQLite board database and appear again the next time you open the app.

Type `/` in the chat to open the context menu. Use `/add ESP32.pdf` to index a PDF from `RAG/datasheets`, `/code <directory>` to index C sources in this repository, `/list` to see indexed sources for the selected board, or `/remember key=value` to save a confirmed board fact. The API shares its local index with the terminal assistant. Run one process at a time when using the terminal assistant against the same index.

See the [ESP32 demo](../README.md#esp32-demo) for a clean-index launch and the prompts to try.
