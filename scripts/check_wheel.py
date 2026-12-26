"""Build the wheel, install it alone and use what works without AI."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
USED = """
from assistforge.masking import Mask, Private
from assistforge.numbers import trace_numbers
from assistforge.packs import pack_names
from assistforge.passages import from_markdown
from assistforge.search import Index
from assistforge.services import Choice, ServiceName
hits = Index(from_markdown("help", "# Import\\nBring a workbook.")).search("How do I import it?")
assert hits[0].passage.title == "help: Import"
assert Mask([Private("CLIENT", "Ana")]).mask("Ana") == "[CLIENT_1]"
assert Choice(ServiceName.OLLAMA, "small").runs_here
assert pack_names() == ()
try:
    import assistforge.chat
except ImportError:
    print("check-wheel: works without AI installed")
"""


def main() -> int:
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder)
        build = [sys.executable, "-m", "pip", "wheel", "--no-deps", "-q", "-w", folder, str(ROOT)]
        subprocess.run(build, check=True)
        wheel = next(out.glob("assistforge-*.whl"))
        venv.create(out / "alone", with_pip=False)
        scripts = "Scripts" if sys.platform == "win32" else "bin"
        python = out / "alone" / scripts / "python"
        target = subprocess.run(
            [python, "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--no-deps", "-q", "-t", target, wheel],
            check=True,
        )
        return subprocess.run([python, "-c", USED], check=False, cwd=folder).returncode


if __name__ == "__main__":
    raise SystemExit(main())
