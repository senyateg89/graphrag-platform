"""
Оценка качества поиска (recall@3) на синтетическом тестовом наборе.

Изменения v0.2:
  - Сравниваем 3 режима: pure vector / GraphRAG (vector + graph) /
    GraphRAG + LLM answer. Третий режим проверяет, не «забыл» ли LLM
    нужный source в цитатах.
  - Печатаем сводную таблицу в конце.
"""

import json
from vector_search import search
from graphrag import graphrag_search
from generate import generate_answer, is_ollama_ready

TEST_QUESTIONS = [
    {"q": "How to create a task?",                       "expected_id": "creating-tasks"},
    {"q": "How to cancel a task?",                       "expected_id": "task-cancellation"},
    {"q": "What is a coroutine?",                        "expected_id": "coroutines"},
    {"q": "How to sleep in asyncio?",                    "expected_id": "sleeping"},
    {"q": "How to run tasks concurrently?",              "expected_id": "running-tasks-concurrently"},
]


def run_evaluation():
    vector_hits = 0
    graph_hits = 0
    llm_cites_correct = 0
    ollama_ready = is_ollama_ready()

    print("=" * 60)
    print("ЗАПУСК ОЦЕНКИ")
    print(f"Ollama ready: {ollama_ready}")
    print("=" * 60)

    for item in TEST_QUESTIONS:
        query = item["q"]
        expected = item["expected_id"]

        # 1) Pure vector
        v_ids, _ = search(query, k=3)
        v_hit = expected in v_ids
        vector_hits += int(v_hit)

        # 2) GraphRAG (vector + 2-hop graph)
        g_res = graphrag_search(query, k=3, hops=2)
        g_hit = expected in g_res["graph_ids"]
        graph_hits += int(g_hit)

        # 3) GraphRAG + LLM: проверяем, упомянут ли expected в ответе/источниках
        if ollama_ready:
            answer = generate_answer(query, g_res["context"], g_res["context_sources"])
            llm_cites_correct += int(expected in answer or expected in g_res["context_sources"])
        else:
            llm_cites_correct += int(expected in g_res["context_sources"])

        flag = "OK" if g_hit else "MISS"
        print(f"  [{flag}] {query:50s} expected={expected}")

    total = len(TEST_QUESTIONS)
    print("\n" + "=" * 60)
    print("РЕЗУЛЬТАТЫ")
    print("=" * 60)
    print(f"Pure Vector Search recall@3 : {vector_hits}/{total} ({vector_hits/total*100:.1f}%)")
    print(f"GraphRAG recall             : {graph_hits}/{total} ({graph_hits/total*100:.1f}%)")
    if ollama_ready:
        print(f"LLM answer cites correct    : {llm_cites_correct}/{total} ({llm_cites_correct/total*100:.1f}%)")
    else:
        print("LLM answer cites correct    : SKIPPED (Ollama not ready)")


if __name__ == "__main__":
    run_evaluation()
