"""Generate a synthetic ledger and compare the local PyBean and RustBean images."""
import argparse
import hashlib
import json
import random
import statistics
import subprocess
import tempfile
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGES = {"PyBean": "bean-local/pybean:dev", "RustBean": "bean-local/rustbean:dev"}
METRICS = {"check": "Validate ledger", "query": "BQL cash balance", "first_report": "Start to first income statement",
           "warm_report": "Warm income statement API"}
CATEGORIES = ("Food", "Transport", "Rent", "Utilities", "Travel", "Books", "Health", "Supplies")


def money(cents):
    return f"{'-' if cents < 0 else ''}{abs(cents) // 100}.{abs(cents) % 100:02}"


def generate(directory, count):
    ledger = directory / "main.beancount"
    start = date(2023, 1, 1)
    rng = random.Random(712)
    totals = {"cash": 0, "Income": 0, "Expenses": 0}
    with ledger.open("w", encoding="utf-8", newline="\n") as out:
        out.write('option "title" "Benchmark Ledger"\noption "operating_currency" "USD"\n')
        accounts = ["Assets:Cash", "Income:Salary", "Expenses:Tax", *["Expenses:" + c for c in CATEGORIES]]
        for account in accounts:
            out.write(f"{start} open {account} USD\n")
        for i in range(count):
            day = start + timedelta(days=730 * i // count)
            salary = i % 15 == 0
            amount = rng.randint(150000, 350000) if salary else rng.randint(100, 20000)
            account = "Income:Salary" if salary else "Expenses:" + CATEGORIES[i % len(CATEGORIES)]
            amount = -amount if salary else amount
            tax = amount // 13 if not salary and i % 4 == 0 else 0
            totals["Income" if salary else "Expenses"] += amount + tax
            totals["cash"] -= amount + tax
            out.write(f'\n{day} * "Synthetic payee {i % 127}" "Transaction {i + 1}"\n')
            out.write(f"  {account}  {money(amount)} USD\n")
            if tax:
                out.write(f"  Expenses:Tax  {money(tax)} USD\n")
            out.write(f"  Assets:Cash  {money(-amount-tax)} USD\n")
        out.write(f"\n{start + timedelta(days=731)} balance Assets:Cash {money(totals['cash'])} USD\n")
    (directory / "expected.json").write_text(json.dumps(totals) + "\n")
    return ledger


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def measure(ref, directory):
    raw = command("docker", "run", "--rm", "--network", "none", "--no-healthcheck", "--read-only",
                  "--tmpfs", "/tmp:rw,nosuid,nodev,mode=1777", "--cap-drop", "ALL",
                  "-v", f"{directory}:/data:ro", "-v", f"{ROOT}/benchmarks/worker.py:/bench.py:ro",
                  ref, "python", "/bench.py")
    return json.loads(raw)


def summarize(samples):
    print("\n| Workload (median) | PyBean | RustBean | Faster on this run |")
    print("| --- | ---: | ---: | --- |")
    for key, label in METRICS.items():
        medians = {}
        for engine in IMAGES:
            data = [r[key] for r in samples[engine]]
            medians[engine] = statistics.median(
                [statistics.median(requests) for requests in data] if key == "warm_report" else data)
        py, rust = medians.values()
        winner = min(medians, key=medians.get)
        factor = max(py, rust) / min(py, rust)
        result = "Tie" if py == rust else f"{winner} {factor:.2f}×"
        print(f"| {label} | {py * 1000:,.1f} ms | {rust * 1000:,.1f} ms | {result} |")


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transactions", type=positive, default=50000)
    parser.add_argument("--runs", type=positive, default=5)
    parser.add_argument("--generate-only", action="store_true", help="write the ledger without running Docker")
    args = parser.parse_args()
    directory = ROOT / "dist" / "benchmarks"
    directory.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix=f"{args.transactions}-", dir=directory))
    # The image's non-root user must be able to traverse the bind mount.
    run.chmod(0o755)
    ledger = generate(run, args.transactions)
    for path in (ledger, run / "expected.json"):
        path.chmod(0o644)
    digest = hashlib.sha256()
    with ledger.open("rb") as file:
        for chunk in iter(lambda: file.read(1 << 20), b""):
            digest.update(chunk)
    print(f"{args.transactions:,} synthetic transactions, {ledger.stat().st_size:,} bytes. Ledger: {ledger}", flush=True)
    if args.generate_only:
        return
    daemon = json.loads(command("docker", "info", "--format", "{{json .}}"))
    images = {}
    for name, ref in IMAGES.items():
        obj = json.loads(command("docker", "image", "inspect", ref))[0]
        labels = obj["Config"].get("Labels") or {}
        images[name] = {"id": obj["Id"], "architecture": obj["Architecture"], "os": obj["Os"],
                        "revision": labels.get("org.opencontainers.image.revision")}
    if images["PyBean"]["architecture"] != images["RustBean"]["architecture"]:
        raise SystemExit("Build both images for the same architecture first.")
    print(f"Docker {daemon['ServerVersion']}, {daemon['Architecture']}, {daemon['NCPU']} CPUs, "
          f"{daemon['MemTotal'] / (1 << 30):.1f} GiB; images: {images['PyBean']['architecture']}; "
          f"{args.runs} measured rounds.", flush=True)
    samples = {name: [] for name in IMAGES}
    for i in range(args.runs + 1):
        order = list(IMAGES) if i % 2 == 0 else list(reversed(IMAGES))
        for name in order:
            print(f"{'Warm-up' if not i else f'Round {i}'}: {name}", flush=True)
            sample = measure(images[name]["id"], run)
            if i:
                samples[name].append(sample)
    report = {"transactions": args.transactions, "rounds": args.runs, "bytes": ledger.stat().st_size,
              "sha256": digest.hexdigest(), "git": command("git", "-C", str(ROOT), "rev-parse", "HEAD"),
              "docker": {key: daemon.get(key) for key in ("ServerVersion", "Architecture", "NCPU", "MemTotal")},
              "images": images, "expected_cents": json.loads((run / "expected.json").read_text()), "seconds": samples}
    (run / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    summarize(samples)
    print(f"\nRaw timings: {run / 'results.json'}")


if __name__ == "__main__":
    main()
