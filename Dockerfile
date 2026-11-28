# ---------- 1-bosqich: Mini App (Vue) ni yig'ish ----------
FROM node:22-alpine AS webapp
WORKDIR /webapp
COPY webapp/package.json webapp/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY webapp/ ./
RUN npm run build

# ---------- 2-bosqich: Python bot + API ----------
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Ovozli xabarlarni WAV ga o'tkazish uchun faqat ffmpeg kerak
# (asyncpg va cryptography tayyor wheel bilan keladi — gcc/libpq shart emas)
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/
RUN pip install -r requirements.txt

COPY . /app/
COPY --from=webapp /webapp/dist /app/webapp/dist

# Root bo'lmagan foydalanuvchi. /app/data — SQLite uchun yoziladigan papka (volume ulang).
RUN useradd -m -u 1000 botuser && mkdir -p /app/data && chown -R botuser:botuser /app
USER botuser

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/api/health', timeout=4).status == 200 else 1)"

CMD ["python", "main.py"]
