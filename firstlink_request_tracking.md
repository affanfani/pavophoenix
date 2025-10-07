# FirstLink Request Tracking Implementation Plan

## Overview
Implement a request tracking mechanism to prevent duplicate quote requests to FIRST Insurance within a 60-second window.

## Detailed Implementation Steps

### 1. Create Database Model - QuoteRequestTracker
**File**: `app/models/application/quote_request_tracker.py`

```python
from datetime import datetime
from sqlalchemy import Column, String, Integer, DateTime, Index, UniqueConstraint, func
from app.db.base import Base

class QuoteRequestTracker(Base):
    __tablename__ = "quote_request_trackers"
    
    id = Column(Integer, primary_key=True, nullable=False)
    application_id = Column(Integer, nullable=False, index=True)
    provider_uid = Column(String(35), nullable=False, index=True)
    request_hash = Column(String(64), nullable=False, unique=True)
    request_timestamp = Column(DateTime, nullable=False, server_default=func.now())
    created_at = Column(DateTime, server_default=func.now())
    
    # Composite index for efficient lookups
    __table_args__ = (
        Index('idx_app_provider_timestamp', 'application_id', 'provider_uid', 'request_timestamp'),
        UniqueConstraint('request_hash', name='uq_request_hash'),
    )
```

### 2. Create Alembic Migration
**Command**: `alembic revision --autogenerate -m "add quote request tracker table"`

The migration file will be auto-generated with a timestamp. Expected content:

```python
"""add quote request tracker table

Revision ID: [auto-generated]
Revises: [previous-revision]
Create Date: [timestamp]

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '[auto-generated]'
down_revision: Union[str, None] = '[previous-revision]'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.create_table(
        'quote_request_trackers',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('application_id', sa.Integer(), nullable=False),
        sa.Column('provider_uid', sa.String(length=35), nullable=False),
        sa.Column('request_hash', sa.String(length=64), nullable=False),
        sa.Column('request_timestamp', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('request_hash', name='uq_request_hash')
    )
    op.create_index('idx_app_provider_timestamp', 'quote_request_trackers', 
                    ['application_id', 'provider_uid', 'request_timestamp'])
    op.create_index('ix_quote_request_trackers_application_id', 'quote_request_trackers', ['application_id'])
    op.create_index('ix_quote_request_trackers_provider_uid', 'quote_request_trackers', ['provider_uid'])

def downgrade() -> None:
    op.drop_index('ix_quote_request_trackers_provider_uid', 'quote_request_trackers')
    op.drop_index('ix_quote_request_trackers_application_id', 'quote_request_trackers')
    op.drop_index('idx_app_provider_timestamp', 'quote_request_trackers')
    op.drop_table('quote_request_trackers')
```

### 3. Update FirstLinkService with Request Tracking
**File**: `app/services/providers/firstlink.py`

#### Add imports at the top of the file:
```python
import hashlib
from datetime import datetime, timedelta
from app.models.application.quote_request_tracker import QuoteRequestTracker
```

#### Modify the `create_quote` method:
```python
async def create_quote(self, finance_application: FinanceApplicationDTO, endorsement_uid=None) -> FAQuoteDTO:
    """
    Creates a quote for the given finance application.

    Args:
        finance_application (FinanceApplicationDTO): The finance application for which to create a quote.
        endorsement_uid (str, optional): The UID of the endorsement if applicable.

    Returns:
        FAQuoteDTO: The quote data for the created quote.
    
    Raises:
        None.
    """
    
    logger.info(f"Creating quote for FirstLink provider: {self.provider.short_name}")
    
    self.finance_application = finance_application

    # Check for duplicate requests before proceeding
    if not self._check_duplicate_request():
        logger.warning(
            f"Duplicate quote request detected for application {self.finance_application.application_id} "
            f"and provider {self.provider.provider_uid}. Skipping request to FIRST API."
        )
        # Return None to indicate no quote was created (duplicate detected)
        return None

    if self.endorsement_uid:
        return await self.import_ap_quote()
    
    # Track this request before making the API call
    self._track_request()
    
    quote_request_body_data = await self.generate_body_data()

    logger.debug(f"Quote Request Body Data for {self.provider.short_name}: {quote_request_body_data}")
    
    headers = {
        "Content-Type": "text/plain",
    }

    logger.info(f"Creating quote request for provider: {self.provider.short_name}")
    logger.info(self.url)
    logger.info(headers)
    logger.info(quote_request_body_data)

    # ... rest of the existing method code ...
```

