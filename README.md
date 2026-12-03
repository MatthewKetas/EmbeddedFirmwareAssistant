# Embedded Firmware Assistant

A dedicated firmware assistant built to understand datasheets and codebases with its own dedicated knowledge base.

## Running the UI

Follow the [UI setup](app_prototype/README.md) for dependencies. If Lemonade is off, run `lemond --host 127.0.0.1 --port 13305`. The UI uses Gemma 4 E4B, Qwen3-Embedding-8B and Qwen 3.6.

From the repository root, start the Python API in one terminal:

```sh
source .venv/bin/activate
python -m uvicorn app_prototype.backend.app:app --host 127.0.0.1 --port 8000
```

Then start Vite from the repository root in a second terminal:

```sh
npm --prefix app_prototype run dev
```

Open [Hardware Copilot](http://127.0.0.1:3000).

## ESP32 demo

For a fresh demo, use this API command in the first terminal. It starts with an empty index each time:

```sh
FIRMWARE_QDRANT_PATH="$(mktemp -d)" .venv/bin/python -m uvicorn app_prototype.backend.app:app --host 127.0.0.1 --port 8000
```

Start the UI as above and select **ESP32**. Type `/` in the chat to see the context commands.

1. Run `/list` and ask **Can GPIO34 on the original ESP32 output LED PWM? Cite the datasheet page.** Gemma starts with the board information and an empty document index.
2. Run `/add ESP32.pdf` and wait for the indexing confirmation. Open **New chat** and repeat the question. Expand **Retrieved sources** to check where the answer came from. The datasheet's pin notes list GPIO34 as input-only.
3. Run `/code RAG/demo/esp32_pwm`, then open **New chat**. Ask **Review led_pwm.c. Check the ESP32 datasheet's pin restrictions for GPIO34, including the input-only pin notes. Can the function output LED PWM there? Cite the code line and datasheet page.** Retrieving the [demo C file](RAG/demo/esp32_pwm/led_pwm.c) routes the review to Qwen. The function configures the LEDC output on GPIO34.

Each reply shows the model, elapsed time, and clock time. Rehearse the PDF import once to cache the Docling conversion. A fresh index still embeds the PDF passages, so allow a few minutes for `/add` during the demo.

## Project results

See the [RAG results summary](RAG/README.md) for model timing, datasheet checks, and code review results. The [Milestone 1 evaluation](reading-and-background/milestone-data-collection/milestone-1.md) includes the prompts, original responses, and scoring rubric.
