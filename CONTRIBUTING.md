# Contributing

1. Read [`AGENTS.md`](AGENTS.md).
2. Branch from `main` as `<type>/<topic>`; the pull request title is a Conventional Commit.
3. Set up and check:

   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -e ".[dev]"
   make full PYTHON=.venv/bin/python
   ```

4. Update `CHANGELOG.md` and the documentation that describes the change.
