FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev

COPY evals ./evals
# pytest is needed to run the target repo's tests with the local sandbox
RUN uv pip install "pytest>=8.2"

ENV PATH="/app/.venv/bin:$PATH"
ENTRYPOINT ["agent-team"]
CMD ["demo"]
