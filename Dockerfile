FROM python:3.13.3-alpine3.21

# Avoid writing .pyc files and buffer logs
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
COPY pipe.yml .

RUN pip install --no-cache-dir -r requirements.txt

COPY app/ .

ENTRYPOINT ["python", "/app/pipe.py"]
