FROM ghcr.io/rustledger/rustledger:0.22.0@sha256:bc017467dfc71509e82a99640ff21bd6a6d0ac905e28064deadcb66b8a93499e AS cli
FROM ghcr.io/rustledger/rustfava:1.32.0@sha256:28ce2e1f30c487508a8b55cb4bc15cc88b861fc636d0826a77950305e8eda995 AS web
RUN python -m pip uninstall -y pip

FROM python:3.13-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7
RUN --mount=type=bind,source=runtime,target=/build-runtime python /build-runtime/install-debs.py rustbean
RUN python -m pip uninstall -y pip && rm -rf /usr/local/lib/python3.13/ensurepip
COPY --from=web /usr/local/lib/python3.13/site-packages/ /usr/local/lib/python3.13/site-packages/
COPY --from=web /usr/local/bin/rustfava /usr/local/bin/rustfava
COPY --from=cli /usr/local/bin/rledger /usr/local/bin/rledger
RUN python -c 'import subprocess; from rustfava.rustledger.engine import RUSTLEDGER_VERSION; from rustfava.rustledger.component_engine import _default_wasm_path; assert subprocess.check_output(["rledger", "--version"], text=True).strip() == "rledger " + RUSTLEDGER_VERSION.lstrip("v"); assert _default_wasm_path().is_file()'
ENV BEAN_IMAGE=rustbean HOME=/tmp PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ADD --checksum=sha256:d6f44b405cefbc113e06c383c4b4bf8cf7f78f06ebef2842db54e6bf8ca7fcac https://codeload.github.com/rustledger/rustfava/tar.gz/1656792f4f3bd82dcd23e50af058338f8eace8e2 /usr/share/bean/sources/rustfava-1.32.0.tar.gz
ADD --checksum=sha256:4dcb330e0d7267dce4627985954df2c68e99dd8c9e25bec257238b86828e513b https://codeload.github.com/rustledger/rustledger/tar.gz/07177b081106ef3734d895c2c7c792a6e044e29c /usr/share/bean/sources/rustledger-0.22.0.tar.gz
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
