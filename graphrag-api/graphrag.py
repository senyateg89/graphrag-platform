"""
GraphRAG: векторный поиск + обход графа знаний.

Изменения v0.2:
  - Возвращаем context_sources: список id, которые реально попали в контекст
    (нужно для цитирования источников в ответе LLM).
  - Контекст собираем в порядке убывания релевантности (сначала seed-узлы).
"""

import json
from vector_search import search
from build_graph import load_or_build_graph

# Граф строится один раз при импорте модуля
print("[graphrag] Строим граф...")
G = load_or_build_graph()


def graph_expand(start_ids, hops=2):
    """Обход графа в ширину на hops шагов от найденных узлов."""
    visited = set(start_ids)
    frontier = set(start_ids)

    for _ in range(hops):
        next_frontier = set()
        for node in frontier:
            if node in G:
                next_frontier.update(G.successors(node))
                next_frontier.update(G.predecessors(node))
        next_frontier -= visited
        visited.update(next_frontier)
        frontier = next_frontier

    return visited


def graphrag_search(query, k=3, hops=2):
    """
    Возвращает:
      query             — исходный вопрос
      vector_ids        — топ-k id от векторного поиска (seed)
      graph_ids         — все id, достигнутые обходом графа
      context_sources   — id, реально попавшие в контекст (top-N)
      context           — собранный текст контекста
    """
    # 1) Векторный поиск
    ids, _ = search(query, k=k)

    # 2) Расширение графом
    expanded = graph_expand(ids, hops=hops)

    # 3) Загружаем секции (нужно для текста контекста)
    with open("sections.json", encoding="utf-8") as f:
        sections = {s["id"]: s for s in json.load(f)}

    # 4) Порядок: сначала seed (vector_ids) в исходном порядке,
    #    потом остальные из expanded
    ordered_ids = list(ids) + [x for x in expanded if x not in ids]

    context_parts = []
    used_sources = []
    for node_id in ordered_ids[:8]:  # ограничиваем контекст top-8
        if node_id in sections:
            sec = sections[node_id]
            context_parts.append(f"[{sec['title']}]\n{sec['text']}")
            used_sources.append(node_id)

    context = "\n\n".join(context_parts)

    return {
        "query": query,
        "vector_ids": list(ids),
        "graph_ids": list(expanded),
        "context_sources": used_sources,
        "context": context,
    }


if __name__ == "__main__":
    print("\n--- ТЕСТ ---")
    result = graphrag_search("What is deprecated in asyncio?")
    print("Vector IDs:", result["vector_ids"])
    print("Graph IDs (всего):", len(result["graph_ids"]))
    print("Context sources:", result["context_sources"])
    print("\nКонтекст (первые 300 символов):")
    print(result["context"][:300])
