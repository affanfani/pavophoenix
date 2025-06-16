#FROM python:3.12-slim
#FROM 407400100803.dkr.ecr.us-east-1.amazonaws.com/sharedsvc-phoenix-api-base-image-ecr:latest 
FROM 407400100803.dkr.ecr.us-east-1.amazonaws.com/sharedsvc-phoenix-api-base-image-ecr@sha256:937e16e931f5f7ff1bd72b49a2c528afcbc272b9aa34abd275baa8062cc2dfcc

# BUILD_ENV: build-time argument that can be overridden during `docker build`
ARG BUILD_ENV=prod

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=100\
    PYTHONPATH=/app \
    PYTHONWARNINGS="ignore" \
    ENVIRONMENT=$BUILD_ENV  
    # Default environment, can be overridden by docker build --build-arg ENVIRONMENT=dev to skip DB migrations in non-prod

WORKDIR /app

COPY . .

EXPOSE 80

CMD if [ "$ENVIRONMENT" = "dev" ]; then \
        echo "[INFO] Skipping DB migrations in development environment..."; \
    else \
        echo "[INFO] Running DB migrations..."; \
        alembic upgrade head; \
    fi \
    && echo "[INFO] Starting the uvicorn server..." \
    && uvicorn main:app --host 0.0.0.0 --port 80
