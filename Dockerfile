# One file for both images, so they share the base and the locked packages.
# The last stage is the default: `docker build .` gives the server the cloud runs.
# The digest keeps a laptop and CI on the same base. Raise it on purpose.
ARG BASE_IMAGE=python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
FROM ${BASE_IMAGE} AS base
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
RUN pip install --no-cache-dir uv==0.14.0 \
    && useradd --create-home --shell /bin/sh homie \
    && mkdir -p /data && chown homie:homie /data
COPY pyproject.toml uv.lock ./

# Everything `./check` needs, readable and writable by whichever user runs it. No key, no data.
FROM base AS checks
ENV HOME=/tmp \
    UV_CACHE_DIR=/tmp/uv
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc git libatomic1 libc6-dev \
    && rm -rf /var/lib/apt/lists/*
RUN uv sync --frozen --no-cache \
    && .venv/bin/playwright install --with-deps chromium \
    && chmod -R a+rwX /app
COPY --chmod=a+rwX . .
USER homie
CMD ["./check"]

FROM base AS server
RUN uv sync --frozen --no-dev --no-cache
COPY app ./app
COPY contracts ./contracts
COPY harness ./harness
COPY items ./items
USER homie
ENV HOMIE_HOST=0.0.0.0 \
    HOMIE_PORT=8080 \
    HOMIE_DATA_DIR=/data \
    HOMIE_MODE=cloud
EXPOSE 8080
# Python directly, not through uv, so that any user id can start it.
ENTRYPOINT ["/app/.venv/bin/python", "-m", "harness.app"]
