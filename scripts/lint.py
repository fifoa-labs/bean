"""Fast checks with just the Python standard library."""
import ast
from pathlib import Path
import re

for directory in ("runtime", "scripts", "benchmarks"):
    for path in Path(directory).glob("*.py"):
        ast.parse(path.read_text(), str(path))

py = Path("images/pybean")
lock = (py / "requirements.lock").read_text()
dockerfile = (py / "Dockerfile").read_text()
for requirement in (py / "requirements.in").read_text().splitlines():
    name, version = requirement.split("==")
    assert requirement + " " in lock, f"Refresh the lock for {requirement}"
    assert f"/{name}-{version}.tar.gz" in dockerfile, f"Refresh the source for {requirement}"
for block in lock.replace("\\\n", "").splitlines():
    assert re.fullmatch(r"[\w.-]+==\S+(?:\s+--hash=sha256:[\da-f]{64})+", block), block
for path in Path("images").glob("*/Dockerfile"):
    for line in path.read_text().splitlines():
        if line.startswith("FROM ") and (":" in line.split()[1] or "/" in line.split()[1]):
            assert re.search(r"@sha256:[a-f0-9]{64}\b", line), line
for workflow in Path(".github/workflows").glob("*.yml"):
    for action in re.findall(r"uses:\s*([^\s]+)", workflow.read_text()):
        assert action.startswith("./") or re.fullmatch(r"[^@]+@[a-f0-9]{40}", action), action
print("Script syntax, release inputs and workflow action pins passed.")
