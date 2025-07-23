import hashlib
import json
from typing import Any, Dict
from app.core.log import logger


def generate_request_fingerprint(application_uid: str, policies_data: Any) -> str:
    """Generate unique fingerprint for quote request"""
    # Create deterministic hash of policies data
    policies_str = json.dumps(policies_data, sort_keys=True, default=str)
    policies_hash = hashlib.md5(policies_str.encode()).hexdigest()[:8]

    fingerprint = f"quote_generation:{application_uid}:{policies_hash}"
    logger.info(f"[DEDUP-FINGERPRINT] Generated: {fingerprint}")
    return fingerprint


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

        logger.info(
            f"[DEDUP-CONTEXT] Entering context for {self.application_uid}, key: {self.lock_key}"
        )

        if should_skip_deduplication(self.application_uid):
            logger.info(
                f"[DEDUP-SKIP] Skipping deduplication for {self.application_uid}"
            )
            self.lock_acquired = True
            return self

        logger.info(f"[DEDUP-LOCK-ATTEMPT] Attempting to acquire lock: {self.lock_key}")
        self.lock_acquired = await cache_service.acquire_lock(
            self.lock_key,
            timeout=self.timeout,
            value=f"processing_{self.application_uid}",
        )

        if self.lock_acquired:
            logger.info(
                f"[DEDUP-LOCK-SUCCESS] Acquired lock for {self.application_uid}"
            )
        else:
            logger.info(
                f"[DEDUP-LOCK-FAILED] Failed to acquire lock, duplicate detected for {self.application_uid}"
            )

        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        from app.services.cache_service import cache_service

        logger.info(f"[DEDUP-CONTEXT] Exiting context for {self.application_uid}")

        if self.lock_acquired and not should_skip_deduplication(self.application_uid):
            logger.info(f"[DEDUP-LOCK-RELEASE] Releasing lock: {self.lock_key}")
            await cache_service.release_lock(self.lock_key)
        else:
            logger.info(
                f"[DEDUP-LOCK-SKIP-RELEASE] No lock to release for {self.application_uid}"
            )

    def is_duplicate_request(self) -> bool:
        """Check if this is a duplicate request"""
        return not self.lock_acquired
