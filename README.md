# Bean

Run a Beancount ledger with Docker. One public repository builds two
independently versioned images for Linux AMD64 and ARM64.

| Image | Web interface | Validation and queries |
| --- | --- | --- |
| `ghcr.io/fifoa-labs/pybean` | Fava | Beancount v3 and Beanquery, with Beanprice and Beangulp |
| `ghcr.io/fifoa-labs/rustbean` | RustFava | RustLedger CLI and the matching WASM engine used by RustFava |

## Open your ledger

Version 0.1.0 of both images is publicly available on GHCR. Pull either image
without signing in:

```bash
docker pull ghcr.io/fifoa-labs/pybean:0.1.0
docker pull ghcr.io/fifoa-labs/rustbean:0.1.0
```

From the directory containing `main.beancount` and its includes, run the
following. For a local development build, substitute
`bean-local/pybean:dev` or `bean-local/rustbean:dev` for the registry image.

```bash
docker run --rm -p 127.0.0.1:5000:5000 \
  -v "$PWD:/data:ro" \
  ghcr.io/fifoa-labs/pybean:0.1.0 /data/main.beancount
```

Open <http://127.0.0.1:5000>. Replace `pybean` with `rustbean` to use
RustFava. Mount the entire ledger directory so relative includes resolve.
The filename argument defaults to `/data/main.beancount`. On macOS, AirPlay
or another local service can occupy port 5000. If the browser returns a 403,
try `-p 127.0.0.1:5555:5000` and open <http://127.0.0.1:5555>.

```bash
docker run --rm -v "$PWD:/data:ro" ghcr.io/fifoa-labs/pybean:0.1.0 check /data/main.beancount
docker run --rm -v "$PWD:/data:ro" ghcr.io/fifoa-labs/rustbean:0.1.0 \
  query /data/main.beancount "SELECT account, sum(position) GROUP BY account"
```

Use native commands for engine-specific options, e.g. `rledger --help`,
`bean-price --help`, or `python /data/my_importer.py --help` in PyBean.
The Python and Rust implementations have different plugin and BQL support.
Compare a known balance and check your own plugins before switching engines.

## Run with Compose

```bash
LEDGER_DIR="$PWD/tests/fixtures" docker compose -f examples/compose.yaml up -d
docker compose -f examples/compose.yaml logs -f
docker compose -f examples/compose.yaml down
```

Set `LEDGER_DIR` to the absolute directory containing your own ledger.
Set `BEAN_IMAGE=ghcr.io/fifoa-labs/rustbean` and `BEAN_VERSION` to select a
RustBean release. The example binds to loopback, runs as numeric UID/GID
65532, drops capabilities, mounts the root filesystem and ledger read-only,
and provides a writable temporary filesystem. Give that UID or a suitable
group read/traverse permission on the ledger directory. For another UID/GID,
set Compose `user` or Docker `--user`.

For intentional edits, set `BEAN_READ_ONLY=0` **and** make the ledger bind
mount writable to the chosen UID. Back up the entire host ledger directory,
including documents and includes, before enabling edits or upgrading.
Restoring the data means restoring that directory from backup. To roll back
the software, select the previous image digest and recreate the service.
For access beyond localhost, put the service behind an authenticating
reverse proxy or an identity-protected tunnel. Apply access control to every
route, including API and static endpoints.

## Local development

Use GNU Make, Python 3.9+, Docker with API 1.48+ (Docker Engine 28+), Compose
v2 and Buildx. A Buildx builder with the docker-container driver supports
OCI exports, SBOM generation and provenance. To create one if needed, run
`docker buildx create --name bean-builder --driver docker-container --use`
and `docker buildx inspect --bootstrap`. Multi-platform builds and release
validation need both platforms executable through native nodes or emulation.
Docker Desktop includes emulation on Apple Silicon.

```bash
make install
make pre-push
make build
make test
make scan
make verify IMAGE=rustbean
make build IMAGE=pybean PLATFORM=linux/amd64
make build-all IMAGE=pybean
make versions
```

`make build` loads native images under `bean-local/<image>:dev`. `make test`
exercises those already built images. `make verify` rebuilds, tests, then
scans. The fixture covers includes, currencies, a priced holding, a lot cost,
an expected cash balance, and a deliberately failing assertion. Each image
also serves the ledger over HTTP with networking disabled except for
loopback. CI runs this on native AMD64 and ARM64 runners. Packaging changes also
rehearse a multi-platform release in a disposable registry, including signature
verification and a second push that must refuse the existing version. `make build-all`
exports an OCI archive under `dist/`. Omitting `IMAGE` selects both images.

## Benchmark PyBean and RustBean

From the repository root, run:

```bash
make build
make benchmark                               # 50,000 transactions, 5 measured rounds
make benchmark TRANSACTIONS=100000 RUNS=5     # larger comparison
make benchmark-ledger TRANSACTIONS=100000     # generate just the file
```

The generator writes a single `main.beancount` and expected totals in a new
`dist/benchmarks/` subdirectory and prints the path. The same transaction
count produces the same file. It covers two years of synthetic USD income,
expenses, split postings, and a final balance assertion. It uses no personal
data. To browse it, bind that output directory to `/data:ro` with either image.

Both images run sequentially on the same machine using the same read-only
ledger. The benchmark discards one warm-up round and alternates engine order.
Each sample uses a new container with no published port. Timers run inside
the container, and each CLI or server process starts with a fresh home and
cache directory. The host filesystem cache can stay warm. The four medians
measure:

