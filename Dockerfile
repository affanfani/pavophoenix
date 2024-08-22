#FROM python:3.12-slim
FROM 407400100803.dkr.ecr.us-east-1.amazonaws.com/sharedsvc-phoenix-api-base-image-ecr:latest 

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=100\
    PYTHONPATH=/app \
    PYTHONWARNINGS="ignore"

WORKDIR /app

COPY . .

EXPOSE 80

CMD echo "[INFO] Running DB migrations..." \
    && alembic upgrade head \
    && echo "[INFO] Starting the uvicorn server..."\
    && uvicorn main:app --host 0.0.0.0 --port 80      
