# Local Testing Plan: FirstLink Race Condition Verification

## Objective
Add comprehensive logging to track and verify the race condition issue with FirstLink quote creation before implementing the full request tracker solution.

## Implementation Plan

### 1. Add Detailed Logging to FirstLinkService.create_quote()
**File: `app/services/providers/firstlink.py`**

Add unique request ID and timestamp logging:

```python
import uuid
from datetime import datetime

async def create_quote(self, finance_application: FinanceApplicationDTO, endorsement_uid=None) -> FAQuoteDTO:
    # Generate unique request ID for tracking
    request_id = str(uuid.uuid4())[:8]
    request_start = datetime.now()
    
    logger.info(
        f"[FIRSTLINK-TRACE-{request_id}] START create_quote",
        extra={
            "request_id": request_id,
            "application_id": finance_application.application_id,
            "provider": self.provider.short_name,
            "timestamp": request_start.isoformat(),
            "endorsement_uid": endorsement_uid
        }
    )
    
    self.finance_application = finance_application

    if self.endorsement_uid:
        return await self.import_ap_quote()
    
    quote_request_body_data = await self.generate_body_data()

    logger.debug(f"Quote Request Body Data for {self.provider.short_name}: {quote_request_body_data}")
    
    headers = {
        "Content-Type": "text/plain",
    }

    # Log before API call
    logger.info(
        f"[FIRSTLINK-TRACE-{request_id}] PRE-API-CALL",
        extra={
            "request_id": request_id,
            "application_id": finance_application.application_id,
            "url": self.url,
            "timestamp": datetime.now().isoformat()
        }
    )

    async with aiohttp.ClientSession() as session:
        async with session.post(self.url, data=quote_request_body_data, headers=headers) as response:
            # Log after API response
            logger.info(
                f"[FIRSTLINK-TRACE-{request_id}] POST-API-CALL",
                extra={
                    "request_id": request_id,
                    "application_id": finance_application.application_id,
                    "response_status": response.status,
                    "duration_ms": (datetime.now() - request_start).total_seconds() * 1000,
                    "timestamp": datetime.now().isoformat()
                }
            )
            
            if response.status == 200:
                response_text = await response.text()
                logger.info(f"[FIRSTLINK-TRACE-{request_id}] SUCCESS", extra={"response_text": response_text})
                quote_data = await self.process_quote_response(response_text, session)        
                
                if quote_data is None:     
                        return None
                
                return FAQuoteDTO(**quote_data)
            else:
                response_text = await response.text()
                logger.error(f"[FIRSTLINK-TRACE-{request_id}] FAIL", extra={"response_text": response_text})
                
                slack_message = f"Create Quote for provider: {self.provider.short_name} failed with status code {response.status}: {response_text}"
                self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                return None
```

### 2. Add Logging to QuoteService.create_quotes()
**File: `app/services/quote.py`**

Track concurrent quote creation:

```python
import uuid

async def create_quotes(self):
    batch_id = str(uuid.uuid4())[:8]
    
    logger.info(
        f"[QUOTE-BATCH-{batch_id}] START create_quotes",
        extra={
            "batch_id": batch_id,
            "application_id": self.finance_application.application_id if self.finance_application else None,
            "timestamp": datetime.now().isoformat()
        }
    )

    if self.finance_application is None:
        slack_message = f"Create Quotes: No finance application object found"
        self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
        return False
    
    # Retrieve list with all active providers
    providers = self.db.query(Provider).filter(Provider.active == True).all()

    if not providers:
        slack_message = f"Create Quotes: No active providers found for {self.finance_application}"
        self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
        return False
    
    # ... existing blacklist and FIRST insurance logic ...
    
    logger.info(
        f"[QUOTE-BATCH-{batch_id}] Providers after filtering: {len(providers)} active providers",
        extra={
            "batch_id": batch_id,
            "providers": [p.short_name for p in providers],
            "timestamp": datetime.now().isoformat()
        }
    )
    
    quotes = []

    try:
        # ... existing logic ...
        
        # Before asyncio.gather
        logger.info(
            f"[QUOTE-BATCH-{batch_id}] PRE-CONCURRENT - Creating quotes for {len(providers)} providers",
            extra={
                "batch_id": batch_id,
                "providers": [p.short_name for p in providers],
                "timestamp": datetime.now().isoformat()
            }
        )
        
        # Create quotes for each provider still in the list
        tasks = [self.create_quote(provider) for provider in providers]
        new_quotes = await asyncio.gather(*tasks)
        quotes.extend(new_quotes)
        
        # After asyncio.gather
        logger.info(
            f"[QUOTE-BATCH-{batch_id}] POST-CONCURRENT - Quotes created",
            extra={
                "batch_id": batch_id,
                "quotes_created": len([q for q in new_quotes if q]),
                "timestamp": datetime.now().isoformat()
            }
        )
        
        # ... rest of existing logic ...
```

