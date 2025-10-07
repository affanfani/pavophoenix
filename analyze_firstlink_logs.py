#!/usr/bin/env python3
"""
FirstLink Race Condition Log Analysis Script

This script analyzes application logs to identify duplicate FirstLink requests
that indicate a race condition issue.

Usage:
python analyze_firstlink_logs.py <log_file>

Example:
python analyze_firstlink_logs.py app.log
python analyze_firstlink_logs.py app.log > analysis_report.txt
"""

import re
import sys
from collections import defaultdict
from datetime import datetime
import json

def parse_timestamp(timestamp_str):
    """Parse ISO format timestamp"""
    try:
        # Handle different timestamp formats
        timestamp_str = timestamp_str.strip('"\'')
        if 'T' in timestamp_str:
            # ISO format: 2024-01-15T10:00:00.123456
            return datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
        else:
            # Simple format: 2024-01-15 10:00:00
            return datetime.strptime(timestamp_str, "%Y-%m-%d %H:%M:%S")
    except Exception as e:
        print(f"Warning: Could not parse timestamp '{timestamp_str}': {e}")
        return None

def analyze_logs(log_file):
    """Analyze FirstLink logs for duplicate requests"""
    
    print("🔍 Analyzing FirstLink Race Condition Logs")
    print("=" * 50)
    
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
    total_lines = 0
    
    print(f"📖 Reading log file: {log_file}")
    
    try:
        with open(log_file, 'r') as f:
            for line_num, line in enumerate(f, 1):
                total_lines += 1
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
                                'line_num': line_num,
                                'raw_line': line.strip()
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
                                'line_num': line_num,
                                'raw_line': line.strip()
                            })
                        elif pattern_name == 'app_update':
                            update_id, timestamp = match.groups()
                            events.append({
                                'type': pattern_name,
                                'update_id': update_id,
                                'timestamp': timestamp,
                                'line_num': line_num,
                                'raw_line': line.strip()
                            })
    except FileNotFoundError:
        print(f"❌ Error: Log file '{log_file}' not found.")
        return
    except Exception as e:
        print(f"❌ Error reading log file: {e}")
        return
    
    print(f"📊 Processed {total_lines} log lines")
    print(f"🔍 Found {len(events)} relevant events")
    
    # Analyze for duplicates
    print("\n" + "=" * 50)
    print("🚨 FirstLink Duplicate Request Analysis")
    print("=" * 50)
    
    duplicate_apps = {app_id: reqs for app_id, reqs in app_requests.items() if len(reqs) > 1}
    
    if not duplicate_apps:
        print("✅ No duplicate FirstLink requests found.")
        print("\nThis indicates either:")
        print("  - No race condition occurred during the test period")
        print("  - The logging is not capturing the events properly")
        print("  - Need to run more concurrent tests to trigger the race condition")
    else:
        print(f"⚠️  Found {len(duplicate_apps)} applications with multiple FirstLink requests!")
        print(f"🎯 This confirms the race condition exists.\n")
        
        for app_id, requests in duplicate_apps.items():
            print(f"📋 Application ID: {app_id}")
            print(f"   Total FirstLink requests: {len(requests)}")
            print("   Request details:")
            
            sorted_requests = sorted(requests, key=lambda x: x['timestamp'])
            
            for i, req in enumerate(sorted_requests):
                print(f"     Request {i+1}:")
                print(f"       🆔 Request ID: {req['request_id']}")
                print(f"       ⏰ Timestamp: {req['timestamp']}")
                print(f"       📍 Log line: {req['line_num']}")
                
                if i > 0:
                    # Calculate time difference
                    curr_time = parse_timestamp(req['timestamp'])
                    prev_time = parse_timestamp(sorted_requests[i-1]['timestamp'])
                    if curr_time and prev_time:
                        delta = (curr_time - prev_time).total_seconds()
                        print(f"       ⏳ Time since previous: {delta:.3f} seconds")
                        
                        if delta < 1.0:
                            print("       🔥 CRITICAL: Less than 1 second apart!")
                        elif delta < 5.0:
                            print("       ⚠️  WARNING: Less than 5 seconds apart")
            
            print()
    
    # Show timeline of events
    print("\n" + "=" * 50)
    print("📅 Event Timeline (First 50 events)")
    print("=" * 50)
    
    if not events:
        print("No events found to display timeline.")
        return
        
    sorted_events = sorted(events, key=lambda x: x['timestamp'])
    
    if sorted_events:
        start_time = parse_timestamp(sorted_events[0]['timestamp'])
        
        for i, event in enumerate(sorted_events[:50]):  # Show first 50 events
            event_time = parse_timestamp(event['timestamp'])
            if start_time and event_time:
                relative_time = (event_time - start_time).total_seconds()
                
                # Format the event display
                if event['type'].startswith('firstlink'):
                    event_desc = f"App: {event['app_id']}, Req: {event['request_id']}"
                    if event['type'] == 'firstlink_start':
                        emoji = "🚀"
                    elif event['type'] == 'firstlink_api_pre':
                        emoji = "📤"
                    else:  # firstlink_api_post
                        emoji = "📥"
                elif event['type'] == 'quote_batch':
                    event_desc = f"App: {event['app_id']}, Batch: {event['batch_id']}"
                    emoji = "📦"
                elif event['type'] == 'app_update':
                    event_desc = f"Update: {event['update_id']}"
                    emoji = "🔄"
                else:
                    event_desc = "Unknown"
                    emoji = "❓"
                
                print(f"{relative_time:7.3f}s - {emoji} {event['type']:20} - {event_desc}")
        
        if len(sorted_events) > 50:
            print(f"\n... and {len(sorted_events) - 50} more events")
    
    # Summary and recommendations
    print("\n" + "=" * 50)
    print("📊 Analysis Summary")
    print("=" * 50)
    
    total_apps = len(app_requests)
    duplicate_count = len(duplicate_apps)
    
    print(f"Applications with FirstLink requests: {total_apps}")
    print(f"Applications with duplicate requests: {duplicate_count}")
    
    if duplicate_count > 0:
        percentage = (duplicate_count / total_apps) * 100
        print(f"Race condition occurrence rate: {percentage:.1f}%")
        
        print("\n🎯 Recommendations:")
        print("1. ✅ Race condition confirmed - implement request deduplication")
        print("2. 📋 Use the firstlink_request_tracking.md implementation plan")
        print("3. 🔄 Add request tracking table to prevent duplicates")
        print("4. 🧪 Re-test after implementing the fix")
        print("5. 📈 Monitor FIRST portal for reduced duplicate agreements")
    else:
        print("\n📝 Next Steps:")
        print("1. 🔄 Run more concurrent tests with higher load")
        print("2. 🔍 Check if FirstLink provider is actually being triggered")
        print("3. ⚙️  Verify DEV environment configuration")
        print("4. 📊 Test with different application data")

def main():
    if len(sys.argv) < 2:
        print("Usage: python analyze_firstlink_logs.py <log_file>")
        print("Example: python analyze_firstlink_logs.py app.log")
        print("\nThis script analyzes logs for FirstLink race condition patterns.")
        print("Look for log entries with [FIRSTLINK-TRACE-*], [QUOTE-BATCH-*], and [APP-UPDATE-*] tags.")
        sys.exit(1)
    
    log_file = sys.argv[1]
    analyze_logs(log_file)
    
    print(f"\n💡 Tip: To save this analysis to a file, run:")
    print(f"python analyze_firstlink_logs.py {log_file} > analysis_$(date +%Y%m%d_%H%M%S).txt")

if __name__ == "__main__":
    main()