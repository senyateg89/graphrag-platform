# ComfyUI workload (IMAGE) — временно отключён

ComfyUI отключён в `docker-compose.yml`, потому что официальный образ
живёт только на `ghcr.io/comfyanonymous/comfyui`, а ghcr.io из Беларуси
часто блокируется. Остальной стек (ollama, openwebui, graphrag-api, db)
работает без ComfyUI — он auxiliary.

## Как поднять ComfyUI локально (если очень нужно)

### Вариант 1: собрать образ из Dockerfile

Создайте `comfyui/Dockerfile`:

```dockerfile
FROM pytorch/pytorch:2.3.1-cuda12.1-cudnn8-runtime

WORKDIR /workspace
RUN apt-get update && apt-get install -y git && rm -rf /var/lib/apt/lists/*
RUN git clone https://github.com/comfyanonymous/ComfyUI.git /workspace/ComfyUI
WORKDIR /workspace/ComfyUI
RUN pip install -r requirements.txt
EXPOSE 8188
CMD ["python", "main.py", "--listen", "0.0.0.0", "--port", "8188"]
```

И добавьте в `docker-compose.yml`:

```yaml
  comfyui:
    build: ./comfyui
    container_name: comfyui
    restart: unless-stopped
    ports:
      - "8188:8188"
    volumes:
      - comfyui_models:/workspace/ComfyUI/models
      - comfyui_output:/workspace/ComfyUI/output
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]
```

Требует GPU (на CPU image-gen не работает).

### Вариант 2: запустить вне Docker

Если у вас уже стоит Python + CUDA на хосте — проще запустить ComfyUI напрямую:

```powershell
git clone https://github.com/comfyanonymous/ComfyUI.git
cd ComfyUI
pip install -r requirements.txt
python main.py --listen 0.0.0.0 --port 8188
```

В браузере: `http://localhost:8188`.

Модели (checkpoint/vae/loras) кладите в `ComfyUI/models/`.
