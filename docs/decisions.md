# Decisions

Decisions for AssistForge, numbered `AF-DEC-NNN`.

| ID | Status | Decision | Rationale |
| --- | --- | --- | --- |
| AF-DEC-001 | Approved | Owner decisions 2026-12-26: a common AI engine called AssistForge, public under the MIT licence, with packs for what each product adds | Two products need the same engine; the other forges are public under MIT too |
| AF-DEC-002 | Proposed | A pack holds no logic of the product, only thin connectors to operations that work without AI | Nothing is lost when AI is off or not installed |
| AF-DEC-003 | Proposed | Search, masking, packs and the check of numbers need nothing but Python; each service is an extra | A product uses them without downloading AI libraries |
| AF-DEC-004 | Proposed | Tools read or propose; the engine has no effect for one that changes something | A model can be misled by what it reads; a person accepts each change |
| AF-DEC-005 | Proposed | Search is the full-text index of SQLite (FTS5, bm25), not embeddings | It answers whole questions, comes with Python, sends nothing and gives the same results each time |
| AF-DEC-006 | Proposed | Private data is changed for labels only for the values the product names, and e-mail addresses | Guessing names in free text misses some and changes others; a limit that is known can be told |
| AF-DEC-007 | Approved | Owner request 2026-12-26: a model answers only about the subject of the product. Every pack and conversation declares it, and the engine gives a fixed answer to anything else | A product pays for each question and answers for what is said in its name |
| AF-DEC-008 | Proposed | The models and what they can do are asked to the service, never guessed from a name nor kept in a list here | A list ages with each new model, and a model of this computer can have any name |

## Recording a decision

1. Add the proposal in a pull request with context, alternatives and consequences.
2. Keep the status **Proposed** until the Owner confirms it.
3. Do not rewrite an approved decision; supersede it with a new row that references the old ID.
