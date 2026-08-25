FROM python:3.12-slim
WORKDIR /app
COPY packages/uci_common /app/packages/uci_common
COPY fixtures /app/fixtures
COPY services/ais-naval-sensor/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt && pip install --no-cache-dir -e /app/packages/uci_common
COPY services/ais-naval-sensor/app /app/app
EXPOSE 8072
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8072"]