#### Add helper methods to the FirstLinkService class:
```python
def _generate_request_hash(self) -> str:
    """
    Generate a unique hash for this request based on application ID, provider UID, and time window.
    The time window is rounded to the nearest minute to create a consistent hash within that window.
    
    Returns:
        str: SHA256 hash of the request data
    """
    # Round timestamp to nearest minute for consistent hashing within time window
    timestamp_minute = int(datetime.now().timestamp() / 60)
    data = f"{self.finance_application.application_id}:{self.provider.provider_uid}:{timestamp_minute}"
    return hashlib.sha256(data.encode()).hexdigest()

def _check_duplicate_request(self) -> bool:
    """
    Check if a similar request was made in the last 60 seconds.
    
    Returns:
        bool: True if request should proceed, False if duplicate detected
    """
    sixty_seconds_ago = datetime.now() - timedelta(seconds=60)
    
    existing_request = self.db.query(QuoteRequestTracker).filter(
        QuoteRequestTracker.application_id == self.finance_application.application_id,
        QuoteRequestTracker.provider_uid == self.provider.provider_uid,
        QuoteRequestTracker.request_timestamp >= sixty_seconds_ago
    ).first()
    
    if existing_request:
        logger.warning(
            f"Found existing request for application {self.finance_application.application_id} "
            f"and provider {self.provider.provider_uid} made at {existing_request.request_timestamp}. "
            f"Time since last request: {(datetime.now() - existing_request.request_timestamp).total_seconds()} seconds"
        )
        return False
    
    return True

def _track_request(self) -> None:
    """
    Track this request to prevent duplicates.
    Uses the request hash for uniqueness and logs any tracking failures.
    """
    request_hash = self._generate_request_hash()
    
    tracker = QuoteRequestTracker(
        application_id=self.finance_application.application_id,
        provider_uid=self.provider.provider_uid,
        request_hash=request_hash,
        request_timestamp=datetime.now()
    )
    
    try:
        self.db.add(tracker)
        self.db.commit()
        logger.info(
            f"Tracked quote request for application {self.finance_application.application_id} "
            f"with hash {request_hash}"
        )
    except Exception as e:
        # If hash already exists, it's a duplicate - rollback
        self.db.rollback()
        logger.warning(f"Request tracking failed (likely duplicate within same minute): {e}")

@staticmethod
def cleanup_old_tracking_records(db: Session, days_to_keep: int = 7) -> int:
    """
    Remove tracking records older than specified days.
    This should be called periodically (e.g., via cron job) to prevent table growth.
    
    Args:
        db: Database session
        days_to_keep: Number of days of records to retain
        
    Returns:
        int: Number of records deleted
    """
    cutoff_date = datetime.now() - timedelta(days=days_to_keep)
    
    deleted_count = db.query(QuoteRequestTracker).filter(
        QuoteRequestTracker.created_at < cutoff_date
    ).delete()
    
    db.commit()
    logger.info(f"Cleaned up {deleted_count} old tracking records older than {cutoff_date}")
    
    return deleted_count
```

### 4. Add Unit Tests
**File**: `tests/test_firstlink_deduplication.py`

```python
import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, patch
from app.services.providers.firstlink import FirstLinkService
from app.models.application.quote_request_tracker import QuoteRequestTracker
from app.models.provider.provider import Provider
from app.schemas.finance_application import FinanceApplicationDTO

class TestFirstLinkDeduplication:
    
    @pytest.fixture
    def mock_provider(self):
        provider = Mock(spec=Provider)
        provider.provider_uid = "test_firstlink_uid"
        provider.short_name = "FirstLink"
        return provider
    
    @pytest.fixture
    def mock_finance_application(self):
        fa = Mock(spec=FinanceApplicationDTO)
        fa.application_id = 12345
        return fa
    
    def test_duplicate_request_detection(self, db_session, mock_provider, mock_finance_application):
        """Test that duplicate requests within 60 seconds are detected"""
        service = FirstLinkService(db_session, mock_provider)
        service.finance_application = mock_finance_application
        
        # First request should be allowed
        assert service._check_duplicate_request() is True
        service._track_request()
        
        # Second request within 60 seconds should be blocked
        assert service._check_duplicate_request() is False
    
    def test_request_allowed_after_timeout(self, db_session, mock_provider, mock_finance_application):
        """Test that requests are allowed after the 60-second window"""
        service = FirstLinkService(db_session, mock_provider)
        service.finance_application = mock_finance_application
        
        # Create old tracking record (61 seconds ago)
        old_tracker = QuoteRequestTracker(
            application_id=mock_finance_application.application_id,
            provider_uid=mock_provider.provider_uid,
            request_hash="old_hash",
            request_timestamp=datetime.now() - timedelta(seconds=61)
        )
        db_session.add(old_tracker)
        db_session.commit()
        
        # Request should be allowed
        assert service._check_duplicate_request() is True
    
    def test_different_applications_allowed(self, db_session, mock_provider, mock_finance_application):
        """Test that different applications can make requests simultaneously"""
        service1 = FirstLinkService(db_session, mock_provider)
        service1.finance_application = mock_finance_application
        
        # Track first application
        assert service1._check_duplicate_request() is True
        service1._track_request()
        
        # Different application should be allowed
        fa2 = Mock(spec=FinanceApplicationDTO)
        fa2.application_id = 67890
        service2 = FirstLinkService(db_session, mock_provider)
        service2.finance_application = fa2
        
        assert service2._check_duplicate_request() is True
    
    def test_cleanup_old_records(self, db_session):
        """Test cleanup of old tracking records"""
        # Create old and new records
        old_record = QuoteRequestTracker(
            application_id=1,
            provider_uid="test_provider",
            request_hash="old_hash",
            created_at=datetime.now() - timedelta(days=8)
        )
        new_record = QuoteRequestTracker(
            application_id=2,
            provider_uid="test_provider",
            request_hash="new_hash",
            created_at=datetime.now() - timedelta(days=1)
        )
        
        db_session.add_all([old_record, new_record])
        db_session.commit()
        
        # Run cleanup
        deleted_count = FirstLinkService.cleanup_old_tracking_records(db_session, days_to_keep=7)
        
        # Verify only old record was deleted
        assert deleted_count == 1
        remaining_records = db_session.query(QuoteRequestTracker).all()
        assert len(remaining_records) == 1
        assert remaining_records[0].application_id == 2
    
    @patch('app.services.providers.firstlink.aiohttp.ClientSession')
    async def test_create_quote_with_duplicate_detection(
        self, mock_session, db_session, mock_provider, mock_finance_application
    ):
        """Test that create_quote returns None when duplicate is detected"""
        service = FirstLinkService(db_session, mock_provider)
        
        # Pre-create a tracking record
        tracker = QuoteRequestTracker(
            application_id=mock_finance_application.application_id,
            provider_uid=mock_provider.provider_uid,
            request_hash="existing_hash",
            request_timestamp=datetime.now()
        )
        db_session.add(tracker)
        db_session.commit()
        
        # Attempt to create quote should return None
        result = await service.create_quote(mock_finance_application)
        assert result is None
        
        # Verify no API call was made
        mock_session.assert_not_called()
```

