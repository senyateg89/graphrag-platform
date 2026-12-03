"""
FastAPI бэкенд GraphRAG с локальной Ollama.

Эндпоинты:
  GET  /            -> статичный чат-фронтенд (static/index.html)
  POST /ask         -> JSON ответ (контекст + LLM-генерация + источники)
  POST /ask/stream  -> SSE-стрим токенов LLM (источники отдаются первым событием)
  GET  /health      -> статус Ollama + DB

Соответствие слоям Neuroserver:
  - Knowledge/RAG: graphrag_search + generate_answer
  - Access&Apps:  FastAPI + static/index.html
  - Verify:       query_logs в Postgres (аудит запросов/ответов)
"""

from fastapi import FastAPI
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from graphrag import graphrag_search
from generate import generate_answer, stream_answer, is_ollama_ready
import os
import psycopg2
import json

app = FastAPI(title="GraphRAG Local Platform", version="0.2.0")

DB_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://graphrag:graphrag@localhost:5432/graphrag",
)

app.mount("/static", StaticFiles(directory="static"), name="static")


class QueryRequest(BaseModel):
    question: str


# ---------- DB logging ----------

def _ensure_db():
    """Создаём таблицу логов, если её ещё нет."""
    try:
        conn = psycopg2.connect(DB_URL)
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS query_logs (
                id SERIAL PRIMARY KEY,
                question TEXT,
                answer TEXT,
                sources TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        print(f"[DB] init error: {e}")


def log_to_db(question: str, answer: str, sources: list):
    try:
        conn = psycopg2.connect(DB_URL)
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO query_logs (question, answer, sources) VALUES (%s, %s, %s)",
            (question, answer, json.dumps(sources, ensure_ascii=False)),
        )
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        print(f"[DB] log error: {e}")


@app.on_event("startup")
def _startup():
    _ensure_db()
    if is_ollama_ready():
        print("[Startup] Ollama ready")
    else:
        print("[Startup] WARNING: Ollama model not ready yet — /ask будет падать")


# ---------- Endpoints ----------

@app.get("/")
def read_root():
    return FileResponse("static/index.html")


@app.get("/health")
def health():
    return {
        "ollama_ready": is_ollama_ready(),
        "db_url": DB_URL.replace(
            os.getenv("POSTGRES_PASSWORD", ""), "***"
        ) if os.getenv("POSTGRES_PASSWORD") else DB_URL,
    }


@app.post("/ask")
def ask_question(request: QueryRequest):
    """
    Полный ответ: GraphRAG поиск -> генерация через Ollama -> логирование.
    """
    result = graphrag_search(request.question)
    context = result["context"]
    sources = result["context_sources"]

    if not is_ollama_ready():
        # Fallback: если Ollama ещё не поднялась, отдаём сырой контекст
        answer = context[:1500]
    else:
        answer = generate_answer(request.question, context, sources)

    log_to_db(request.question, answer, sources)
    return {
        "query": request.question,
        "answer": answer,
        "sources": sources,
        "vector_ids": result["vector_ids"],
        "graph_ids": result["graph_ids"],
    }


@app.post("/ask/stream")
def ask_stream(request: QueryRequest):
    """
    SSE-стриминг.
    Первое событие: {"sources": [...]} — чтобы фронт мог показать источники сразу.
    Последующие события: текстовые токены.
    Финальное событие: [DONE].
    """
    result = graphrag_search(request.question)
    context = result["context"]
    sources = result["context_sources"]

    def event_stream():
        # 1) источники — отдельным JSON-событием в начале
        yield f"data: {json.dumps({'sources': sources})}\n\n"

        # 2) токены LLM
        if is_ollama_ready():
            full = []
            try:
                for token in stream_answer(request.question, context, sources):
                    full.append(token)
                    yield f"data: {json.dumps({'token': token})}\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'error': str(e)})}\n\n"
                full = [context[:1500]]
                yield f"data: {json.dumps({'token': context[:1500]})}\n\n"
            answer = "".join(full)
        else:
            yield f"data: {json.dumps({'token': context[:1500]})}\n\n"
            answer = context[:1500]

        # 3) финализация + лог в БД
        log_to_db(request.question, answer, sources)
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
