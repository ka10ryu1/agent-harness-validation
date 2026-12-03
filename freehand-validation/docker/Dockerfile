# Based on the official recipe in docs/container.md (microsoft/FreeHand), hardened for this PoC:
# pinned Freehand version from PyPI, a non-root user, and pytest preinstalled for the test tasks.
FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends git curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*

ARG FREEHAND_VERSION=0.1.1
RUN pip install --no-cache-dir "freehand-ai==${FREEHAND_VERSION}" pytest

ARG UID=1000
ARG GID=1000
RUN groupadd -g "${GID}" agent && useradd -m -u "${UID}" -g "${GID}" -s /bin/bash agent \
 && mkdir -p /freehand-home /work && chown agent:agent /freehand-home /work

ENV FREEHAND_HOME=/freehand-home PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER agent
WORKDIR /work
ENTRYPOINT ["freehand"]
