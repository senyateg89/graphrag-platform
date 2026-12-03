"""
Генерация ответа через локальную Ollama.
Никаких облачных API — модель живёт в контейнере ollama и вызывается по HTTP.

Два режима:
  - generate_answer(): блокирующий, возвращает готовый текст
  - stream_answer(): генератор, выдаёт токены по мере появления (для SSE)
"""

import os
import json
import requests
from typing import List, Generator

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "asyncio-rag:latest")

# Системный промпт дублируется тут на случай, если модель asyncio-rag
# ещё не собрана и используется базовая llama3.1:8b-instruct.
SYSTEM_PROMPT = """Ты — технический ассистент по документации Python asyncio.
Отвечай кратко, по делу, на русском языке.
Опирайся ТОЛЬКО на предоставленный контекст из графа знаний.
Если контекста недостаточно — честно скажи, чего не хватает.
В конце ответа укажи использованные источники в формате:
  Источники: [section_id_1], [section_id_2]
Не выдумывай разделы и API, которых нет в контексте."""


def _build_messages(query: str, context: str, sources: List[str]) -> list:
    user_msg = (
        f"Контекст из графа знаний:\n"
        f"{context}\n\n"
        f"Доступные источники (section_id): {', '.join(sources)}\n\n"
        f"Вопрос пользователя: {query}\n\n"
        f"Сформулируй краткий ответ на русском, опираясь только на контекст. "
        f"В конце укажи использованные источники."
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_msg},
    ]


def _ollama_url(path: str) -> str:
    return f"{OLLAMA_BASE_URL.rstrip('/')}{path}"


def generate_answer(query: str, context: str, sources: List[str]) -> str:
    """Блокирующий вызов Ollama. Возвращает полный ответ модели."""
    messages = _build_messages(query, context, sources)
    resp = requests.post(
        _ollama_url("/api/chat"),
        json={
            "model": OLLAMA_MODEL,
            "messages": messages,
            "stream": False,
            "options": {"temperature": 0.1},
        },
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["message"]["content"]


def stream_answer(query: str, context: str, sources: List[str]) -> Generator[str, None, None]:
    """
    Стриминг токенов из Ollama.
    Каждый yield — это строковый кусок (обычно 1-3 токена).
    Используется в FastAPI SSE-эндпоинте /ask/stream.
    """
    messages = _build_messages(query, context, sources)
    with requests.post(
        _ollama_url("/api/chat"),
        json={
            "model": OLLAMA_MODEL,
            "messages": messages,
            "stream": True,
            "options": {"temperature": 0.1},
        },
        stream=True,
        timeout=300,
    ) as resp:
        resp.raise_for_status()
        for line in resp.iter_lines():
            if not line:
                continue
            try:
                chunk = json.loads(line)
            except json.JSONDecodeError:
                continue
            token = chunk.get("message", {}).get("content", "")
            if token:
                yield token


def is_ollama_ready() -> bool:
    """Здоров ли Ollama и есть ли в нём нужная модель."""
    try:
        resp = requests.get(_ollama_url("/api/tags"), timeout=5)
        resp.raise_for_status()
        tags = resp.json().get("models", [])
        return any(OLLAMA_MODEL in m.get("name", "") for m in tags)
    except requests.RequestException:
        return False
