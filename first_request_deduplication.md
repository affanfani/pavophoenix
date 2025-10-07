# PAPI-714: Multiple FIRST Insurance Quote Requests - Investigation & Fix Plan

## Issue Description
When a new quote for FIRST Insurance is generated, the system sends multiple requests to FIRST's system, causing the creation of multiple copies of the same request. This results in duplicate Premium Finance Agreements in FIRST's portal.

**Example Case:**
- PAVO Application: `app_2zbe3vxMkKzFaWRmWyaN4iseMFQ`
- PAVO Quote: `qt_2zbe4DtkLk6E1WcUqtZkJOgWPqi`
- Result: 9 duplicate Premium Finance Agreements created in FIRST portal

## Root Cause Analysis

### Key Findings

1. **No Explicit Retry Mechanism**
   - The FIRST Insurance integration (`app/services/providers/firstlink.py`) does not contain retry logic
   - No webhook or callback mechanism found that could trigger duplicate requests

2. **Concurrent Request Processing**
   - In `app/services/quote.py:212-213`:
   ```python
   tasks = [self.create_quote(provider) for provider in providers]
   new_quotes = await asyncio.gather(*tasks)
   ```
   - Quotes for all providers are created concurrently using `asyncio.gather()`

3. **FIRST Insurance Special Handling**
   - FIRST has unique business logic (lines 149-171 in `quote.py`)
   - Should either be the only provider or excluded entirely
   - This logic executes BEFORE concurrent requests are made

4. **Potential Race Conditions**
   - If application update is triggered multiple times (user double-clicks, API timeouts, frontend retries)
   - Multiple concurrent quote creation processes could be initiated
   - No deduplication mechanism exists to prevent duplicate requests

### Request Flow
1. Application update triggers `ApplicationService.create()` 
2. This calls `QuoteService.create_quotes()`
3. FIRST Insurance is identified as a valid provider
4. `FirstLinkService.create_quote()` is called
5. HTTP POST request sent to FIRST's API
6. If triggered multiple times → multiple requests sent

## Fix Plan

### Solution Overview
Implement request deduplication and idempotency controls to ensure only one quote request is sent to FIRST Insurance per application.

### Implementation Steps

#### 1. Add Request Tracking (Priority: High)
- **Location**: `app/services/providers/firstlink.py`
- **Implementation**:
  ```python
  # Add request tracking using application_id + timestamp window
  # Check if a request was made in the last 60 seconds
  # Store in cache/database: request_tracker table
  ```
- **Benefits**: Prevents duplicate requests within time window

#### 2. Implement Idempotency Key (Priority: High)
- **Location**: `app/services/quote.py` and `firstlink.py`
- **Implementation**:
  ```python
  # Generate idempotency key: hash(application_id + provider_uid + timestamp_window)
  # Check existing quotes before creating new ones
  # Add to create_quote method signature
  ```
- **Benefits**: Ensures exactly-once semantics for quote creation

#### 3. Enhanced Logging (Priority: Medium)
- **Location**: `app/services/providers/firstlink.py`
- **Add logging for**:
  - Request start time with application_id
  - Request completion status
  - Duplicate request detection
  - Request correlation ID
- **Benefits**: Better debugging and monitoring

#### 4. Frontend Protection (Priority: Medium)
- **Implementation**:
  - Disable submit button after click
  - Add loading state
  - Implement request debouncing (300ms)
  - Add timeout handling with user feedback
- **Benefits**: Prevents user-initiated duplicates

#### 5. API Rate Limiting (Priority: Low)
- **Location**: `app/api/v1/routes/application.py`
- **Implementation**:
  - Add rate limiting middleware
  - Limit: 1 request per application per 30 seconds
  - Return 429 (Too Many Requests) for violations
- **Benefits**: API-level protection against rapid requests

### Database Schema Changes

```sql
-- Option 1: Add request tracking table
CREATE TABLE quote_request_tracker (
    id INT PRIMARY KEY AUTO_INCREMENT,
    application_id INT NOT NULL,
    provider_uid VARCHAR(255) NOT NULL,
    request_hash VARCHAR(64) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY idx_request_hash (request_hash),
    INDEX idx_app_provider_created (application_id, provider_uid, created_at)
);

-- Option 2: Add unique constraint to quotes table
ALTER TABLE quotes 
ADD UNIQUE KEY idx_app_provider_endorsement 
(application_id, provider_uid, endorsement_uid);
```

### Code Changes Required

1. **`app/services/providers/firstlink.py`**
   - Add duplicate request checking in `create_quote()`
   - Implement request tracking
   - Enhanced logging

2. **`app/services/quote.py`**
   - Add existence check before creating quotes
   - Pass idempotency key to provider services

3. **`app/models/application/quote.py`**
   - Add unique constraint on (application_id, provider_uid, endorsement_uid)

4. **`app/api/v1/routes/application.py`**
   - Add rate limiting decorator to quote-related endpoints

### Testing Plan

1. **Unit Tests**
   - Test duplicate request detection
   - Test idempotency key generation
   - Test rate limiting

2. **Integration Tests**
   - Simulate rapid successive API calls
   - Verify only one request sent to FIRST's API
   - Test with multiple concurrent users

3. **Manual Testing**
   - Create FIRST Insurance quotes
   - Attempt double-clicks on submit
   - Monitor FIRST portal for duplicates
   - Check application logs for duplicate detection

### Monitoring & Alerts

1. **Metrics to Track**
   - Duplicate request detection rate
   - FIRST API response times
   - Quote creation success/failure rates

2. **Alerts**
   - High duplicate request rate (>5%)
   - FIRST API errors
   - Quote creation failures

### Rollout Plan

1. **Phase 1**: Implement logging and monitoring (1 day)
2. **Phase 2**: Add request tracking and deduplication (2 days)
3. **Phase 3**: Frontend protection (1 day)
4. **Phase 4**: Rate limiting and final testing (1 day)

### Success Criteria

- Zero duplicate Premium Finance Agreements in FIRST portal
- < 100ms overhead for deduplication checks
- No impact on legitimate quote creation
- Clear logging for debugging issues

## Alternative Solutions Considered

1. **Sequential Processing**: Process FIRST quotes separately from other providers
   - Pros: Simple implementation
   - Cons: Slower quote generation

2. **Database Locks**: Use pessimistic locking on application records
   - Pros: Guaranteed consistency
   - Cons: Performance impact, deadlock risks

3. **Message Queue**: Implement queue-based processing
   - Pros: Better scalability, retry handling
   - Cons: Infrastructure complexity

## Recommendation

Implement the request tracking and idempotency solution as it provides the best balance of:
- Reliability (prevents duplicates)
- Performance (minimal overhead)
- Simplicity (no infrastructure changes)
- Debuggability (enhanced logging)