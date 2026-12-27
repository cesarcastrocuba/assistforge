# Changelog

## [0.1.0] - 2026-12-27

- Conversations with a model of any service, with a closed list of tools and a limit for each
  question.
- Answers only about the subject that each product declares.
- The same tools for an assistant from outside, by MCP.
- Files with their real page numbers, also when only some pages are attached.
- Tables of pictures.
- Search with whole questions and citations, without AI.
- Private data changed for labels before it is sent.
- The numbers of an answer that have no source.
- `scripts/ask_real.py` tries a real model: it asks for the key without showing it, and also checks
  that the model reads with a tool and goes on with a conversation.
- A model on this computer has 20 minutes for each thing it writes, and a service 3.
- A model is told to use the tools again in each question of a conversation.
- Packs, found by entry point.
