"""Install the platform's checksum-locked Debian runtime updates."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.error import URLError
from urllib.request import urlopen


def download(url, archive_url):
    try:
        with urlopen(url, timeout=45) as response:
            return response.read()
    except (URLError, TimeoutError):
        with urlopen(archive_url, timeout=60) as response:
            return response.read()


def needs_install(file):
    name = subprocess.check_output(["dpkg-deb", "-f", file, "Package"], text=True).strip()
    installed = subprocess.run(["dpkg-query", "-W", "-f=" + "${Version}", name],
                               text=True, capture_output=True)
    if installed.returncode or not installed.stdout:
        return True
    pinned = subprocess.check_output(["dpkg-deb", "-f", file, "Version"], text=True).strip()
    return subprocess.run(["dpkg", "--compare-versions", installed.stdout, "lt", pinned]).returncode == 0


def install():
    arch = subprocess.check_output(["dpkg", "--print-architecture"], text=True).strip()
    files = []
    pins = Path(__file__).with_name("debian-packages.lock")
    with TemporaryDirectory() as tmp:
        for line in pins.read_text().splitlines():
            digest, url, archive_url = line.split()
            name = url.rsplit("/", 1)[1]
            if not name.endswith(f"_{arch}.deb"):
                continue
            if name.startswith("libmagic") and sys.argv[1] != "pybean":
                continue
            data = download(url, archive_url)
            if hashlib.sha256(data).hexdigest() != digest:
                raise RuntimeError(f"Checksum mismatch for {name}")
            file = Path(tmp) / name
            file.write_bytes(data)
            files.append(file)
        if not files:
            raise RuntimeError(f"No Debian packages pinned for {arch}")
        updates = [file for file in files if needs_install(file)]
        if updates:
            subprocess.run(["dpkg", "-i", *updates], check=True,
                           env={**os.environ, "DEBIAN_FRONTEND": "noninteractive"})


if __name__ == "__main__":
    install()
