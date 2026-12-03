"""
Векторный поиск по sections.json через sentence-transformers + ChromaDB.

Изменения v0.2:
  - init_db идемпотентна: не пересчитывает эмбеддинги, если коллекция
    уже заполнена. Раньше каждый импорт модуля запускал пересчёт (~30сек).
  - Коллекция создаётся через get_or_create, без падений на повторном старте.
  - Модель эмбеддингов подгружается один раз на уровне модуля.
"""

import os
import json
from sentence_transformers import SentenceTransformer
import chromadb

# Загружаем модель один раз (модуль импортируется в нескольких местах)
print("[vector_search] Загружаем модель эмбеддингов all-MiniLM-L6-v2...")
model = SentenceTransformer("all-MiniLM-L6-v2")

client = chromadb.Client()


def _get_or_create_collection():
    try:
        return client.get_collection("docs")
    except Exception:
        return client.create_collection("docs")


collection = _get_or_create_collection()


def init_db():
    """Заполняет коллекцию, если она пуста. Безопасно вызывать много раз."""
    if collection.count() > 0:
        print(f"[vector_search] Уже загружено {collection.count()} документов, пропускаем.")
        return

    if not os.path.exists("sections.json"):
        print("[vector_search] sections.json не найден. Сначала запустите parse_docs.py")
        return

    with open("sections.json", encoding="utf-8") as f:
        sections = json.load(f)

    texts = [sec["text"] for sec in sections]
    ids = [sec["id"] for sec in sections]
    print(f"[vector_search] Считаем эмбеддинги для {len(texts)} разделов...")
    embeddings = model.encode(texts, show_progress_bar=True).tolist()
    collection.add(embeddings=embeddings, documents=texts, ids=ids)
    print(f"[vector_search] База готова: {len(ids)} документов.")


def search(query, k=3):
    q_emb = model.encode([query]).tolist()
    results = collection.query(query_embeddings=q_emb, n_results=k)
    return results["ids"][0], results["documents"][0]


# При импорте модуля — автоинициализация, если рядом есть sections.json.
# Это сохраняет обратную совместимость с evaluate.py и CLI-запусками.
if os.path.exists("sections.json"):
    init_db()


if __name__ == "__main__":
    init_db()
    ids, docs = search("What is deprecated in asyncio?")
    print("Найдено:", ids)
