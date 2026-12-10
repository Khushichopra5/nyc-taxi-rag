FROM python:3.11-slim

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements-dashboard.txt .
RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir -r requirements-dashboard.txt

COPY dashboard ./dashboard
ENV PYTHONPATH=/app
ENV DATA_DIR=/app/data
ENV API_URL=http://api:8000

EXPOSE 8501
CMD ["streamlit", "run", "dashboard/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
