FROM python:3.12-slim                                   
                                                        
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=100                             
                                                        

RUN apt-get update && apt-get install -y --no-install-recommends  \
    gcc pkg-config libmariadb-dev-compat libmariadb-dev \
    locales && apt-get clean                                                

RUN sed -i '/en_US.UTF-8/s/^# //g' /etc/locale.gen && locale-gen                                          

ENV LANG en_US.UTF-8                                    
ENV LANGUAGE en_US:en                                   
ENV LC_ALL en_US.UTF-8                                  

WORKDIR /app                                            
                                                        
COPY requirements.txt .                                 
                                                        
RUN echo "[INFO] Installing Python dependencies..." \   
    && pip install --no-cache-dir -r requirements.txt \ 
    && echo "[INFO] Python dependencies installed."     
