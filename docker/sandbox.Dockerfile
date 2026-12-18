# Image the agents' code runs in. No network at runtime (set by DockerSandbox).
FROM python:3.12-slim

RUN pip install --no-cache-dir "pytest>=8.2" \
    && useradd --create-home --uid 1000 sandbox

USER sandbox
WORKDIR /work
ENV PYTHONDONTWRITEBYTECODE=1
