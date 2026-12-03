"""Построение графа знаний (NetworkX) из sections.json. Без изменений."""

import json
import networkx as nx

def load_or_build_graph():

    with open("sections.json", encoding="utf-8") as f:
        sections = json.load(f)

    G = nx.DiGraph()

    for sec in sections:
        G.add_node(sec["id"], title=sec["title"])

    id_set = {sec["id"] for sec in sections}
    for sec in sections:
        for link in sec["links"]:
            target = link.lstrip("#")
            if target in id_set and target != sec["id"]:
                G.add_edge(sec["id"], target, relation="references")

    return G


if __name__ == "__main__":
    G = load_or_build_graph()
    print(f"Узлов: {G.number_of_nodes()}, Рёбер: {G.number_of_edges()}")

    try:
        import matplotlib.pyplot as plt
        plt.figure(figsize=(12, 8))
        pos = nx.spring_layout(G, k=0.5, seed=42)
        nx.draw(G, pos, with_labels=True, node_size=500, font_size=6, arrows=True)
        plt.savefig("graph.png", dpi=150)
        print("Граф сохранён в файл graph.png")
    except ImportError:
        print("Библиотека matplotlib не установлена, картинка не сохранена.")