### 3. Add Logging to ApplicationService.create()
**File: `app/services/application.py`**

Track application update triggers:

```python
import uuid

async def create(self):
    update_id = str(uuid.uuid4())[:8]
    
    logger.info(
        f"[APP-UPDATE-{update_id}] START application.create",
        extra={
            "update_id": update_id,
            "application_uid": self.application.uid if hasattr(self.application, 'uid') else None,
            "timestamp": datetime.now().isoformat()
        }
    )
    
    # ... existing logic to create application ...
    
    # Before create_quotes
    logger.info(
        f"[APP-UPDATE-{update_id}] PRE-CREATE-QUOTES",
        extra={
            "update_id": update_id,
            "application_id": application_id,
            "timestamp": datetime.now().isoformat()
        }
    )
    
    # Create Quotes
    quote_service = QuoteService(self.db, finance_application)
    quotes = await quote_service.create_quotes()
    
    logger.info(
        f"[APP-UPDATE-{update_id}] POST-CREATE-QUOTES",
        extra={
            "update_id": update_id,
            "quotes_count": len(quotes) if quotes else 0,
            "timestamp": datetime.now().isoformat()
        }
    )
    
    # ... rest of existing logic ...
```

### 4. Create Test Script
**File: `test_firstlink_race_condition.py`**

```python
import asyncio
import aiohttp
import json
from datetime import datetime
import sys

async def create_application_quotes(session, api_url, auth_token, application_uid, request_num):
    """Simulate quote creation request"""
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json"
    }
    
    # You'll need to get the actual application data structure
    # This is a placeholder - adjust based on your API
    application_data = {
        "uid": application_uid,
        # Add other required fields based on ApplicationDTO
    }
    
    start_time = datetime.now()
    print(f"[Request {request_num}] Starting at {start_time.isoformat()}")
    
    try:
        async with session.put(
            f"{api_url}/api/v1/application",
            headers=headers,
            json=application_data
        ) as response:
            duration = (datetime.now() - start_time).total_seconds()
            result = {
                "request_num": request_num,
                "timestamp": start_time.isoformat(),
                "status": response.status,
                "duration": duration
            }
            
            if response.status != 200:
                text = await response.text()
                result["error"] = text
            
            print(f"[Request {request_num}] Completed in {duration:.3f}s with status {response.status}")
            return result
            
    except Exception as e:
        print(f"[Request {request_num}] Failed with error: {str(e)}")
        return {
            "request_num": request_num,
            "timestamp": start_time.isoformat(),
            "error": str(e),
            "duration": (datetime.now() - start_time).total_seconds()
        }

async def simulate_race_condition(api_url, auth_token, application_uid, concurrent_requests=3):
    """Simulate multiple concurrent requests"""
    print(f"\n=== Testing race condition ===")
    print(f"API URL: {api_url}")
    print(f"Application UID: {application_uid}")
    print(f"Concurrent requests: {concurrent_requests}")
    print(f"Start time: {datetime.now().isoformat()}\n")
    
    async with aiohttp.ClientSession() as session:
        tasks = []
        for i in range(concurrent_requests):
            task = create_application_quotes(session, api_url, auth_token, application_uid, i+1)
            tasks.append(task)
        
        results = await asyncio.gather(*tasks)
        
        print("\n=== Results Summary ===")
        for result in results:
            print(json.dumps(result, indent=2))
        
        # Analysis
        print("\n=== Timing Analysis ===")
        if len(results) > 1:
            timestamps = [datetime.fromisoformat(r['timestamp']) for r in results]
            for i in range(1, len(timestamps)):
                delta = (timestamps[i] - timestamps[0]).total_seconds()
                print(f"Request {i+1} started {delta:.3f}s after Request 1")

def main():
    if len(sys.argv) < 4:
        print("Usage: python test_firstlink_race_condition.py <api_url> <auth_token> <application_uid> [concurrent_requests]")
        print("Example: python test_firstlink_race_condition.py http://localhost:8001 your-token app_123 3")
        sys.exit(1)
    
    api_url = sys.argv[1]
    auth_token = sys.argv[2]
    application_uid = sys.argv[3]
    concurrent_requests = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    
    asyncio.run(simulate_race_condition(api_url, auth_token, application_uid, concurrent_requests))

if __name__ == "__main__":
    main()
```

### 5. Setup Local Development with DEV Database
**File: `.env.dev`**

