# Redistribution

The MIT license in this repository covers FIFOA packaging. Each upstream
component retains its own license and copyright notices. The main accounting
projects' matching source archives are included in /usr/share/bean/sources.
Extract an archive to read its license, build instructions, and dependency
manifests. Each Dockerfile records its source URL and SHA-256 checksum.

| Distribution | Upstream source |
| --- | --- |
| PyBean | [Beancount](https://github.com/beancount/beancount), [Fava](https://github.com/beancount/fava), [Beanquery](https://github.com/beancount/beanquery), [Beanprice](https://github.com/beancount/beanprice), [Beangulp](https://github.com/beancount/beangulp) |
| RustBean | [RustFava](https://github.com/rustledger/rustfava), [RustLedger](https://github.com/rustledger/rustledger) |
| Base runtime | [Docker Official Image for Python](https://github.com/docker-library/python), [Debian source packages](https://sources.debian.org/), [file/libmagic](https://sources.debian.org/src/file/) |

Installed Python distributions retain their wheel metadata and notices in
site-packages. Debian package copyright files are under /usr/share/doc.
Release indexes include BuildKit SBOM and provenance attestations for
inventory and build-input inspection.
