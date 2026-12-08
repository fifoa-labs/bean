"""Report upstream updates. RustFava sets the compatible native CLI version."""
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen


def read(url):
    with urlopen(Request(url, headers={"User-Agent": "fifoa-bean-update-check"}), timeout=30) as result:
        return result.read()


def report(name, pinned, available):
    print(f"{name:15} {pinned:12} -> {available:12} " + ("current" if pinned == available else "update available"))


for line in Path("images/pybean/requirements.in").read_text().splitlines():
    name, version = line.split("==")
    upstream = json.loads(read(f"https://pypi.org/pypi/{name}/json"))["info"]["version"]
    report(name, version, upstream)
dockerfile = Path("images/rustbean/Dockerfile").read_text()
latest = json.loads(read("https://api.github.com/repos/rustledger/rustfava/releases/latest"))["tag_name"]
report("rustfava", re.search(r"/rustfava:([^@]+)@", dockerfile)[1], latest.lstrip("v"))
engine = read(f"https://raw.githubusercontent.com/rustledger/rustfava/{latest}/src/rustfava/rustledger/engine.py").decode()
report("rledger", re.search(r"/rustledger:([^@]+)@", dockerfile)[1],
       re.search(r'^RUSTLEDGER_VERSION = "v([^"]+)"', engine, re.M)[1])
