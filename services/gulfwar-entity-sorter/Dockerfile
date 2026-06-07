FROM python:3.12-slim
WORKDIR /app
COPY packages/uci_common /app/packages/uci_common
COPY fixtures /app/fixtures
COPY services/gulfwar-entity-sorter/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt && pip install --no-cache-dir -e /app/packages/uci_common
COPY services/gulfwar-entity-sorter/app /app/app
EXPOSE 8020
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8020"]
