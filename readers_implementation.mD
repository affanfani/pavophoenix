# Redis-Based Race Condition Fix Implementation Plan

## Overview
This document outlines the implementation plan for fixing the FirstLink race condition issue using the deployed ElastiCache Serverless Redis instance. The solution uses distributed locking to prevent duplicate FirstLink API calls that cause duplicate Premium Finance Agreements.

## Current State Analysis

✅ **Infrastructure**: ElastiCache Serverless deployed and accessible  
✅ **Connectivity**: Verified access to `dev-serverless-cache-4g9ldp.serverless.use1.cache.amazonaws.com:6379`  
✅ **Race Condition Identified**: Logs show duplicate `[APP-UPDATE-*]` entries confirming the issue  
✅ **ECS Configuration**: Redis environment variables configured  

## Problem Summary
Multiple concurrent PUT requests to `/api/v1/applications` trigger duplicate quote generation flows that execute in parallel, causing:
- Duplicate `[APP-UPDATE-*]` log entries with same update_id
- Multiple FirstLink API calls for the same application
- Duplicate Premium Finance Agreements in FIRST Insurance system

## Phase 1: Phoenix Code Implementation (4-6 hours)

### 1. Add Redis Dependencies

**File**: `requirements.txt`
```
redis>=4.5.0
```

### 2. Create Cache Service Module

**File**: `app/services/cache_service.py`
```python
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
            
            if not redis_host:
                logger.warning("Redis host not configured, disabling cache service")
                self.enabled = False
                return
            
            self.redis_client = redis.Redis(
                host=redis_host,
                port=redis_port,
                db=redis_db,
                socket_connect_timeout=socket_connect_timeout,
                socket_timeout=socket_timeout,
                decode_responses=True,
                retry_on_timeout=True,
                retry_on_error=[ConnectionError, TimeoutError]
            )
            
            # Test connection
            self.redis_client.ping()
            logger.info(f"Redis connected successfully to {redis_host}:{redis_port}")
            
        except Exception as e:
            logger.error(f"Failed to initialize Redis: {e}")
            self.enabled = False
    
    async def acquire_lock(self, key: str, timeout: int = 60, value: str = "locked") -> bool:
        """Acquire distributed lock using Redis SET NX EX"""
        if not self.enabled:
            logger.warning(f"Redis disabled, skipping lock acquisition for {key}")
            return True
        
        try:
            result = self.redis_client.set(key, value, nx=True, ex=timeout)
            if result:
                logger.info(f"[REDIS-LOCK-ACQUIRED] {key} (timeout: {timeout}s)")
            else:
                logger.info(f"[REDIS-LOCK-EXISTS] {key} already locked")
            return bool(result)
        except RedisError as e:
            logger.error(f"Redis lock acquisition failed for {key}: {e}")
            return True  # Fail open - allow operation to proceed
    
    async def release_lock(self, key: str) -> bool:
        """Release distributed lock"""
        if not self.enabled:
            return True
        
        try:
            result = self.redis_client.delete(key)
            logger.info(f"[REDIS-LOCK-RELEASED] {key}")
            return bool(result)
        except RedisError as e:
            logger.error(f"Redis lock release failed for {key}: {e}")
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
```

### 3. Create Request Deduplication Module

**File**: `app/utils/request_deduplication.py`
```python
import hashlib
import json
from typing import Any, Dict

def generate_request_fingerprint(application_uid: str, policies_data: Any) -> str:
    """Generate unique fingerprint for quote request"""
    # Create deterministic hash of policies data
    policies_str = json.dumps(policies_data, sort_keys=True, default=str)
    policies_hash = hashlib.md5(policies_str.encode()).hexdigest()[:8]
    
    return f"quote_generation:{application_uid}:{policies_hash}"

def should_skip_deduplication(application_uid: str) -> bool:
    """Check if deduplication should be skipped for this application"""
    # Add logic here if certain applications should bypass deduplication
    # For now, apply deduplication to all applications
    return False

class QuoteRequestContext:
    """Context manager for quote request deduplication"""
    
    def __init__(self, application_uid: str, policies_data: Any, timeout: int = 60):
        self.application_uid = application_uid
        self.policies_data = policies_data
        self.timeout = timeout
        self.lock_key = generate_request_fingerprint(application_uid, policies_data)
        self.lock_acquired = False
    
    async def __aenter__(self):
        from app.services.cache_service import cache_service
        
        if should_skip_deduplication(self.application_uid):
            self.lock_acquired = True
            return self
        
        self.lock_acquired = await cache_service.acquire_lock(
            self.lock_key, 
            timeout=self.timeout,
            value=f"processing_{self.application_uid}"
        )
        
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        from app.services.cache_service import cache_service
        
        if self.lock_acquired and not should_skip_deduplication(self.application_uid):
            await cache_service.release_lock(self.lock_key)
    
    def is_duplicate_request(self) -> bool:
        """Check if this is a duplicate request"""
        return not self.lock_acquired
```

