#!/bin/sh
# Точка входа graphrag-api.
# 1) Дождаться Postgres (pg_isready).
# 2) Убедиться, что sections.json существует.
# 3) Инициализировать ChromaDB (если пуста).
# 4) Запустить uvicorn.

set -e

echo "[entrypoint] Ждём Postgres..."
until pg_isready -h db -U "${POSTGRES_USER:-graphrag}" 2>/dev/null; do
    sleep 1
done
echo "[entrypoint] Postgres готов."

if [ ! -f sections.json ]; then
    echo "[entrypoint] sections.json не найден, парсим..."
    python parse_docs.py
fi

echo "[entrypoint] Инициализируем ChromaDB (если пуста)..."
python -c "from vector_search import init_db; init_db()"

echo "[entrypoint] Запускаем uvicorn..."
exec uvicorn app:app --host 0.0.0.0 --port 8000
