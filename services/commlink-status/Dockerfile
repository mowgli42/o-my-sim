FROM python:3.12-slim
WORKDIR /app
COPY packages/uci_common /app/packages/uci_common
COPY fixtures /app/fixtures
COPY services/commlink-status/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt && pip install --no-cache-dir -e /app/packages/uci_common
COPY services/commlink-status/app /app/app
ENV PYTHONUNBUFFERED=1
ENV COMMLINK_DIRECTORY_XML=/app/fixtures/commlink-directory-v1.1.xml
EXPOSE 8004
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8004"]