```bash
# DEV Database Connection
DB_HOST=your-dev-db-host
DB_PORT=3306
DB_USER=your-dev-user
DB_PASSWORD=your-dev-password
DB_NAME=pavo_dev

# FirstLink DEV credentials
PROVIDERS_FIRSTLINK_URL=https://dev-firstlink-url
PROVIDERS_FIRSTLINK_API_BASE_URL=https://dev-firstlink-api-base-url

# AWS credentials for DEV (if needed)
AWS_ACCESS_KEY_ID=your-dev-key
AWS_SECRET_ACCESS_KEY=your-dev-secret
AWS_DEFAULT_REGION=us-east-1

# Other DEV environment variables
FINANCE_AGREEMENTS_BUCKET=dev-finance-agreements
FINANCE_AGREEMENTS_URL=https://dev-finance-agreements-url

# Enable detailed logging
LOG_LEVEL=DEBUG
PYTHONUNBUFFERED=1

# Slack (optional for local testing)
SLACK_ERROR_CHANNEL=dev-errors
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/xxx
```

### 6. Log Analysis Script
**File: `analyze_firstlink_logs.py`**

```python
#!/usr/bin/env python3
import re
import sys
from collections import defaultdict
from datetime import datetime
import json

def parse_timestamp(timestamp_str):
    """Parse ISO format timestamp"""
    try:
        return datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
    except:
        return None

def analyze_logs(log_file):
    """Analyze FirstLink logs for duplicate requests"""
    
    # Pattern to match our custom log format
    patterns = {
        'firstlink_start': r'\[FIRSTLINK-TRACE-(\w+)\] START.*application_id["\s:]+(\d+).*timestamp["\s:]+([^",}]+)',
        'firstlink_api_pre': r'\[FIRSTLINK-TRACE-(\w+)\] PRE-API-CALL.*application_id["\s:]+(\d+).*timestamp["\s:]+([^",}]+)',
        'firstlink_api_post': r'\[FIRSTLINK-TRACE-(\w+)\] POST-API-CALL.*application_id["\s:]+(\d+).*timestamp["\s:]+([^",}]+)',
        'quote_batch': r'\[QUOTE-BATCH-(\w+)\].*application_id["\s:]+(\d+).*timestamp["\s:]+([^",}]+)',
        'app_update': r'\[APP-UPDATE-(\w+)\].*timestamp["\s:]+([^",}]+)'
    }
    
    # Track events
    events = []
    app_requests = defaultdict(list)
    
    with open(log_file, 'r') as f:
        for line_num, line in enumerate(f, 1):
            for pattern_name, pattern in patterns.items():
                match = re.search(pattern, line)
                if match:
                    if pattern_name in ['firstlink_start', 'firstlink_api_pre', 'firstlink_api_post']:
                        request_id, app_id, timestamp = match.groups()
                        event = {
                            'type': pattern_name,
                            'request_id': request_id,
                            'app_id': app_id,
                            'timestamp': timestamp,
                            'line_num': line_num
                        }
                        events.append(event)
                        if pattern_name == 'firstlink_start':
                            app_requests[app_id].append(event)
                    elif pattern_name == 'quote_batch':
                        batch_id, app_id, timestamp = match.groups()
                        events.append({
                            'type': pattern_name,
                            'batch_id': batch_id,
                            'app_id': app_id,
                            'timestamp': timestamp,
                            'line_num': line_num
                        })
                    elif pattern_name == 'app_update':
                        update_id, timestamp = match.groups()
                        events.append({
                            'type': pattern_name,
                            'update_id': update_id,
                            'timestamp': timestamp,
                            'line_num': line_num
                        })
    
    # Analyze for duplicates
    print("=== FirstLink Duplicate Request Analysis ===\n")
    
    duplicate_apps = {app_id: reqs for app_id, reqs in app_requests.items() if len(reqs) > 1}
    
    if not duplicate_apps:
        print("No duplicate FirstLink requests found.")
    else:
        print(f"Found {len(duplicate_apps)} applications with multiple FirstLink requests:\n")
        
        for app_id, requests in duplicate_apps.items():
            print(f"Application ID: {app_id}")
            print(f"Total FirstLink requests: {len(requests)}")
            print("Request details:")
            
            sorted_requests = sorted(requests, key=lambda x: x['timestamp'])
            
            for i, req in enumerate(sorted_requests):
                print(f"  Request {i+1}:")
                print(f"    Request ID: {req['request_id']}")
                print(f"    Timestamp: {req['timestamp']}")
                print(f"    Log line: {req['line_num']}")
                
                if i > 0:
                    # Calculate time difference
                    curr_time = parse_timestamp(req['timestamp'])
                    prev_time = parse_timestamp(sorted_requests[i-1]['timestamp'])
                    if curr_time and prev_time:
                        delta = (curr_time - prev_time).total_seconds()
                        print(f"    Time since previous request: {delta:.3f} seconds")
            
            print()
    
    # Show timeline of events
    print("\n=== Event Timeline ===")
    sorted_events = sorted(events, key=lambda x: x['timestamp'])
    
    if sorted_events:
        start_time = parse_timestamp(sorted_events[0]['timestamp'])
        
        for event in sorted_events[:50]:  # Show first 50 events
            event_time = parse_timestamp(event['timestamp'])
            if start_time and event_time:
                relative_time = (event_time - start_time).total_seconds()
                print(f"{relative_time:7.3f}s - {event['type']:20} - ", end="")
                
                if event['type'].startswith('firstlink'):
                    print(f"App: {event['app_id']}, Req: {event['request_id']}")
                elif event['type'] == 'quote_batch':
                    print(f"App: {event['app_id']}, Batch: {event['batch_id']}")
                elif event['type'] == 'app_update':
                    print(f"Update: {event['update_id']}")

def main():
    if len(sys.argv) < 2:
        print("Usage: python analyze_firstlink_logs.py <log_file>")
        print("Example: python analyze_firstlink_logs.py app.log")
        sys.exit(1)
    
    log_file = sys.argv[1]
    analyze_logs(log_file)

if __name__ == "__main__":
    main()
```

