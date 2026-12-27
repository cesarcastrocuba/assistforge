# Status

| Item | State |
| --- | --- |
| Release | None yet; `0.1.0` is in preparation |
| Done | Conversations kept to a subject, tools by MCP, tables of pictures, search with citations, masking, check of numbers, packs |
| Tested with | `qwen3.5:4b` with Ollama on Windows (2026-12-27): 13 of 14 good, the 8 out of the subject declined. It answered once without its tool; the change for that has not been tried with a real model. **No service on the internet has answered yet** |
| Callers | None yet |

## Next actions

1. Ask a real model of each service on the internet (`scripts/ask_real.py`).
2. The first product uses it, with its pack.
3. Release `0.1.0`.
4. The pack for books.
