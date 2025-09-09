"""
Common helper functions
"""

import uuid
from datetime import datetime, timedelta
from ..config.settings import CACHE_DURATIONS

def generate_batch_id() -> str:
    """Generate unique batch ID"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = str(uuid.uuid4())[:8]
    return f"batch_{timestamp}_{unique_id}"

def is_cache_valid(last_fetch: str, cache_expires: str) -> bool:
    """Check if cached data is still valid"""
    if not last_fetch or not cache_expires:
        return False
    
    try:
        expires_dt = datetime.fromisoformat(cache_expires)
        return datetime.now() < expires_dt
    except:
        return False

def calculate_cache_expiry(activity_level: str, data_type: str) -> str:
    """Calculate when cache should expire based on activity level"""
    now = datetime.now()
    
    if data_type == "balance":
        if activity_level == "active":
            expires = now + timedelta(seconds=CACHE_DURATIONS["balance_active"])
        else:
            expires = now + timedelta(seconds=CACHE_DURATIONS["balance_inactive"])
    else:  # transaction
        if activity_level == "active":
            expires = now + timedelta(seconds=CACHE_DURATIONS["transaction_active"])
        else:
            expires = now + timedelta(seconds=CACHE_DURATIONS["transaction_inactive"])
    
    return expires.isoformat()

def determine_activity_level(last_active_time: str) -> str:
    """Determine address activity level based on last transaction"""
    if not last_active_time or last_active_time in ["Never", "No recent activity", "API Error", "No meaningful activity"]:
        return "dead"
    
    try:
        # Parse the time format "09/08 23:37:01"
        current_year = datetime.now().year
        last_tx_str = f"{current_year}/{last_active_time}"
        last_tx_dt = datetime.strptime(last_tx_str, "%Y/%m/%d %H:%M:%S")
        days_ago = (datetime.now() - last_tx_dt).days
        
        if days_ago <= 7:
            return "active"
        elif days_ago <= 30:
            return "moderate"
        elif days_ago <= 90:
            return "inactive"
        else:
            return "dead"
    except:
        return "unknown"
