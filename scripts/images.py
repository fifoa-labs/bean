"""Build, test and release an individual Bean image using Docker Buildx."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
PLATFORMS = ("linux/amd64", "linux/arm64")
SCANNER = "ghcr.io/aquasecurity/trivy:0.77.0@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36"


def run(*args, output=False):
    result = subprocess.run(list(map(str, args)), check=True, text=True,
                            stdout=subprocess.PIPE if output else None)
    return result.stdout.strip() if output else None


def native_platform():
    arch = run("docker", "version", "--format", "{{.Server.Arch}}", output=True)
    return "linux/" + arch


def build(image, version, platforms, *export):
    run("docker", "buildx", "build", "--platform", platforms,
        "--build-arg", "VERSION=" + version, "--build-arg",
        "REVISION=" + run("git", "rev-parse", "HEAD", output=True),
        "-f", f"images/{image}/Dockerfile", *export, ".")


def test(image, ref, platform):
    common = ["docker", "run", "--platform", platform, "--network", "none",
              "--read-only", "--tmpfs", "/tmp:rw,nosuid,nodev,mode=1777",
              "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
              "-v", f"{ROOT}/tests/fixtures:/data:ro"]
    cmd = [*common, "--rm", ref]
    ledger = "/data/main.beancount"
    run(*cmd, "check", ledger)
    bad = subprocess.run([*cmd, "check", "/data/invalid.beancount"], text=True,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if bad.returncode != 1 or "Balance failed" not in bad.stdout:
        raise ValueError(f"Invalid balance did not produce the expected error: {bad.stdout}")
    queries = [
        ("sum(number)", "Assets:Cash", r"762(?:\.0+)?"),
        ("sum(cost(position))", "Assets:Investments", r"200(?:\.0+)? USD"),
        ("convert(sum(position), 'USD', 2025-01-07)", "Assets:Investments", r"210(?:\.0+)? USD"),
    ]
    for expression, account, expected in queries:
        query = f"SELECT {expression} WHERE account = '{account}'"
        result = run(*cmd, "query", ledger, query, output=True)
        if not re.search(rf"(?m)^\s*{expected}\s*$", result):
            raise ValueError(f"Unexpected result for {query}: {result}")
    run(*cmd, "python", "-c", "import os; assert os.geteuid() != 0")
    if image == "pybean":
        run(*cmd, "python", "-c", "import beangulp, beanprice, magic; assert magic.from_buffer(b'hello')")
        run(*cmd, "bean-price", "--help", output=True)
    else:
        run(*cmd, "rledger", "--version")
        run(*cmd, "rustfava", "--version")
    smoke(common, ref)


def smoke(common, ref):
    cid = run(*common, "-d", "--health-interval=3s", "--health-start-period=5s", ref, output=True)
    try:
        for _ in range(60):
            status = run("docker", "inspect", "-f", "{{.State.Running}} {{.State.Health.Status}}", cid, output=True)
            if status == "true healthy":
                break
            if status.startswith("false"):
                raise RuntimeError("Web server exited during startup")
            time.sleep(2)
        else:
            raise RuntimeError("Web server failed its HTTP health check")
        run("docker", "exec", cid, "python", "-c",
            "from urllib.request import urlopen; "
            "assert b'Bean Acceptance Ledger' in urlopen('http://127.0.0.1:5000/',timeout=8).read()")
        run("docker", "stop", "-t", "15", cid, output=True)
        exit_code = run("docker", "inspect", "-f", "{{.State.ExitCode}}", cid, output=True)
        if exit_code != "0":
            raise RuntimeError(f"Server stopped with exit code {exit_code}")
    except BaseException:
        subprocess.run(["docker", "logs", "--tail", "60", cid])
        raise
    finally:
        run("docker", "rm", "-f", cid, output=True)


def scan(ref, platform):
    with tempfile.TemporaryDirectory() as directory:
        archive = Path(directory) / "image.tar"
        run("docker", "image", "save", "--platform", platform, "-o", archive, ref)
        run("docker", "run", "--rm", "-v", f"{archive}:/image.tar:ro",
            "-v", "bean-trivy-cache:/root/.cache/trivy", SCANNER, "image",
            "--input", "/image.tar", "--scanners", "vuln", "--severity", "HIGH,CRITICAL",
            "--ignore-unfixed", "--exit-code", "1", "--no-progress")


def inspect(ref):
    return json.loads(run("docker", "buildx", "imagetools", "inspect", "--raw", ref, output=True))


def require_new_tag(ref):
    result = subprocess.run(["docker", "buildx", "imagetools", "inspect", ref],
                            capture_output=True, text=True)
    if result.returncode == 0:
        raise ValueError(f"Release tag already exists: {ref}")
    if not re.search(r"manifest unknown|manifest_unknown|: not found\s*$|404 Not Found",
                     result.stderr, flags=re.I | re.M):
        raise RuntimeError(f"Could not check for an existing release: {result.stderr}")


def publish(image, repo, version):
    ref = f"{repo}:{version}"
    if run("git", "status", "--porcelain", output=True):
        raise ValueError("Commit packaging changes before publishing a release")
    require_new_tag(ref)
    run("cosign", "version")
    with tempfile.TemporaryDirectory() as directory:
        meta = Path(directory) / "metadata.json"
        build(image, version, ",".join(PLATFORMS), "--sbom=true", "--provenance=mode=max",
              "--metadata-file", meta, "--output",
              f"type=image,name={repo},push-by-digest=true,name-canonical=true,push=true")
        digest = json.loads(meta.read_text())["containerimage.digest"]
    artifact = f"{repo}@{digest}"
    manifests = inspect(artifact)["manifests"]
    for platform in PLATFORMS:
        matches = [m for m in manifests if m["platform"]["os"] + "/" + m["platform"]["architecture"] == platform]
        if len(matches) != 1:
            raise RuntimeError(f"Expected one manifest for {platform}")
        child = f"{repo}@{matches[0]['digest']}"
        run("docker", "pull", "--platform", platform, child)
        test(image, child, platform)
        scan(child, platform)
    key = os.environ.get("COSIGN_KEY")
    signing = ["--key", key] if key else []
    config = os.environ.get("COSIGN_SIGNING_CONFIG")
    if config:
        signing.extend(["--signing-config", config])
    run("cosign", "sign", "--yes", *signing, artifact)
    require_new_tag(ref)
    run("docker", "buildx", "imagetools", "create", "-t", ref, artifact)
    if inspect(ref) != inspect(artifact):
        raise RuntimeError(f"Published index differs from the tested index {artifact}")
    print(f"Published {ref}\nPin {artifact}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices="build build-all test scan verify push inspect versions".split())
    parser.add_argument("image", choices=("pybean", "rustbean"))
    args = parser.parse_args()
    os.chdir(ROOT)
    image = args.image
    version = (ROOT / "images" / image / "VERSION").read_text().strip()
    if not re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", version):
        raise ValueError(f"Invalid release version {version}")
    repo = os.environ.get("REGISTRY", "ghcr.io/fifoa-labs").rstrip("/") + "/" + image
    local = f"bean-local/{image}:dev"
    cmd = args.command
    if cmd == "versions":
        print(f"{image} {version}")
        inputs = ROOT / "images" / image
        for line in (inputs / "Dockerfile").read_text().splitlines():
            if line.startswith("FROM ") and "@sha256:" in line:
                print(line.split()[1])
        if image == "pybean":
            print((inputs / "requirements.in").read_text().strip())
        return
    if cmd == "push":
        publish(image, repo, version)
    elif cmd == "inspect":
        run("docker", "buildx", "imagetools", "inspect", f"{repo}:{version}")
    elif cmd == "build-all":
        Path("dist").mkdir(exist_ok=True)
        build(image, version, ",".join(PLATFORMS), "--output", f"type=oci,dest=dist/{image}.tar")
    else:
        platform = os.environ.get("PLATFORM") or native_platform()
        if platform not in PLATFORMS:
            raise ValueError(f"Unsupported platform {platform}")
        if cmd in ("build", "verify"):
            build(image, version, platform, "--load", "-t", local)
        if cmd in ("test", "verify"):
            test(image, local, platform)
        if cmd in ("scan", "verify"):
            scan(local, platform)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, subprocess.CalledProcessError, OSError) as error:
        sys.exit(str(error))
