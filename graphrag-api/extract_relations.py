"""
Извлечение связей между сущностями из текста разделов через локальную Ollama.

Изменения v0.2:
  - DeepSeek API -> локальная Ollama (модель asyncio-rag).
    Это сохраняет философию local-first: никаких внешних API.
  - Модель берётся из переменной окружения OLLAMA_MODEL.
  - Таймауты и обработка ошибок, чтобы один плохой раздел не ронял весь пайплайн.

NOTE: Этот скрипт вспомогательный. relations.json пока НЕ используется
в build_graph.py — это заготовка под будущую LLM-обогащённую версию графа
(LLM-extracted relations в дополнение к HTML-ссылкам).
"""

import json
import os
import requests

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "asyncio-rag:latest")

PROMPT = """Ты — анализатор технической документации. Из текста раздела извлеки
связи между сущностями (функциями, классами, концепциями asyncio).
Верни СТРОГО JSON-массив объектов: [{"subject": "...", "relation": "...", "object": "..."}].
Типы relation: "deprecated_by", "added_in", "see_also", "requires", "returns", "raises".
Если связей нет — верни [].
Текст раздела:
{text}
"""


def extract(text):
    resp = requests.post(
        f"{OLLAMA_BASE_URL}/api/chat",
        json={
            "model": OLLAMA_MODEL,
            "messages": [{"role": "user", "content": PROMPT.format(text=text[:3000])}],
            "stream": False,
            "options": {"temperature": 0},
        },
        timeout=120,
    )
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"] if "choices" in resp.json() \
        else resp.json()["message"]["content"]

    start = content.find("[")
    end = content.rfind("]") + 1
    try:
        return json.loads(content[start:end])
    except json.JSONDecodeError:
        return []


if __name__ == "__main__":
    with open("sections.json", encoding="utf-8") as f:
        sections = json.load(f)

    all_relations = []
    # Ограничиваем первые 20 разделов, чтобы не ждать долго на CPU
    for i, sec in enumerate(sections[:20]):
        print(f"[{i+1}/20] {sec['id']}...")
        try:
            rels = extract(sec["text"])
        except Exception as e:
            print(f"  skip: {e}")
            continue
        for r in rels:
            r["source_section"] = sec["id"]
            all_relations.append(r)
        print(f"  -> {len(rels)} связей")

    with open("relations.json", "w", encoding="utf-8") as f:
        json.dump(all_relations, f, ensure_ascii=False, indent=2)

    print(f"\nГотово. Извлечено {len(all_relations)} связей. Сохранено в relations.json")
