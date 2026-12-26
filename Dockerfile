# One file for both images, so they share the base and the locked packages.
# The last stage is the default: `docker build .` gives the server the cloud runs.
ARG BASE_IMAGE=python:3.13-slim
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
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*
RUN uv sync --frozen --no-cache \
    && chmod -R a+rwX /app
COPY --chmod=a+rwX . .
USER homie
CMD ["./check"]

FROM base AS server
RUN uv sync --frozen --no-dev --no-cache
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
