FROM python:3.12-slim                                   
                                                        
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=100                             
                                                        
# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends  \
    gcc pkg-config libmariadb-dev-compat libmariadb-dev \
    locales && apt-get clean                                                

# Configure locale
RUN sed -i '/en_US.UTF-8/s/^# //g' /etc/locale.gen && locale-gen                                          

ENV LANG en_US.UTF-8                                    
ENV LANGUAGE en_US:en                                   
ENV LC_ALL en_US.UTF-8                                  

WORKDIR /app                                            
                                                        
COPY requirements.txt .                                 

# Log versions for debugging
RUN echo "[INFO] Python version: $(python --version)" && \
    echo "[INFO] Pip version: $(pip --version)"

# Install dependencies with verbose logging
RUN echo "[INFO] Installing Python dependencies..." && \
    pip install --no-cache-dir -v -r requirements.txt 2>&1 | tee /app/pip_install.log && \
    echo "[INFO] Python dependencies installed." && \
    pip freeze > /app/installed_requirements.txt && \
    echo "[INFO] Requirements freeze completed."

# Add verification steps
RUN echo "[INFO] Verifying installations..." && \
    pip check 2>&1 | tee /app/pip_check.log || true && \
    echo "[INFO] Checking if all packages are installed..." && \
    pip list --format=freeze | cut -d '=' -f1 > /app/installed_packages.txt && \
    if ! diff -u <(sort /app/installed_packages.txt) <(sort -u requirements.txt | cut -d '=' -f1); then \
        echo "[ERROR] Not all packages from requirements.txt are installed."; \
        exit 1; \
    else \
        echo "[INFO] All packages from requirements.txt are installed."; \
    fi && \
    echo "[INFO] Testing uvicorn..." && \
    if ! python -c "import uvicorn; print(uvicorn.__version__)"; then \
        echo "[ERROR] Failed to import uvicorn"; \
        exit 1; \
    fi
