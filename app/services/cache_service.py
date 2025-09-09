"""
Caching service for API responses and database operations
"""

import sqlite3
from datetime import datetime, timedelta
from typing import Optional
from ..config.settings import DATABASE_PATH, CACHE_DURATIONS
from ..utils.helpers import is_cache_valid, calculate_cache_expiry

async def get_cached_data(address: str) -> Optional[tuple]:
    """Get cached data if valid, otherwise return None"""
    try:
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT last_active_time, current_money, last_transaction, 
                   last_api_fetch, cache_expires, activity_level, api_fetch_status
            FROM transaction_log 
            WHERE address = ? AND status = 1
        ''', (address,))
        
        result = cursor.fetchone()
        conn.close()
        
        if result:
            last_active_time, current_money, last_transaction, last_api_fetch, cache_expires, activity_level, api_fetch_status = result
            
            # Check if cache is still valid
            if is_cache_valid(last_api_fetch, cache_expires):
                print(f"   💾 Using cached data for {address[:20]}... (expires: {cache_expires})")
                return current_money, last_active_time, last_transaction
        
        return None
        
    except Exception as e:
        print(f"   ❌ Cache check error: {e}")
        return None

async def save_to_cache(address: str, balance: float, last_active_time: str, 
                       last_transaction: str, activity_level: str, credits_used: int):
    """Save fetched data to cache with expiration"""
    try:
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        now = datetime.now().isoformat()
        cache_expires = calculate_cache_expiry(activity_level, "balance")
        
        # Update existing record with cache info
        cursor.execute('''
            UPDATE transaction_log 
            SET current_money = ?, last_active_time = ?, last_transaction = ?,
                last_api_fetch = ?, cache_expires = ?, activity_level = ?,
                api_fetch_status = 'success', api_credits_used = api_credits_used + ?,
                updated_at = ?
            WHERE address = ?
        ''', (balance, last_active_time, last_transaction, now, cache_expires, 
              activity_level, credits_used, now, address))
        
        conn.commit()
        conn.close()
        
        print(f"   💾 Cached data for {address[:20]}... (expires: {cache_expires})")
        
    except Exception as e:
        print(f"   ❌ Cache save error: {e}")

async def save_error_to_cache(address: str, balance: float, last_active_time: str, 
                             last_transaction: str, error_type: str, credits_used: int):
    """Save error state to cache with short expiry for retry"""
    try:
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        now = datetime.now()
        # Short cache expiry for errors (30 seconds)
        cache_expires = (now + timedelta(seconds=CACHE_DURATIONS["error_retry"])).isoformat()
        
        cursor.execute('''
            UPDATE transaction_log 
            SET last_api_fetch = ?, cache_expires = ?, api_fetch_status = ?,
                api_credits_used = api_credits_used + ?, updated_at = ?
            WHERE address = ?
        ''', (now.isoformat(), cache_expires, error_type, credits_used, now.isoformat(), address))
        
        conn.commit()
        conn.close()
        
    except Exception as e:
        print(f"   ❌ Error cache save failed: {e}")