### 5. Integration Testing Plan

1. **Local Testing**:
   - Create test application
   - Attempt rapid successive quote creations
   - Verify only one request reaches FIRST API
   - Check logs for duplicate detection messages

2. **Staging Testing**:
   - Deploy to staging environment
   - Test with real FIRST credentials
   - Simulate user double-clicks
   - Monitor FIRST portal for duplicates

3. **Load Testing**:
   - Simulate concurrent requests for same application
   - Verify deduplication under load
   - Measure performance impact

### 6. Monitoring & Logging

Add the following log statements throughout the implementation:

```python
# When duplicate detected:
logger.warning(f"Duplicate quote request blocked - Application: {app_id}, Provider: {provider_uid}, Last request: {timestamp}")

# When request is tracked:
logger.info(f"Quote request tracked - Application: {app_id}, Provider: {provider_uid}, Hash: {hash}")

# When tracking fails:
logger.error(f"Failed to track request - Application: {app_id}, Error: {error}")

# Cleanup operations:
logger.info(f"Cleanup completed - Removed {count} records older than {days} days")
```

### 7. Deployment Steps

1. **Development**:
   ```bash
   # Create model file
   touch app/models/application/quote_request_tracker.py
   # Add model code
   
   # Generate migration
   alembic revision --autogenerate -m "add quote request tracker table"
   
   # Review generated migration
   # Apply migration
   alembic upgrade head
   ```

2. **Code Updates**:
   - Update FirstLinkService with tracking logic
   - Add unit tests
   - Run tests locally

3. **Staging Deployment**:
   - Deploy code to staging
   - Run migration on staging DB
   - Test thoroughly
   - Monitor logs

4. **Production Deployment**:
   - Deploy during low-traffic window
   - Run migration
   - Monitor closely for first hour
   - Check FIRST portal for duplicates

### 8. Rollback Plan

If issues arise:

1. **Code Rollback**:
   - Remove duplicate checking from `create_quote`
   - Deploy previous version

2. **Database Rollback**:
   ```bash
   alembic downgrade -1
   ```

3. **Data Cleanup** (if needed):
   ```sql
   TRUNCATE TABLE quote_request_trackers;
   ```

### 9. Success Metrics

- **Primary**: Zero duplicate Premium Finance Agreements in FIRST portal
- **Performance**: < 10ms overhead for duplicate checking
- **Reliability**: 100% of duplicates detected and logged
- **Maintenance**: Table size remains manageable with cleanup

### 10. Future Enhancements

1. **Configuration**:
   - Make time window configurable (currently 60 seconds)
   - Add provider-specific settings

2. **Monitoring Dashboard**:
   - Track duplicate detection rate
   - Alert on high duplicate rates
   - Monitor table growth

3. **Extended Deduplication**:
   - Add request body hashing for deeper duplicate detection
   - Implement retry logic for legitimate retries after failures