FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# The bench code is mounted from ../bench at runtime (see docker-compose.yml), so edits need no rebuild
ENV PYTHONPATH=/app
