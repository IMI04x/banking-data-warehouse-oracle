FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Dépendances Python
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Code SQL, scripts ETL/OLAP et Tableau de bord BI
COPY sql/ ./sql/
COPY scripts/ ./scripts/
COPY app/ ./app/
COPY .streamlit/ ./.streamlit/

RUN mkdir -p /app/data/raw /app/data/cleaned /app/output

CMD ["python", "scripts/run_pipeline.py"]
