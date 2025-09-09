"""
Rate limiting utilities for API calls
"""

import asyncio
import time
from collections import deque
from ..config.settings import QUICKNODE_CONFIG

# Global rate limiting state
api_call_timestamps = deque()

async def rate_limited_api_call():
    """Ensure we don't exceed rate limits"""
    global api_call_timestamps
    
    current_time = time.time()
    
    # Remove timestamps older than 1 second
    while api_call_timestamps and current_time - api_call_timestamps[0] > 1.0:
        api_call_timestamps.popleft()
    
    # If we have reached rate limit, wait
    if len(api_call_timestamps) >= QUICKNODE_CONFIG["rate_limit"]:
        wait_time = 1.0 - (current_time - api_call_timestamps[0])
        if wait_time > 0:
            print(f"   ⏳ Rate limit: waiting {wait_time:.2f}s")
            await asyncio.sleep(wait_time)
    
    # Record this API call
    api_call_timestamps.append(current_time)
