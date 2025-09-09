"""
Background worker service for automatic data updates
"""

import asyncio
import sqlite3
from datetime import datetime
from ..config.settings import DATABASE_PATH, REFRESH_INTERVALS
from .solana_service import fetch_solana_data

async def background_worker():
    """Background worker to process addresses and refresh data"""
    print("🔄 Background worker started")
    
    while True:
        try:
            # Get addresses that need updating
            conn = sqlite3.connect(DATABASE_PATH)
            cursor = conn.cursor()
            
            # Find addresses with expired cache or never fetched
            now = datetime.now().isoformat()
            cursor.execute('''
                SELECT address, activity_level, last_api_fetch, cache_expires
                FROM transaction_log 
                WHERE status = 1 AND (
                    cache_expires IS NULL OR 
                    cache_expires < ? OR
                    last_api_fetch IS NULL
                )
                ORDER BY 
                    CASE activity_level 
                        WHEN 'active' THEN 1
                        WHEN 'moderate' THEN 2  
                        WHEN 'inactive' THEN 3
                        ELSE 4
                    END,
                    last_api_fetch ASC
                LIMIT 5
            ''', (now,))
            
            addresses_to_update = cursor.fetchall()
            conn.close()
            
            if addresses_to_update:
                print(f"🔄 Background updating {len(addresses_to_update)} addresses...")
                
                for address, activity_level, last_fetch, cache_expires in addresses_to_update:
                    try:
                        # Force refresh for background updates
                        await fetch_solana_data(address, force_refresh=True)
                        
                        # Rate limiting between addresses
                        await asyncio.sleep(0.1)  # 100ms delay = max 10 req/sec
                        
                    except Exception as e:
                        print(f"   ❌ Background update failed for {address[:20]}...: {e}")
                        continue
            
            # Sleep before next cycle
            await asyncio.sleep(REFRESH_INTERVALS["background_cycle"])
            
        except Exception as e:
            print(f"❌ Background worker error: {e}")
            await asyncio.sleep(60)  # Wait 1 minute before retrying
