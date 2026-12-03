# Local-first GraphRAG Platform (LEAN)

Pet-проект для портфолио на позицию AI/ML Engineer. GraphRAG-поиск
по документации Python asyncio поверх локальной Ollama + FastAPI.

> Lean-версия: ~4 ГБ диска, ~10-15 минут первой сборки.
> Никаких облачных API. Все модели и данные остаются на машине.

## Что внутри

| Сервис | Роль | Порт |
|---|---|---|
| `ollama` | Локальный рантайм LLM | 11434 |
| `ollama-init` | One-shot: тянет llama3.2:3b, собирает `asyncio-rag` из Modelfile | — |
| `graphrag-api` | FastAPI GraphRAG: вектор + граф + LLM + стриминг | 8000 |
| `db` | Postgres 15 alpine — логи запросов и ответов | 5432 |

## Архитектура GraphRAG

```
[пользователь]
     │  POST /ask (или /ask/stream для SSE)
     ▼
[FastAPI app.py]
     │
     ├─ graphrag_search(query)
     │      ├─ vector_search.search()  — top-k через ChromaDB + MiniLM
     │      └─ graph_expand(hops=2)    — обход NetworkX-графа
     │           └─ контекст + context_sources
     │
     ├─ generate.generate_answer(query, context, sources)
     │      └─ POST http://ollama:11434/api/chat
     │           └─ модель asyncio-rag (Llama 3.2 3B + кастомный SYSTEM промпт)
     │
     └─ log_to_db(question, answer, sources)
            └─ Postgres query_logs
```

Sources (section_id) пробрасываются в системный промпт LLM, чтобы
ответ цитировал конкретные разделы документации.

## Требования

- Docker Desktop с Docker Compose v2
- ~5 ГБ свободного места на диске
- На CPU генерация ~10-15 ток/сек (Llama 3.2 3B). Стриминг всё равно плавный.

## Сборка и запуск (PowerShell)

```powershell
# 1. Конфигурация
Copy-Item .env.example .env
# Если Copy-Item капризничает — создайте .env напрямую:
# @"
# POSTGRES_USER=graphrag
# POSTGRES_PASSWORD=graphrag
# POSTGRES_DB=graphrag
# OLLAMA_MODEL=asyncio-rag:latest
# "@ | Out-File -FilePath ".env" -Encoding ascii -NoNewline

# 2. Подъём (CPU)
docker compose up -d

# 2-альтернатива. С GPU (ускорит генерацию раза в три)
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d

# 3. Логи инициализации Ollama (тянет ~2 ГБ, 5-10 минут)
docker compose logs -f ollama-init

# Когда увидите "Done. Available models:" — модель asyncio-rag готова.
```

После `ollama-init` отработал — открывайте в браузере:
- `http://localhost:8000` — встроенный чат GraphRAG (SSE-стриминг + источники)

Прямой API:
```powershell
curl -X POST http://localhost:8000/ask `
  -H 'Content-Type: application/json' `
  -d '{"question":"How to create a task?"}'
```

## Оценка качества

```powershell
docker compose exec graphrag-api python evaluate.py
```

Сравниваются: pure vector / GraphRAG (vector + 2-hop graph) /
GraphRAG + LLM (упомянут ли правильный источник в ответе).

## Если `ollama pull` висит

`registry.ollama.ai` из BY иногда медленный. Fallback — скачать GGUF
вручную с `hf-mirror.com` и импортировать локально. Подробная инструкция
в `ollama/import_local_model.md`.

## Структура проекта

```
graphrag-platform/
├── README.md
├── docker-compose.yml          # 4 сервиса: ollama, ollama-init, graphrag-api, db
├── docker-compose.gpu.yml      # GPU override (опционально)
├── .env.example
├── ollama/
│   ├── Modelfile               # Llama 3.2 3B + кастомный системный промпт
│   └── import_local_model.md   # Fallback: ручной импорт GGUF
├── comfyui/
│   └── README.md               # Как поднять ComfyUI локально (опционально)
└── graphrag-api/
    ├── Dockerfile              # CPU-only PyTorch первым (главный фикс)
    ├── requirements.txt        # torch НЕ указан (ставится в Dockerfile)
    ├── entrypoint.sh           # ждёт Postgres, инициализирует ChromaDB
    ├── app.py                  # FastAPI: /ask, /ask/stream, /health
    ├── generate.py             # Ollama client (sync + streaming)
    ├── graphrag.py             # vector + graph traversal + context_sources
    ├── vector_search.py        # ChromaDB + MiniLM, идемпотентная init_db
    ├── build_graph.py          # NetworkX из sections.json
    ├── parse_docs.py           # HTML asyncio docs → sections.json
    ├── extract_relations.py    # LLM-extracted relations (Ollama, опционально)
    ├── evaluate.py             # recall@3 + LLM-citation check
    └── static/index.html       # SSE-чат с источниками
```
