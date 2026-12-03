# Если `ollama pull llama3.2:3b` висит

`registry.ollama.ai` из Беларуси иногда работает медленно или рвётся.
Альтернатива — скачать GGUF-файл модели вручную с зеркала и импортировать.

## Шаг 1. Скачать GGUF

Llama 3.2 3B Instruct в формате GGUF (квантизация Q4_K_M, ~2 GB):

Зеркало hf-mirror.com (работает из BY):
```
https://hf-mirror.com/bartowski/Llama-3.2-3B-Instruct-GGUF/resolve/main/Llama-3.2-3B-Instruct-Q4_K_M.gguf
```

(На Ollama модель называется `llama3.2:3b` — без `-instruct`, т.к. она
уже instruction-tuned по умолчанию. Но в HuggingFace-репозитории
`Llama-3.2-3B-Instruct-GGUF` слово Instruct в названии есть.)

Скачайте файл в любую папку на хосте, например `C:\Users\User\Downloads\`.

## Шаг 2. Положить GGUF внутрь контейнера ollama

```powershell
docker cp C:\Users\User\Downloads\Llama-3.2-3B-Instruct-Q4_K_M.gguf ollama:/root/.ollama/Llama-3.2-3B-Instruct-Q4_K_M.gguf
```

## Шаг 3. Создать кастомную модель из локального GGUF

Создайте файл `ollama/Modelfile.local`:

```
FROM /root/.ollama/Llama-3.2-3B-Instruct-Q4_K_M.gguf

PARAMETER temperature 0.1
PARAMETER top_p 0.9
PARAMETER num_ctx 4096
PARAMETER stop "[/INST]"

SYSTEM """
Ты — технический ассистент по документации Python asyncio.
Отвечай кратко, по делу, на русском языке.
Опирайся ТОЛЬКО на предоставленный контекст из графа знаний.
Если контекста недостаточно — честно скажи, чего не хватает.
В конце ответа укажи использованные источники в формате:
  Источники: [section_id_1], [section_id_2]
Не выдумывай разделы и API, которых нет в контексте.
"""
```

Скопируйте Modelfile в контейнер и соберите модель:

```powershell
docker cp ollama/Modelfile.local ollama:/Modelfile.local
docker compose exec ollama ollama create asyncio-rag -f /Modelfile.local
docker compose exec ollama ollama list   # должно показать asyncio-rag
```

## Шаг 4. Запустить graphrag-api без ollama-init

Если вы импортировали модель вручную, ollama-init не нужен. Закомментируйте
в `docker-compose.yml` блок `ollama-init:` целиком и в сервисе `graphrag-api`
уберите зависимость `ollama-init: condition: service_completed_successfully`.

После этого:
```powershell
docker compose up -d
```