| Measurement | Work included |
| --- | --- |
| Validation | Start the CLI, load the file, check the ledger and exit |
| BQL query | Start the CLI, load the file and aggregate the cash postings |
| First income statement | Start the web server and receive the first complete income statement API response |
| Warm income statement | Fetch the same full JSON report five more times from that running server; take the median per round |

Every round checks the BQL cash balance and the API's income and expense
totals against the generator. The final table gives the faster engine and
the ratio of the two medians per workload. Container creation, image builds,
browser rendering and network latency outside the container are excluded.
Use native images and leave other heavy workloads idle for comparable timings.
Small differences can vary between runs. `results.json` beside the ledger
records raw seconds, image IDs, platform details and the ledger SHA-256.
The GitHub Actions **Benchmark** run also provides the ledger and results as
a downloadable artifact.

### Initial published release

Both 0.1.0 release workflows passed, including platform-specific acceptance
checks, scanning and signing. Both OCI indexes are publicly readable and
contain Linux AMD64 and ARM64 images.

| Image | Release index digest |
| --- | --- |
| PyBean 0.1.0 | `sha256:700e92990df89b92e9c517062a0886f5ee045abb1bca9ab1cbf2add72b4b8869` |
| RustBean 0.1.0 | `sha256:5b616e3558570f60487f62082329142a036b7ccbbf062cc41371eab4a6d56682` |

[PyBean release run](https://github.com/fifoa-labs/bean/actions/runs/48116562918) ·
[RustBean release run](https://github.com/fifoa-labs/bean/actions/runs/48116562927)

## Release one image

1. Review changes to upstream software, locks, sources, and the affected
   image's `VERSION` file on a feature branch. Review native CI results.
2. After merging, tag the intended commit, e.g. `git tag pybean-v0.1.0`
   followed by `git push origin pybean-v0.1.0`. The release workflow publishes
   only PyBean. A separate `rustbean-v0.1.0` tag releases RustBean.
3. For a manual release from a clean checkout, run `make login`, then
   `make push IMAGE=pybean` and `make inspect IMAGE=pybean`. Authenticate
   to GHCR with package-write access and install Cosign for signing. Local
   signing uses interactive keyless signing or `COSIGN_KEY` pointing at a
   supported key URI. CI uses GitHub OIDC. Choose one publisher per image
   and version. GHCR tag creation has no compare-and-swap guarantee across
   independent local machines and CI.
4. On first publication, check each package's GHCR visibility and grant
   public access in the organization's package settings. Verify the release
   with an anonymous pull from a signed-out Docker client. Public-repository
   and package visibility are managed separately.

Publishing builds one multi-platform index by digest, runs the acceptance
tests and Trivy scan on each exact platform manifest, signs the index,
and assigns the version tag. A scan fails for fixable HIGH or CRITICAL
findings. The release flow refuses an existing version and keeps stable
versions, signatures, and referenced manifests for rollback. Use explicit
versions or digests. There is no floating production tag. A failed validation
can leave untagged content in GHCR. Preserve manifests referenced by signed
multi-architecture indexes and attestations when administering storage.

Verify a workflow-signed release before deploying its digest:

```bash
cosign verify \
  --certificate-identity 'https://github.com/fifoa-labs/bean/.github/workflows/release.yml@refs/tags/pybean-v0.1.0' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  "ghcr.io/fifoa-labs/pybean@${DIGEST:?set DIGEST to the published sha256 digest}"
```

Set `DIGEST` to the published digest, including its `sha256:` prefix. For locally signed releases, verify against the
local signer's identity or public key. Buildx attaches a per-platform SBOM
and build provenance to the index. Look them up with
`docker buildx imagetools inspect`.

## Upstream maintenance

`make check-updates` reports upstream releases and the RustLedger version
expected by the latest RustFava. A weekly workflow runs the same check.
Dependabot proposes GitHub Actions and Python base updates. Changes to
accounting engines are reviewed together with their fixture results.

* PyBean uses exact top-level pins and a hash-locked transitive dependency
  set. After editing `images/pybean/requirements.in`, refresh from that
  directory using `uv pip compile --python 3.13 --generate-hashes --no-header --no-annotate --default-index https://pypi.org/simple requirements.in -o requirements.lock`.
  Refresh the matching PyPI sdist URLs/checksums in the Dockerfile.
* RustBean copies the native CLI from the upstream multi-architecture
  image. RustFava's published image supplies its web server, frontend and
  offline WASM component. Match the native CLI to the bundled engine.
  Update both pinned OCI indexes and corresponding source archives.
* Check that new base indexes include both target platforms. Keep the
  Debian runtime patch and libmagic checksums in `runtime/debian-packages.lock`
  aligned with the Python base suite. Every patch also has an archived
  Debian download, verified with the same SHA-256. Already newer base
  packages are preserved. Both images omit pip from the runtime.
  Run `make verify` and review both architectures before tagging.

## Troubleshooting

Use `docker logs CONTAINER` for startup errors and
`docker inspect --format '{{json .State.Health}}' CONTAINER` for health
probe results. For missing includes check the mounted tree and letter case.
For permission errors check the directory's execute permission as well as
file read permission for the container UID. Browser edits require both
writable settings described above. Python importers that need extra
packages can use a derived private image with pinned dependencies.
Keep ledgers, importer credentials, and personal documents outside the
public build context. Only packaging inputs are included by the allowlist.

See [third-party notices](THIRD_PARTY.md) for the bundled upstream sources.
