"""
Database service for all database operations
"""

import sqlite3
import json
from datetime import datetime
from typing import List, Optional, Tuple
from ..config.settings import DATABASE_PATH
from ..models.database import DatabaseConnection
from ..utils.validators import validate_solana_address
from .solana_service import fetch_solana_data_immediate

class DatabaseService:
    """Service for database operations"""
    
    @staticmethod
    async def insert_address_instant(address: str, indicator: str, mother_address: str) -> str:
        """Insert address instantly with placeholder data for immediate UI response"""
        try:
            with DatabaseConnection() as cursor:
                # Check if record exists
                cursor.execute("SELECT id FROM transaction_log WHERE address = ?", (address,))
                existing_record = cursor.fetchone()
                
                now = datetime.now().isoformat()
                
                if existing_record:
                    # Update existing record with new indicator
                    cursor.execute('''
                        UPDATE transaction_log 
                        SET indicator = ?, mother_address = ?, updated_at = ?,
                            api_fetch_status = 'fetching'
                        WHERE address = ?
                    ''', (indicator.title(), mother_address, now, address))
                    
                    print(f"⚡ INSTANT updated: {address[:20]}...")
                    return "updated"
                else:
                    # Insert new record with placeholder data
                    cursor.execute('''
                        INSERT INTO transaction_log 
                        (address, last_active_time, indicator, current_money, status, mother_address, 
                         last_transaction, updated_at, api_fetch_status)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (address, "Fetching...", indicator.title(), 0.0, True, mother_address, 
                          '{"is_sent": false, "amount": 0.0, "counterpart_address": "Fetching..."}', 
                          now, 'fetching'))
                    
                    print(f"⚡ INSTANT inserted: {address[:20]}...")
                    return "inserted"
                    
        except Exception as e:
            print(f"❌ Instant insert error: {e}")
            raise
    
    @staticmethod
    async def update_address_with_real_data(address: str, balance: float, 
                                          last_active_time: str, last_transaction: str) -> bool:
        """Update address with real Solana data (called from background)"""
        try:
            from ..utils.helpers import determine_activity_level, calculate_cache_expiry
            
            with DatabaseConnection() as cursor:
                now = datetime.now().isoformat()
                activity_level = determine_activity_level(last_active_time)
                cache_expires = calculate_cache_expiry(activity_level, "balance")
                
                cursor.execute('''
                    UPDATE transaction_log 
                    SET current_money = ?, last_active_time = ?, last_transaction = ?,
                        last_api_fetch = ?, cache_expires = ?, activity_level = ?,
                        api_fetch_status = 'success', updated_at = ?
                    WHERE address = ?
                ''', (balance, last_active_time, last_transaction, now, cache_expires, 
                      activity_level, now, address))
                
                success = cursor.rowcount > 0
                if success:
                    print(f"🔄 Background updated: {address[:20]}... (Balance: {balance:.6f} SOL)")
                
                return success
                
        except Exception as e:
            print(f"❌ Background update error: {e}")
            # Mark as error in database
            try:
                with DatabaseConnection() as cursor:
                    cursor.execute('''
                        UPDATE transaction_log 
                        SET api_fetch_status = 'error', updated_at = ?
                        WHERE address = ?
                    ''', (datetime.now().isoformat(), address))
            except:
                pass
            raise
    
    @staticmethod
    async def insert_or_update_address(address: str, indicator: str, mother_address: str,
                                     balance: float, last_active_time: str, last_transaction: str) -> str:
        """Insert new address or update existing one"""
        try:
            with DatabaseConnection() as cursor:
                # Check if record exists
                cursor.execute("SELECT id FROM transaction_log WHERE address = ?", (address,))
                existing_record = cursor.fetchone()
                
                now = datetime.now().isoformat()
                
                if existing_record:
                    # Update existing record
                    cursor.execute('''
                        UPDATE transaction_log 
                        SET last_active_time = ?, indicator = ?, current_money = ?, 
                            mother_address = ?, last_transaction = ?, updated_at = ?,
                            last_api_fetch = ?, api_fetch_status = 'success', status = ?
                        WHERE address = ?
                    ''', (last_active_time, indicator.title(), balance, mother_address, last_transaction, 
                          now, now, True, address))
                    
                    print(f"✅ Updated existing record: {address[:20]}...")
                    return "updated"
                else:
                    # Insert new record
                    cursor.execute('''
                        INSERT INTO transaction_log 
                        (address, last_active_time, indicator, current_money, status, mother_address, 
                         last_transaction, updated_at, last_api_fetch, api_fetch_status)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (address, last_active_time, indicator.title(), balance, True, mother_address, 
                          last_transaction, now, now, 'success'))
                    
                    print(f"✅ Inserted new record: {address[:20]}...")
                    return "inserted"
                    
        except Exception as e:
            print(f"❌ Database operation error: {e}")
            raise

    @staticmethod
    def get_paginated_addresses(page: int, page_size: int, search: Optional[str] = None,
                              indicator: Optional[str] = None, balance_min: Optional[float] = None,
                              balance_max: Optional[float] = None, transaction_type: Optional[str] = None,
                              date_from: Optional[str] = None, date_to: Optional[str] = None) -> dict:
        """Get paginated addresses with filters"""
        try:
            with DatabaseConnection() as cursor:
                # Build query with filters (always include status = true)
                where_conditions = ["(status = TRUE OR status = 1)"]
                params = []
                
                if search:
                    where_conditions.append("address LIKE ?")
                    params.append(f"%{search}%")
                
                if indicator:
                    where_conditions.append("indicator = ?")
                    params.append(indicator)
                    
                if balance_min is not None:
                    where_conditions.append("current_money >= ?")
                    params.append(balance_min)
                    
                if balance_max is not None:
                    where_conditions.append("current_money <= ?")
                    params.append(balance_max)
                    
                if transaction_type:
                    if transaction_type == "sent":
                        where_conditions.append("last_transaction LIKE ?")
                        params.append('%"is_sent": true%')
                    elif transaction_type == "received":
                        where_conditions.append("last_transaction LIKE ?")
                        params.append('%"is_sent": false%')
                
                if date_from:
                    where_conditions.append('''
                        CASE 
                            WHEN last_active_time LIKE '__/__ __:__:__' THEN 
                                DATE(datetime('2025-' || substr(last_active_time, 1, 2) || '-' || substr(last_active_time, 4, 2) || ' ' || substr(last_active_time, 7))) >= ?
                            ELSE DATE(last_active_time) >= ?
                        END
                    ''')
                    params.extend([date_from, date_from])
                    
                if date_to:
                    where_conditions.append('''
                        CASE 
                            WHEN last_active_time LIKE '__/__ __:__:__' THEN 
                                DATE(datetime('2025-' || substr(last_active_time, 1, 2) || '-' || substr(last_active_time, 4, 2) || ' ' || substr(last_active_time, 7))) <= ?
                            ELSE DATE(last_active_time) <= ?
                        END
                    ''')
                    params.extend([date_to, date_to])
                
                where_clause = " WHERE " + " AND ".join(where_conditions)
                
                # Get total count
                count_query = f"SELECT COUNT(*) FROM transaction_log{where_clause}"
                cursor.execute(count_query, params)
                total = cursor.fetchone()[0]
                
                # Get paginated data
                offset = (page - 1) * page_size
                data_query = f'''
                    SELECT id, address, last_active_time, indicator, current_money, status, 
                           mother_address, last_transaction, created_at, updated_at
                    FROM transaction_log{where_clause}
                    ORDER BY 
                        CASE indicator 
                            WHEN 'Good' THEN 1 
                            WHEN 'Unsure' THEN 2 
                            WHEN 'Bad' THEN 3 
                        END,
                        CASE 
                            WHEN last_active_time LIKE '__/__ __:__:__' THEN 
                                datetime('2025-' || substr(last_active_time, 1, 2) || '-' || substr(last_active_time, 4, 2) || ' ' || substr(last_active_time, 7))
                            ELSE datetime(last_active_time)
                        END DESC
                    LIMIT ? OFFSET ?
                '''
                cursor.execute(data_query, params + [page_size, offset])
                
                rows = cursor.fetchall()
                
                # Convert to records
                records = []
                for row in rows:
                    records.append({
                        "id": row[0],
                        "address": row[1],
                        "last_active_time": row[2],
                        "indicator": row[3],
                        "current_money": row[4],
                        "status": row[5],
                        "mother_address": row[6],
                        "last_transaction": row[7],
                        "created_at": row[8],
                        "updated_at": row[9]
                    })
                
                total_pages = (total + page_size - 1) // page_size
                
                # Get count statistics for all active addresses (ignoring current filters)
                stats_query = '''
                    SELECT indicator, COUNT(*) 
                    FROM transaction_log 
                    WHERE (status = TRUE OR status = 1)
                    GROUP BY indicator
                '''
                cursor.execute(stats_query)
                stats_rows = cursor.fetchall()
                
                # Build statistics
                stats = {"good": 0, "bad": 0, "unsure": 0, "total": 0}
                for stat_row in stats_rows:
                    indicator = stat_row[0]  # Keep original case from database
                    count = stat_row[1]
                    
                    # Map database values (title case) to stats keys (lowercase)
                    if indicator == "Good":
                        stats["good"] = count
                    elif indicator == "Bad":
                        stats["bad"] = count  
                    elif indicator == "Unsure":
                        stats["unsure"] = count
                    
                    stats["total"] += count
                
                return {
                    "data": records,
                    "total": total,
                    "page": page,
                    "page_size": page_size,
                    "total_pages": total_pages,
                    "stats": stats
                }
                
        except Exception as e:
            print(f"❌ Database query error: {e}")
            raise

    @staticmethod
    def update_address_status(address_id: int, status: bool) -> bool:
        """Update address status"""
        try:
            with DatabaseConnection() as cursor:
                cursor.execute(
                    "UPDATE transaction_log SET status = ?, updated_at = ? WHERE id = ?",
                    (status, datetime.now().isoformat(), address_id)
                )
                
                return cursor.rowcount > 0
                
        except Exception as e:
            print(f"❌ Status update error: {e}")
            raise

    @staticmethod
    async def lookup_address_indicators(addresses: List[str]) -> dict:
        """Look up address indicators and categorize them"""
        try:
            good_addresses = []
            bad_addresses = []
            unsure_addresses = []
            found_count = 0
            not_found_count = 0
            
            with DatabaseConnection() as cursor:
                for address in addresses:
                    # Validate address format
                    is_valid, validation_msg = validate_solana_address(address)
                    if not is_valid:
                        print(f"   ❌ Invalid address format: {address[:20]}... - ignoring (invalid format)")
                        not_found_count += 1
                        continue
                    
                    # Search in database
                    cursor.execute('''
                        SELECT indicator, last_active_time, current_money 
                        FROM transaction_log 
                        WHERE address = ? AND (status = TRUE OR status = 1)
                    ''', (address,))
                    
                    result = cursor.fetchone()
                    
                    if result:
                        indicator, last_active_time, balance = result
                        found_count += 1
                        
                        # Categorize by indicator
                        if indicator.lower() == 'good':
                            good_addresses.append(address)
                            print(f"   ✅ Found GOOD: {address[:20]}... (Balance: {balance:.6f} SOL)")
                        elif indicator.lower() == 'bad':
                            bad_addresses.append(address)
                            print(f"   ❌ Found BAD: {address[:20]}... (Balance: {balance:.6f} SOL)")
                        else:  # unsure or other
                            unsure_addresses.append(address)
                            print(f"   ❓ Found UNSURE: {address[:20]}... (Balance: {balance:.6f} SOL)")
                    else:
                        # Address not found in database - ignore it (don't add to response or database)
                        not_found_count += 1
                        print(f"   ❓ Not found: {address[:20]}... - ignoring (not in database)")
            
            return {
                "good": good_addresses,
                "bad": bad_addresses,
                "unsure": unsure_addresses,
                "summary": {
                    "total_addresses_requested": len(addresses),
                    "found_in_database": found_count,
                    "not_found_ignored": not_found_count,
                    "total_addresses_returned": len(good_addresses) + len(bad_addresses) + len(unsure_addresses),
                    "good_count": len(good_addresses),
                    "bad_count": len(bad_addresses),
                    "unsure_count": len(unsure_addresses)
                }
            }
            
        except Exception as e:
            print(f"❌ Lookup error: {e}")
            raise

    @staticmethod
    def get_api_usage_stats() -> dict:
        """Get API usage statistics"""
        try:
            with DatabaseConnection() as cursor:
                # Get total credits used
                cursor.execute("SELECT SUM(api_credits_used) FROM transaction_log WHERE (status = TRUE OR status = 1)")
                total_credits = cursor.fetchone()[0] or 0
                
                # Get usage by activity level
                cursor.execute('''
                    SELECT activity_level, COUNT(*), SUM(api_credits_used), AVG(api_credits_used)
                    FROM transaction_log 
                    WHERE (status = TRUE OR status = 1)
                    GROUP BY activity_level
                ''')
                usage_by_activity = cursor.fetchall()
                
                # Get cache hit rate
                cursor.execute("SELECT api_fetch_status, COUNT(*) FROM transaction_log WHERE (status = TRUE OR status = 1) GROUP BY api_fetch_status")
                cache_stats = cursor.fetchall()
                
                return {
                    "total_credits_used": total_credits,
                    "usage_by_activity": [
                        {
                            "activity_level": row[0],
                            "address_count": row[1],
                            "credits_used": row[2],
                            "avg_credits_per_address": row[3]
                        } for row in usage_by_activity
                    ],
                    "cache_statistics": [
                        {"status": row[0], "count": row[1]} for row in cache_stats
                    ]
                }
                
        except Exception as e:
            print(f"❌ Usage stats error: {e}")
            raise
