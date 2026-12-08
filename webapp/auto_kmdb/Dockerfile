# Build stage: the full image already ships gcc, g++ and git, which some
# requirements need (compiled packages, git+https installs).
FROM python:3.12-bookworm AS build

RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH

# Only requirements.txt here, so code changes don't invalidate this layer.
COPY auto_kmdb/requirements.txt /tmp/requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install pip==23.3.2 && \
    pip install -r /tmp/requirements.txt

# Runtime stage
FROM python:3.12-slim-bookworm

ENV PATH=/opt/venv/bin:$PATH
WORKDIR /usr/src/app

COPY --from=build /opt/venv /opt/venv

# Only Firefox is used (processors/DownloadProcessor.py).
RUN playwright install --with-deps firefox && \
    rm -rf /var/lib/apt/lists/* && \
    mkdir -p /var/log/auto_kmdb

# Models are not baked in: at runtime data/.env sets TRANSFORMERS_CACHE=data/.cache,
# i.e. the bind-mounted host directory, where they are downloaded once and kept.
COPY auto_kmdb auto_kmdb

EXPOSE 8000

CMD ["python", "-m", "auto_kmdb"]
