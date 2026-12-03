# Embedded Firmware Assistant

We built a local assistant that answers hardware questions from datasheets and explains or reviews embedded C code. We measure both response time and how many expected facts or known bugs the assistant identifies.

We have implemented PDF extraction and chunking with Docling, local embedding and answer generation through Lemonade, and persistent passage storage with Qdrant. Our indexed documents and conversion cache survive restarts. Complete chat transcripts are not yet saved automatically by the RAG script.

## ESP32 demo

Follow the [UI setup](app_prototype/README.md) for dependencies. If Lemonade is off, run `lemond --host 127.0.0.1 --port 13305`. The demo uses Gemma 4 E4B, Qwen3-Embedding-8B and Qwen 3.6. From the repository root, start the API with a fresh index for each demo:

```sh
FIRMWARE_QDRANT_PATH="$(mktemp -d)" .venv/bin/python -m uvicorn app_prototype.backend.app:app --host 127.0.0.1 --port 8000
```

In a second terminal, run `npm --prefix app_prototype run dev`. Open [Hardware Copilot](http://127.0.0.1:3000) and select **ESP32**. Type `/` in the chat to see the context commands.

1. Run `/list` and ask **Can GPIO34 on the original ESP32 output LED PWM? Cite the datasheet page.** Gemma starts with the board information and an empty document index.
2. Run `/add ESP32.pdf` and wait for the indexing confirmation. Open **New chat** and repeat the question. Expand **Retrieved sources** to check where the answer came from. The datasheet's pin notes list GPIO34 as input-only.
3. Run `/code RAG/demo/esp32_pwm`, then open **New chat**. Ask **Review led_pwm.c. Check the ESP32 datasheet's pin restrictions for GPIO34, including the input-only pin notes. Can the function output LED PWM there? Cite the code line and datasheet page.** Retrieving the [demo C file](RAG/demo/esp32_pwm/led_pwm.c) routes the review to Qwen. The function configures the LEDC output on GPIO34.

Each reply shows the model, elapsed time, and clock time. Rehearse the PDF import once to cache the Docling conversion. A fresh index still embeds the PDF passages, so allow a few minutes for `/add` during the demo.

## Our Milestone 1 results

Our evaluation record contains ten responses across five scenarios: server authentication, peripheral interfaces, custom-PCB flashing, power design, and RTOS timing. We rated the saved responses from 1 to 5 on completeness and correctness.

| Recorded condition | Responses | Mean completeness / 5 | Mean correctness / 5 |
|---|---|---|---|
| RAG | 5 | 3.6 | 3.0 |
| Without RAG | 5, including 2 partial records | 3.8 | 3.2 |

These are qualitative scores for a small recorded sample. Missing run metadata and two incomplete answers prevent a controlled performance comparison. We found both missing evidence coverage and incorrect interpretations of retrieved or supplied hardware information.

Our [RAG results summary](RAG/README.md) covers the scenario scores, model timing comparisons, repeated datasheet checks, and code review results. Our [full Milestone 1 evaluation](reading-and-background/milestone-data-collection/milestone-1.md) contains the scoring rubric, reasons for each rating, source references, prompts, and original responses.

Our project materials are also collected in [Google Drive](https://drive.google.com/drive/u/3/folders/1S25RYl8OwbaISl_hC2jNwLhn0ZIYrT5T).
