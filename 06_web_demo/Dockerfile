# Build alpha_v4.so desde el fuente C y lanza el servidor FastAPI.
FROM python:3.11-slim

RUN apt-get update && apt-get install -y gcc && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Compilar la librería compartida
COPY alpha_v4.c .
RUN gcc -O2 -shared -fPIC -o alpha_v4.so alpha_v4.c

# Dependencias Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Código de la aplicación
COPY api_server.py .
COPY frontend/ ./frontend/

EXPOSE 8000

CMD ["python", "api_server.py"]
