
FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY Step_3_Automated_Ingestion/ ./Step_3_Automated_Ingestion/

RUN mkdir -p /app/data/raw

CMD ["python", "src/scheduled_ingestion.py"]