## Testing Steps

### 1. Setup Local Environment

```bash
# Copy DEV environment variables
cp .env.dev .env

# Activate virtual environment
source venv/bin/activate

# Install any missing dependencies
pip install -r requirements.txt

# Start the application with debug logging
LOG_LEVEL=DEBUG uvicorn main:app --reload --port 8001 --log-level debug 2>&1 | tee app.log
```

### 2. Monitor Logs in Real-Time

In a separate terminal:
```bash
# Watch for our custom trace logs
tail -f app.log | grep -E "FIRSTLINK-TRACE|QUOTE-BATCH|APP-UPDATE"
```

### 3. Run Test Script

```bash
# Get auth token (you'll need to obtain this from your auth system)
AUTH_TOKEN="your-dev-auth-token"

# Test with the problematic application
python test_firstlink_race_condition.py http://localhost:8001 $AUTH_TOKEN app_2zbe3vxMkKzFaWRmWyaN4iseMFQ 3

# Test with different concurrency levels
python test_firstlink_race_condition.py http://localhost:8001 $AUTH_TOKEN app_2zbe3vxMkKzFaWRmWyaN4iseMFQ 5
```

### 4. Analyze Collected Logs

```bash
# After running tests, analyze the logs
python analyze_firstlink_logs.py app.log

# Save analysis to file
python analyze_firstlink_logs.py app.log > firstlink_analysis_$(date +%Y%m%d_%H%M%S).txt
```

## Expected Log Patterns

### Normal Behavior (No Race Condition)
```
0.000s - app_update            - Update: abc123
0.010s - quote_batch           - App: 12345, Batch: def456
0.020s - firstlink_start       - App: 12345, Req: ghi789
0.025s - firstlink_api_pre     - App: 12345, Req: ghi789
0.530s - firstlink_api_post    - App: 12345, Req: ghi789
```

### Race Condition Pattern
```
0.000s - app_update            - Update: abc123
0.005s - app_update            - Update: xyz890  # Second update!
0.010s - quote_batch           - App: 12345, Batch: def456
0.015s - quote_batch           - App: 12345, Batch: uvw567  # Second batch!
0.020s - firstlink_start       - App: 12345, Req: ghi789
0.025s - firstlink_start       - App: 12345, Req: rst012  # Duplicate!
0.030s - firstlink_api_pre     - App: 12345, Req: ghi789
0.035s - firstlink_api_pre     - App: 12345, Req: rst012  # Both making API calls!
```

## Success Criteria

1. **Logs clearly show**:
   - Multiple `FIRSTLINK-TRACE` entries for the same application_id
   - Timestamps proving requests are within seconds of each other
   - Multiple `APP-UPDATE` or `QUOTE-BATCH` entries triggering the duplicates

2. **Analysis reveals**:
   - Exact time difference between duplicate requests
   - Pattern of how duplicates are triggered
   - Frequency of the issue

3. **Verification complete when**:
   - Can reliably reproduce the duplicate requests
   - Have clear log evidence of the race condition
   - Understand the exact timing window

## Next Steps After Verification

1. **If race condition confirmed**:
   - Implement the request tracker solution
   - Add the deduplication logic
   - Re-test with the fix in place

2. **Monitor FirstLink Portal**:
   - Check for duplicate Premium Finance Agreements
   - Note the quote numbers from logs
   - Verify they match the duplicates in FIRST's system

3. **Report findings**:
   - Document the exact conditions that trigger duplicates
   - Calculate the time window for race conditions
   - Estimate the frequency of occurrence in production