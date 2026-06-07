FROM python:3.12-slim

WORKDIR /app
COPY packages/uci_common /app/packages/uci_common
COPY services/battlespace-display/api /app/services/battlespace-display/api
COPY scripts/run-gulfwar-redis.py /app/scripts/run-gulfwar-redis.py
COPY fixtures /app/fixtures

RUN pip install --no-cache-dir -e /app/packages/uci_common \
    fastapi uvicorn redis

ENV PYTHONPATH=/app/packages/uci_common/src:/app/services/battlespace-display/api
ENV REDIS_URL=redis://redis:6379/0
ENV ADVISOR_EMBEDDED=0

EXPOSE 8004
CMD ["python3", "/app/scripts/run-gulfwar-redis.py"]
