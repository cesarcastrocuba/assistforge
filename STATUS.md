# Status

| Item | State |
| --- | --- |
| Release | `0.1.0`, the first one; the [releases page](https://github.com/cesarcastrocuba/assistforge/releases) says if it is out |
| Next release | `0.2.0`: the models of a service, and the effort |
| Done | Conversations kept to a subject, tools by MCP, tables of pictures, search with citations, masking, check of numbers, packs |
| Tested with | `qwen3.5:4b` with Ollama on Windows (2026-12-27): 14 of 14 good, the 8 out of the subject declined. Before the model was told to use the tools again, it answered once without looking. **No service on the internet has answered yet** |
| Callers | None yet |

## Next actions

1. Ask a real model of each service on the internet (`scripts/ask_real.py`).
2. The first product uses it, with its pack.
3. The pack for books.