### 4. Modify Core Services

**File**: `app/services/application.py` (modifications)
```python
# Add import at the top
from app.utils.request_deduplication import QuoteRequestContext

# Modify the method that triggers quote generation
async def create_or_update_application(self, application_data: dict):
    """Create or update application with race condition protection"""
    application_uid = application_data.get('uid')
    policies_data = application_data.get('policies', [])
    
    # Apply distributed locking for quote generation
    async with QuoteRequestContext(application_uid, policies_data) as context:
        if context.is_duplicate_request():
            logger.info(f"[QUOTE-DEDUP] Duplicate request detected for {application_uid}, returning existing quotes")
            # Return existing quotes instead of generating new ones
            return await self._get_existing_quotes(application_uid)
        
        # Proceed with normal quote generation
        logger.info(f"[QUOTE-LOCK-ACQUIRED] Processing quote generation for {application_uid}")
        return await self._process_quote_generation(application_data)
```

**File**: `app/services/quote_service.py` (modifications)
```python
# Add import at the top
import logging

logger = logging.getLogger(__name__)

async def create_quotes(self, application_uid: str, policies_data: list):
    """Create quotes with deduplication logging"""
    logger.info(f"[QUOTE-BATCH-START] Creating quotes for application {application_uid}")
    
    try:
        # Existing quote creation logic
        quotes = await self._generate_quotes(application_uid, policies_data)
        
        logger.info(f"[QUOTE-BATCH-COMPLETE] Created {len(quotes)} quotes for {application_uid}")
        return quotes
        
    except Exception as e:
        logger.error(f"[QUOTE-BATCH-ERROR] Failed to create quotes for {application_uid}: {e}")
        raise
```

### 5. Configuration Updates

**File**: `app/core/config.py` (additions)
```python
# Add Redis configuration
REDIS_HOST = os.getenv('REDIS_HOST')
REDIS_PORT = int(os.getenv('REDIS_PORT', 6379))
REDIS_DB = int(os.getenv('REDIS_DB', 0))
REDIS_SOCKET_CONNECT_TIMEOUT = int(os.getenv('REDIS_SOCKET_CONNECT_TIMEOUT', 5))
REDIS_SOCKET_TIMEOUT = int(os.getenv('REDIS_SOCKET_TIMEOUT', 5))

# Add health check endpoint
@app.get("/health/redis")
async def redis_health_check():
    from app.services.cache_service import cache_service
    
    if cache_service.health_check():
        return {"status": "healthy", "redis": "connected"}
    else:
        return {"status": "degraded", "redis": "disconnected"}
```

## Phase 2: Testing & Validation (2-3 hours)

### 1. Unit Tests

**File**: `tests/test_cache_service.py`
```python
import pytest
import asyncio
from app.services.cache_service import CacheService

@pytest.fixture
def cache_service():
    return CacheService()

@pytest.mark.asyncio
async def test_lock_acquisition_and_release(cache_service):
    key = "test_lock_key"
    
    # Test lock acquisition
    acquired = await cache_service.acquire_lock(key, timeout=10)
    assert acquired is True
    
    # Test duplicate lock fails
    duplicate = await cache_service.acquire_lock(key, timeout=10)
    assert duplicate is False
    
    # Test lock release
    released = await cache_service.release_lock(key)
    assert released is True
    
    # Test lock can be acquired again after release
    reacquired = await cache_service.acquire_lock(key, timeout=10)
    assert reacquired is True

@pytest.mark.asyncio
async def test_quote_request_context():
    from app.utils.request_deduplication import QuoteRequestContext
    
    application_uid = "app_test_123"
    policies_data = [{"id": 1, "type": "test"}]
    
    async with QuoteRequestContext(application_uid, policies_data) as context1:
        assert not context1.is_duplicate_request()
        
        # Simulate concurrent request
        async with QuoteRequestContext(application_uid, policies_data) as context2:
            assert context2.is_duplicate_request()
```

