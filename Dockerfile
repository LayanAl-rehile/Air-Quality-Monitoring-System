FROM python:3.13.18-slim

ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY Step_3_Automated_Ingestion/ ./Step_3_Automated_Ingestion/
COPY Step_4_Data_Transformation/ ./Step_4_Data_Transformation/

RUN mkdir -p /app/data/raw

CMD ["python", "src/scheduled_ingestion.py"]
