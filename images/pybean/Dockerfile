FROM python:3.13-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS python-base

FROM python-base AS deps
ARG TARGETARCH
WORKDIR /build
COPY images/pybean/debs.sha256 .
RUN set -eu; for pkg in libmagic-mgc libmagic1t64; do \
      file="${pkg}_5.46-5_${TARGETARCH}.deb"; \
      python -c 'from urllib.request import urlretrieve; import sys; urlretrieve("https://deb.debian.org/debian/pool/main/f/file/"+sys.argv[1],sys.argv[1])' "$file"; \
    done; sha256sum --check --ignore-missing debs.sha256
COPY images/pybean/requirements.lock .
RUN python -m venv /opt/bean && /opt/bean/bin/pip install --disable-pip-version-check \
    --no-cache-dir --only-binary=:all: --require-hashes -r requirements.lock && /opt/bean/bin/pip check

FROM python-base
RUN --mount=from=deps,source=/build,target=/build dpkg -i /build/*.deb
COPY --from=deps /opt/bean /opt/bean
ENV PATH="/opt/bean/bin:$PATH" BEAN_IMAGE=pybean HOME=/tmp PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ADD --checksum=sha256:f52c4d237bcb092cbf02a29373d3e59d95349c2828a91491818ae437ee220f74 https://files.pythonhosted.org/packages/eb/21/ed48e671a5e474c620762a7ea9c6b7f402f847d74dd2b73ceb5d2dec79a3/beancount-3.2.3.tar.gz /usr/share/bean/sources/beancount-3.2.3.tar.gz
ADD --checksum=sha256:4be02838a8a83738ecd38e51b4fe35c2af69f15c7b22a877a9e54a14b759860d https://files.pythonhosted.org/packages/87/5d/830cbe095ceed599c0df147f2d351d5880144634305e75cdfa0509883164/fava-1.31.tar.gz /usr/share/bean/sources/fava-1.31.tar.gz
ADD --checksum=sha256:2d72b50a39003435c7fed183666572b8ea878b9860499d0f196b38469384cd2c https://files.pythonhosted.org/packages/7c/90/801eec23a07072dcf8df061cb6f27be6045e08c12a90b287e872ce0a12d3/beanquery-0.2.0.tar.gz /usr/share/bean/sources/beanquery-0.2.0.tar.gz
ADD --checksum=sha256:d90d26641f7baed8443cdfdb5545c38f8d01f97604ed4ad4173b023598982b13 https://files.pythonhosted.org/packages/06/b5/414ad3d4b5a7db87e8ee7aca5bcf7d88828622a39c03c46375b44a7de018/beanprice-2.1.0.tar.gz /usr/share/bean/sources/beanprice-2.1.0.tar.gz
ADD --checksum=sha256:5c908c45c62c07c4efadd0b03d3cdd145ad3b5e2bab5f5f277e0093a5891241a https://files.pythonhosted.org/packages/39/e6/5b3307d3035439f60da4372395edec8261852a083278fdbf3a96df0e6395/beangulp-0.2.0.tar.gz /usr/share/bean/sources/beangulp-0.2.0.tar.gz
ARG REVISION=local
ARG VERSION=dev
LABEL org.opencontainers.image.source="https://github.com/fifoa-labs/bean" \
      org.opencontainers.image.revision=$REVISION org.opencontainers.image.version=$VERSION
COPY LICENSE THIRD_PARTY.md /usr/share/bean/
RUN chmod 0644 /usr/share/bean/sources/*
COPY --chmod=0755 runtime/bean /usr/local/bin/bean
COPY runtime/health.py runtime/serve.py /usr/local/lib/bean/
WORKDIR /data
USER 65532:65532
EXPOSE 5000
HEALTHCHECK --start-period=60s --interval=30s --timeout=6s --retries=3 CMD ["python", "/usr/local/lib/bean/health.py"]
ENTRYPOINT ["/usr/local/bin/bean"]
CMD ["/data/main.beancount"]
