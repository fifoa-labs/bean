"""Measure the public Bean commands inside one already-started container."""
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from decimal import Decimal
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

LEDGER = "/data/main.beancount"
REPORT = "http://127.0.0.1:5000/benchmark-ledger/api/income_statement"
QUERY = "SELECT sum(number) AS cash WHERE account = 'Assets:Cash'"
CLIENT = build_opener(ProxyHandler({}))
TIMEOUT = 300


def measure_cli(command, *args):
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, HOME=home, XDG_CACHE_HOME=home)
        start = time.perf_counter()
        proc = subprocess.run(["bean", command, LEDGER, *args], env=env, text=True,
                              capture_output=True, timeout=TIMEOUT)
        elapsed = time.perf_counter() - start
        if proc.returncode:
            raise RuntimeError(f"{command} failed: {proc.stdout[-1500:]} {proc.stderr[-1500:]}")
        return elapsed, proc.stdout


def fetch_report(totals):
    start = time.perf_counter()
    with CLIENT.open(REPORT, timeout=TIMEOUT) as response:
        body = response.read()
    finished = time.perf_counter()
    trees = {t["account"]: t for t in json.loads(body)["data"]["trees"]}
    for account in ("Income", "Expenses"):
        value = trees[account]["balance_children"].get("USD", "0")
        if Decimal(str(value)) != Decimal(totals[account]) / 100:
            raise ValueError(f"{account} report total differs from generated ledger: {value}")
    return start, finished


def measure_web(totals):
    with tempfile.TemporaryDirectory() as home, tempfile.TemporaryFile() as log:
        env = dict(os.environ, HOME=home, XDG_CACHE_HOME=home)
        start = time.perf_counter()
        server = subprocess.Popen(["bean", "serve", LEDGER], env=env, stdout=log, stderr=log)
        try:
            while True:
                if server.poll() is not None:
                    raise RuntimeError("Server exited during startup")
                try:
                    with socket.create_connection(("127.0.0.1", 5000), timeout=1):
                        break
                except OSError:
                    if time.perf_counter() - start > TIMEOUT:
                        raise TimeoutError("Server startup timed out")
                    time.sleep(0.025)
            _, first = fetch_report(totals)
            warmed = []
            for _ in range(5):
                begin, end = fetch_report(totals)
                warmed.append(end - begin)
            return first - start, warmed
        except Exception:
            log.seek(0)
            print(log.read()[-2500:].decode(errors="replace"), file=sys.stderr)
            raise
        finally:
            server.terminate()
            try:
                server.wait(timeout=15)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


def main():
    totals = json.loads(Path("/data/expected.json").read_text())
    check, _ = measure_cli("check")
    query, output = measure_cli("query", QUERY)
    values = re.findall(r"(?m)^\s*(-?\d+(?:\.\d+)?)\s*$", output)
    if len(values) != 1 or Decimal(values[0]) != Decimal(totals["cash"]) / 100:
        raise ValueError(f"BQL cash balance differs from generated ledger: {output}")
    first, warm = measure_web(totals)
    print(json.dumps(dict(check=check, query=query, first_report=first, warm_report=warm)))


if __name__ == "__main__":
    main()
