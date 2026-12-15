FROM node:22.22.0-bookworm-slim@sha256:dd9d21971ec4395903fa6143c2b9267d048ae01ca6d3ea96f16cb30df6187d94 AS worker-build
WORKDIR /build/worker
COPY worker/package.json worker/package-lock.json ./
RUN npm ci
COPY worker/tsconfig.json ./
COPY worker/src/ ./src/
COPY worker/vendor/ ./vendor/
RUN npm run build && npm prune --omit=dev

FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS python-runtime
FROM postgres:16-bookworm@sha256:cd0e9518bda5f2ea667ff84d22795d089720c883f288e215d97ce57437e8ef37
ENV LANG=C.UTF-8 PYTHONUTF8=1 PYTHONUNBUFFERED=1 UV_PYTHON_DOWNLOADS=never
COPY --from=python-runtime /usr/local/ /usr/local/
COPY --from=python-runtime /etc/ssl/certs/ /etc/ssl/certs/
COPY --from=worker-build /usr/local/bin/node /usr/local/bin/node
ARG DEBIAN_MIRROR=https://deb.debian.org/debian
ARG DEBIAN_SECURITY_MIRROR=https://deb.debian.org/debian-security
RUN rm -f /etc/apt/sources.list.d/pgdg.list \
    && sed -i "s|http://deb.debian.org/debian-security|${DEBIAN_SECURITY_MIRROR}|g; s|http://deb.debian.org/debian|${DEBIAN_MIRROR}|g" /etc/apt/sources.list.d/debian.sources \
    && apt-get -o APT::Update::Error-Mode=any -o Acquire::ForceIPv4=true -o Acquire::Retries=2 -o Acquire::https::Timeout=30 update \
    && apt-get -o Acquire::ForceIPv4=true -o Acquire::Retries=2 -o Acquire::https::Timeout=30 install -y --no-install-recommends \
    openssh-server chromium ca-certificates bash curl wget git procps iproute2 \
    netcat-openbsd socat nmap sqlmap gdb binutils file gcc libc6-dev make patchelf \
    checksec python3-pwntools python3-ropgadget unzip zip ripgrep \
    && rm -rf /var/lib/apt/lists/* /etc/ssh/ssh_host_* \
    && useradd -m -s /bin/bash rexak && useradd -m -s /bin/bash kali \
    && passwd -d kali \
    && printf '#!/bin/sh\nexec /usr/bin/python3 "$@"\n' > /usr/local/bin/pwn-python \
    && chmod 755 /usr/local/bin/pwn-python
WORKDIR /opt/rexak-agent
COPY pyproject.toml uv.lock README.md alembic.ini ./
COPY src/ ./src/
COPY executor/pyproject.toml ./executor/pyproject.toml
COPY executor/src/ ./executor/src/
COPY migrations/ ./migrations/
COPY scripts/ ./scripts/
COPY --from=worker-build /build/worker/dist/ ./worker/dist/
COPY --from=worker-build /build/worker/node_modules/ ./worker/node_modules/
COPY --from=worker-build /build/worker/package.json ./worker/package.json
COPY --from=worker-build /build/worker/vendor/ ./worker/vendor/
COPY worker/src/ ./worker/src/
ARG PYPI_INDEX_URL=https://pypi.org/simple
RUN pip install --no-cache-dir --index-url "${PYPI_INDEX_URL}" uv==0.13.0
RUN python - <<'PY'
import os
from pathlib import Path
from urllib.parse import urlsplit

index = os.environ["PYPI_INDEX_URL"].rstrip("/")
if index != "https://pypi.org/simple":
    parsed = urlsplit(index)
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("The build package mirror requires an HTTPS URL without credentials")
    package_host = f"https://{parsed.netloc}"
    for name in ("pyproject.toml", "uv.lock"):
        path = Path(name)
        text = path.read_text(encoding="utf-8")
        text = text.replace("https://pypi.org/simple", index)
        text = text.replace("https://files.pythonhosted.org", package_host)
        path.write_text(text, encoding="utf-8")
PY
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --all-packages --extra benchmark
COPY deploy/tsecbench/ ./deploy/tsecbench/
ENTRYPOINT ["/opt/rexak-agent/.venv/bin/python", "-m", "deploy.tsecbench.entrypoint"]
