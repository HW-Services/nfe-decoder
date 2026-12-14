# Construa a partir da raiz do repositório:
#   docker build -f api/Dockerfile -t brdocs-api .
FROM python:3.12-slim

WORKDIR /app
COPY requirements-api.txt ./
RUN pip install --no-cache-dir -r requirements-api.txt

COPY brdocs ./brdocs
COPY api ./api

ENV PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "uvicorn api.app:app --host 0.0.0.0 --port ${PORT}"]
