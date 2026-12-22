FROM python:3.12-slim

# run\_common.ps1 rebuilds the image when this label does not match (e.g. an old round-1 image)
LABEL bench.round="2"

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# The bench code (and tools/) is mounted at runtime (see docker-compose.yml), so edits need no rebuild
ENV PYTHONPATH=/app
