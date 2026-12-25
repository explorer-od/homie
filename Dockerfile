FROM python:3.13-slim

WORKDIR /app
RUN pip install --no-cache-dir uv==0.14.0 \
    && useradd --create-home --shell /bin/sh homie \
    && mkdir -p /data && chown homie:homie /data

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY contracts ./contracts
COPY harness ./harness
COPY items ./items

USER homie
ENV HOMIE_HOST=0.0.0.0 \
    HOMIE_PORT=8080 \
    HOMIE_DATA_DIR=/data \
    HOMIE_MODE=cloud
EXPOSE 8080
CMD ["uv", "run", "--no-dev", "python", "-c", "import os; from aiohttp import web; from harness.app.runtime import HomieRuntime; from harness.app.settings import load_settings; s = load_settings(os.environ); web.run_app(HomieRuntime(s).web_app(), host=s.host, port=s.port)"]
