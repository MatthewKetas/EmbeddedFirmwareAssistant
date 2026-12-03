# Embedded Firmware Assistant

We built a local assistant that answers hardware questions from datasheets and explains or reviews embedded C code. We measure both response time and how many expected facts or known bugs the assistant identifies.

We have implemented PDF extraction and chunking with Docling, local embedding and answer generation through Lemonade, and persistent passage storage with Qdrant. Our indexed documents and conversion cache survive restarts. Complete chat transcripts are not yet saved automatically by the RAG script.

## Our Milestone 1 results

Our evaluation record contains ten responses across five scenarios: server authentication, peripheral interfaces, custom-PCB flashing, power design, and RTOS timing. We rated the saved responses from 1 to 5 on completeness and correctness.

| Recorded condition | Responses | Mean completeness / 5 | Mean correctness / 5 |
|---|---|---|---|
| RAG | 5 | 3.6 | 3.0 |
| Without RAG | 5, including 2 partial records | 3.8 | 3.2 |

These are qualitative scores for a small recorded sample. Missing run metadata and two incomplete answers prevent a controlled performance comparison. We found both missing evidence coverage and incorrect interpretations of retrieved or supplied hardware information.

Our [RAG results summary](RAG/README.md) covers the scenario scores, model timing comparisons, repeated datasheet checks, and code review results. Our [full Milestone 1 evaluation](reading-and-background/milestone-data-collection/milestone-1.md) contains the scoring rubric, reasons for each rating, source references, prompts, and original responses.

Our project materials are also collected in [Google Drive](https://drive.google.com/drive/u/3/folders/1S25RYl8OwbaISl_hC2jNwLhn0ZIYrT5T).
