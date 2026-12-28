FROM python:3.13-slim-bookworm
WORKDIR /opt/tracking
ENV UV_COMPILE_BYTECODE=0 UV_LINK_MODE=copy PATH="/opt/tracking/.venv/bin:$PATH"
COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv==0.14.0 && uv sync --locked --only-group server --no-cache \
    && mkdir /artifacts && chown 10001:10001 /artifacts
ENV HOME=/tmp
USER 10001:10001
CMD ["mlflow","server","--host","0.0.0.0","--port","5000","--workers","1","--serve-artifacts","--artifacts-destination","/artifacts"]