### 2. Integration Testing

Use the existing race condition test script:

```bash
# Test with the deployed Redis instance
python test_simple_race_condition.py http://localhost:8001 'your-token' app_30FWg0WZiwx0bBgfqsZGb462709 5
```

**Expected Results**:
- Only one `[APP-UPDATE-*]` log entry per unique request fingerprint
- `[QUOTE-DEDUP]` log entries showing duplicate detection
- `[REDIS-LOCK-ACQUIRED]` and `[REDIS-LOCK-RELEASED]` log entries
- Single FirstLink API call per application update

### 3. Monitoring Commands

```bash
# Monitor application logs
tail -f app.log | grep -E "QUOTE-DEDUP|REDIS-LOCK|FIRSTLINK-TRACE"

# Monitor Redis operations
redis-cli -h dev-serverless-cache-4g9ldp.serverless.use1.cache.amazonaws.com -p 6379 monitor
```

## Phase 3: ECS Configuration Verification

### 1. Verify Environment Variables

Ensure Phoenix ECS task definition includes:
```
REDIS_HOST=dev-serverless-cache-4g9ldp.serverless.use1.cache.amazonaws.com
REDIS_PORT=6379
REDIS_DB=0
REDIS_SOCKET_CONNECT_TIMEOUT=5
REDIS_SOCKET_TIMEOUT=5
```

### 2. Health Check Integration

Add Redis health check to deployment pipeline:
```bash
curl http://localhost:8001/health/redis
```

## Implementation Timeline

### Day 1 (Morning - 3 hours)
- ✅ Redis dependencies and cache service
- ✅ Request deduplication module
- ✅ Core service modifications

### Day 1 (Afternoon - 2 hours)
- ✅ Unit tests and local testing
- ✅ Integration testing with race condition script

### Day 2 (1 hour)
- ✅ ECS configuration verification
- ✅ Production deployment and monitoring

## Success Metrics

### Before Implementation
- Multiple `[APP-UPDATE-*]` entries with same update_id
- Duplicate FirstLink API calls
- HTTP 500 errors from concurrent modification conflicts

### After Implementation
- Single `[APP-UPDATE-*]` entry per unique request
- `[QUOTE-DEDUP]` entries showing duplicate detection
- `[REDIS-LOCK-*]` entries showing lock operations
- Elimination of duplicate FirstLink API calls
- Reduced HTTP 500 error rate

## Rollback Plan

1. **Feature Flag**: Add environment variable `ENABLE_REDIS_DEDUPLICATION=false`
2. **Graceful Degradation**: Cache service fails open if Redis unavailable
3. **No Breaking Changes**: Existing API contracts remain unchanged
4. **Monitoring**: Redis health check endpoint for operational visibility

## Risk Mitigation

1. **Redis Unavailability**: Service continues with existing behavior
2. **Lock Timeout**: 60-second timeout prevents indefinite locks
3. **Memory Usage**: Lock keys are small and auto-expire
4. **Performance**: Redis operations are sub-millisecond
5. **Monitoring**: Comprehensive logging for troubleshooting

## Production Deployment Checklist

- [ ] Redis dependencies added to requirements.txt
- [ ] All code changes implemented and tested locally
- [ ] Unit tests passing
- [ ] Integration tests with race condition script successful
- [ ] ECS environment variables configured
- [ ] Redis health check endpoint working
- [ ] Monitoring and alerting configured
- [ ] Documentation updated
- [ ] Team trained on new logging patterns

---

**This implementation will eliminate the FirstLink race condition while maintaining system reliability and providing comprehensive monitoring capabilities.**