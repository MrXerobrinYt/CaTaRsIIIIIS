FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8080

WORKDIR /app

COPY deploy/altare-one-server/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Only the gateway and its bot placeholder are copied to Altare.
# Figura backend source (server.py and its modules) is intentionally excluded.
COPY deploy/altare-one-server/app.py /app/deploy/altare-one-server/app.py
COPY deploy/altare-one-server/bot_placeholder.py /app/deploy/altare-one-server/bot_placeholder.py

EXPOSE 8080
CMD ["python", "deploy/altare-one-server/app.py"]
