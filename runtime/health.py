"""Follow the redirect to the ledger page and check the local HTTP response."""
from http.client import HTTPException
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

try:
    client = build_opener(ProxyHandler({}))
    with client.open("http://127.0.0.1:5000/", timeout=4) as response:
        if response.status != 200 or not response.read(1):
            raise SystemExit(1)
except (OSError, URLError, HTTPException):
    raise SystemExit(1)
