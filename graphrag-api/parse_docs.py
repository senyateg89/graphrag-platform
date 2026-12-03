"""Парсинг HTML-документации Python asyncio -> sections.json. Без изменений."""

import requests
from bs4 import BeautifulSoup
import json

BASE_URL = "https://docs.python.org/3/library/asyncio-task.html"

def parse_page(url):
    print(f"Скачиваем {url}...")
    resp = requests.get(url)
    resp.encoding = 'utf-8'
    soup = BeautifulSoup(resp.text, "lxml")

    sections = []

    for section in soup.find_all("section"):
        section_id = section.get("id", "")

        if not section_id or section_id in ["navigation", "this-page"]:
            continue

        header = section.find(["h1", "h2", "h3"])
        if not header:
            continue

        title = header.get_text(strip=True)
        text = section.get_text(" ", strip=True)

        links = []
        for a in section.find_all("a", href=True):
            href = a["href"]
            if href.startswith("#"):
                links.append(href.lstrip("#"))

        sections.append({
            "id": section_id,
            "title": title,
            "text": text[:2000],
            "links": list(set(links))
        })

    return sections

if __name__ == "__main__":
    sections = parse_page(BASE_URL)

    with open("sections.json", "w", encoding="utf-8") as f:
        json.dump(sections, f, ensure_ascii=False, indent=2)
    print(f"Успех! Спарсено {len(sections)} разделов. Сохранено в sections.json")
