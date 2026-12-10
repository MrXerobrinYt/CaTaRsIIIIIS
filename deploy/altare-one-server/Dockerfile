FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8080

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates nodejs npm \
    && rm -rf /var/lib/apt/lists/*

COPY deploy/altare-one-server/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY bot-inbox/package.json /app/bot/package.json
COPY bot-inbox/package-lock.json /app/bot/package-lock.json
RUN cd /app/bot && npm ci --omit=dev
COPY bot-inbox/src/ /app/bot/src/
COPY deploy/altare-one-server/app.py /app/deploy/altare-one-server/app.py
RUN mkdir -p /app/data/bot
EXPOSE 8080
CMD ["python", "deploy/altare-one-server/app.py"]
