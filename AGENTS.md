# Agent and contributor instructions

These rules apply to every contributor, human or AI, whatever tool or model is used. Status lives
only in [`STATUS.md`](STATUS.md); decisions live only in [`docs/decisions.md`](docs/decisions.md).

## Mission

Maintain AssistForge, the common AI engine of the forges: any model, closed lists of tools,
search with citations and private data masked. What a product knows stays in its pack.

## Workflow

1. Read `STATUS.md` and `docs/decisions.md`.
2. Branch from `main` as `<type>/<topic>`; the pull request title is a Conventional Commit.
3. Run `make check` (and `make full` before handoff) and record the results in the pull request.
4. The Owner merges and approves releases. An implementer never reviews or merges their own work.

## Rules

- AssistForge imports no forge and names no product in its code (`tests/test_boundary.py`).
- A module that works without AI imports only the standard library (the same test).
- A tool reads or proposes. Never add an effect for one that changes something.
- Nothing is sent but to the address of the service chosen, and a failure never repeats the words
  of the service.
- What the engine cannot guarantee is said in `docs/architecture.md`, not left out.
- Tests ask no real service. Never invent results; report the commands actually run.
- No secrets, personal data or material of a private product. Examples use an invented shop.
- Code and documentation are written in English.
