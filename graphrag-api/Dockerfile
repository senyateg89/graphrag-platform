FROM python:3.11-slim

WORKDIR /app

ENV HF_ENDPOINT=https://hf-mirror.com
ENV HF_HUB_ENDPOINT=https://hf-mirror.com

# Системные зависимости: build-essential для компиляции wheel'ов если нужно,
# libpq-dev для psycopg2, postgresql-client для pg_isready в entrypoint.sh.
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        libpq-dev \
        postgresql-client \
        curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

RUN pip install --no-cache-dir -r requirements.txt

# Предзагружаем модель эмбеддингов через hf-mirror.com (~90 МБ)
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

COPY . .

# Если sections.json не собран (чистый чекаут) — парсим asyncio docs
RUN if [ ! -f sections.json ]; then python parse_docs.py; fi

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

EXPOSE 8000

CMD ["/entrypoint.sh"]
