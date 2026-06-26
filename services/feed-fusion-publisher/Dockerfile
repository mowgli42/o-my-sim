FROM python:3.12-slim
WORKDIR /app
COPY packages/uci_common /app/packages/uci_common
COPY packages/oms_uci_sim /app/packages/oms_uci_sim
COPY fixtures /app/fixtures
COPY services/feed-fusion-publisher/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt \
    && pip install --no-cache-dir -e /app/packages/uci_common \
    && pip install --no-cache-dir -e /app/packages/oms_uci_sim
COPY services/feed-fusion-publisher/app /app/app
EXPOSE 8021
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8021"]
