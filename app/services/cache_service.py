import os
import redis
import logging
from typing import Optional
from redis.exceptions import RedisError, ConnectionError, TimeoutError

logger = logging.getLogger(__name__)

class CacheService:
    def __init__(self):
        self.redis_client = None
        self.enabled = True
        self._initialize_redis()
    
    def _initialize_redis(self):
        try:
            redis_host = os.getenv('REDIS_HOST')
            redis_port = int(os.getenv('REDIS_PORT', 6379))
            redis_db = int(os.getenv('REDIS_DB', 0))
            socket_connect_timeout = int(os.getenv('REDIS_SOCKET_CONNECT_TIMEOUT', 5))
            socket_timeout = int(os.getenv('REDIS_SOCKET_TIMEOUT', 5))
            redis_ssl = os.getenv('REDIS_SSL', 'true').lower() == 'true'
            
            if not redis_host:
                logger.warning("Redis host not configured, disabling cache service")
                self.enabled = False
                return
            
            redis_config = {
                'host': redis_host,
                'port': redis_port,
                'db': redis_db,
                'socket_connect_timeout': socket_connect_timeout,
                'socket_timeout': socket_timeout,
                'decode_responses': True,
                'retry_on_timeout': True,
                'retry_on_error': [ConnectionError, TimeoutError]
            }
            
            # Add SSL configuration for ElastiCache Serverless
            if redis_ssl:
                redis_config.update({
                    'ssl': True,
                    'ssl_cert_reqs': None,
                    'ssl_check_hostname': False
                })
            
            self.redis_client = redis.Redis(**redis_config)
            
            # Test connection
            self.redis_client.ping()
            logger.info(f"Redis connected successfully to {redis_host}:{redis_port}")
            
        except Exception as e:
            logger.error(f"Failed to initialize Redis: {e}")
            self.enabled = False
    
    async def acquire_lock(self, key: str, timeout: int = 60, value: str = "locked") -> bool:
        """Acquire distributed lock using Redis SET NX EX"""
        logger.info(f"[REDIS-LOCK-TRY] Attempting lock for key: {key}, value: {value}, timeout: {timeout}s")
        
        if not self.enabled:
            logger.warning(f"[REDIS-DISABLED] Redis disabled, skipping lock acquisition for {key}")
            return True
        
        try:
            result = self.redis_client.set(key, value, nx=True, ex=timeout)
            if result:
                logger.info(f"[REDIS-LOCK-ACQUIRED] ✅ {key} (timeout: {timeout}s, value: {value})")
            else:
                logger.info(f"[REDIS-LOCK-EXISTS] ❌ {key} already locked")
            return bool(result)
        except RedisError as e:
            logger.error(f"[REDIS-LOCK-ERROR] Failed to acquire lock for {key}: {e}")
            return True  # Fail open - allow operation to proceed
    
    async def release_lock(self, key: str) -> bool:
        """Release distributed lock"""
        logger.info(f"[REDIS-LOCK-RELEASE-TRY] Attempting to release lock: {key}")
        
        if not self.enabled:
            logger.warning(f"[REDIS-DISABLED] Redis disabled, cannot release lock for {key}")
            return True
        
        try:
            result = self.redis_client.delete(key)
            logger.info(f"[REDIS-LOCK-RELEASED] ✅ {key} (deleted: {bool(result)})")
            return bool(result)
        except RedisError as e:
            logger.error(f"[REDIS-LOCK-RELEASE-ERROR] Failed to release lock for {key}: {e}")
            return False
    
    def health_check(self) -> bool:
        """Check Redis connectivity"""
        if not self.enabled:
            return False
        
        try:
            self.redis_client.ping()
            return True
        except Exception:
            return False

# Global cache service instance
cache_service = CacheService()