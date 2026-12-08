"""Install the platform's checksum-locked Debian runtime updates."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen


def install():
    arch = subprocess.check_output(["dpkg", "--print-architecture"], text=True).strip()
    files = []
    pins = Path(__file__).with_name("debian-packages.lock")
    with TemporaryDirectory() as tmp:
        for line in pins.read_text().splitlines():
            digest, url = line.split()
            name = url.rsplit("/", 1)[1]
            if not name.endswith(f"_{arch}.deb"):
                continue
            if name.startswith("libmagic") and sys.argv[1] != "pybean":
                continue
            with urlopen(url, timeout=60) as response:
                data = response.read()
            if hashlib.sha256(data).hexdigest() != digest:
                raise RuntimeError(f"Checksum mismatch for {name}")
            file = Path(tmp) / name
            file.write_bytes(data)
            files.append(file)
        if not files:
            raise RuntimeError(f"No Debian packages pinned for {arch}")
        subprocess.run(["dpkg", "-i", *files], check=True,
                       env={**os.environ, "DEBIAN_FRONTEND": "noninteractive"})


if __name__ == "__main__":
    install()
