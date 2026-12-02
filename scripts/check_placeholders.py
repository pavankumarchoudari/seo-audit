"""Run before every submission: fails if any doc still contains TODO(YOU) or template text."""
import pathlib
import re
import sys

PATTERNS = [r"TODO\(YOU\)", r"\[EDIT", r"\[Add ", r"Record the actual", r"Replace this", r"lorem ipsum"]
root = pathlib.Path(__file__).resolve().parent.parent
problems = []
for path in root.rglob("*.md"):
    if any(part in (".venv", "venv", "node_modules") for part in path.parts):
        continue
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if any(re.search(p, line, re.IGNORECASE) for p in PATTERNS):
            problems.append(f"{path.relative_to(root)}:{n}: {line.strip()}")
print("\n".join(problems) if problems else "No placeholders left.")
sys.exit(1 if problems else 0)
