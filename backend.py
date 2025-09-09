from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional, List, Set
from contextlib import asynccontextmanager
import sqlite3
import asyncio
import aiohttp
import json
from datetime import datetime, timedelta
import uvicorn
import os
import ipaddress
import uuid

# Database setup
DATABASE_PATH = "transaction_log.db"
CONFIG_FILE = ".config"

# QuickNode Configuration
QUICKNODE_CONFIG = {
    "endpoint": "https://lingering-boldest-theorem.solana-mainnet.quiknode.pro/682ea80525f984f6d587fdd9dd4f0ced8a75ae95/",
    "rate_limit": 10,          # requests per second (safe buffer)
    "timeout": 5,              # seconds
    "retry_attempts": 3,
    "retry_delay": 1           # seconds between retries
}

REFRESH_INTERVALS = {
    "new_address": 0,          # Immediate
    "active_address": 900,     # 15 minutes
    "inactive_address": 14400, # 4 hours  
    "ui_cache": 30,           # 30 seconds for UI
    "background_cycle": 60     # Check queue every minute
}

CACHE_DURATIONS = {
    "balance_active": 120,     # 2 minutes for active addresses
    "balance_inactive": 14400, # 4 hours for inactive addresses
    "transaction_active": 600, # 10 minutes for active addresses
    "transaction_inactive": 86400, # 24 hours for inactive addresses
    "error_retry": 30          # 30 seconds for error responses
}

# Global whitelist set
ALLOWED_IPS: Set[str] = set()

# Global rate limiting and queue
import asyncio
from collections import deque
import time

# Rate limiter and queue system
last_api_call = 0
api_call_count = 0
api_call_timestamps = deque()
processing_queue = asyncio.Queue()

async def rate_limited_api_call():
    """Ensure we don't exceed 10 requests per second"""
    global last_api_call, api_call_count, api_call_timestamps
    
    current_time = time.time()
    
    # Remove timestamps older than 1 second
    while api_call_timestamps and current_time - api_call_timestamps[0] > 1.0:
        api_call_timestamps.popleft()
    
    # If we have 10 calls in the last second, wait
    if len(api_call_timestamps) >= QUICKNODE_CONFIG["rate_limit"]:
        wait_time = 1.0 - (current_time - api_call_timestamps[0])
        if wait_time > 0:
            print(f"   ⏳ Rate limit: waiting {wait_time:.2f}s")
            await asyncio.sleep(wait_time)
    
    # Record this API call
    api_call_timestamps.append(current_time)
    last_api_call = current_time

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
    if not last_active_time or last_active_time in ["Never", "No recent activity", "API Error"]:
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

def load_ip_whitelist():
    """Load IP whitelist from .config file"""
    global ALLOWED_IPS
    ALLOWED_IPS.clear()
    
    if not os.path.exists(CONFIG_FILE):
        print("⚠️  No .config file found. Creating default config...")
        with open(CONFIG_FILE, 'w') as f:
            f.write("# IP Whitelist Configuration\n")
            f.write("# Add one IP address per line\n")
            f.write("127.0.0.1\n")
            f.write("localhost\n")
            f.write("::1\n")
    
    try:
        with open(CONFIG_FILE, 'r') as f:
            for line in f:
                line = line.strip()
                # Skip empty lines and comments
                if not line or line.startswith('#'):
                    continue
                
                # Handle localhost
                if line.lower() == 'localhost':
                    ALLOWED_IPS.add('127.0.0.1')
                    ALLOWED_IPS.add('::1')
                    continue
                
                # Handle CIDR notation
                if '/' in line:
                    try:
                        network = ipaddress.ip_network(line, strict=False)
                        # For CIDR, we'll store the network string
                        ALLOWED_IPS.add(line)
                    except ValueError:
                        print(f"⚠️  Invalid CIDR notation: {line}")
                        continue
                else:
                    # Handle individual IPs
                    try:
                        ip = ipaddress.ip_address(line)
                        ALLOWED_IPS.add(str(ip))
                    except ValueError:
                        print(f"⚠️  Invalid IP address: {line}")
                        continue
        
        print(f"🔒 Loaded {len(ALLOWED_IPS)} IP(s) to whitelist")
        for ip in sorted(ALLOWED_IPS):
            print(f"   ✅ {ip}")
            
    except Exception as e:
        print(f"❌ Error loading IP whitelist: {e}")
        # Default to localhost only if config fails
        ALLOWED_IPS = {'127.0.0.1', '::1'}

def is_ip_allowed(client_ip: str) -> bool:
    """Check if client IP is in whitelist"""
    if not ALLOWED_IPS:
        return False
    
    # Handle localhost variations
    if client_ip in ['127.0.0.1', '::1', 'localhost']:
        return '127.0.0.1' in ALLOWED_IPS or '::1' in ALLOWED_IPS
    
    # Direct IP match
    if client_ip in ALLOWED_IPS:
        return True
    
    # Check CIDR networks
    try:
        client_addr = ipaddress.ip_address(client_ip)
        for allowed in ALLOWED_IPS:
            if '/' in allowed:
                try:
                    network = ipaddress.ip_network(allowed, strict=False)
                    if client_addr in network:
                        return True
                except ValueError:
                    continue
    except ValueError:
        pass
    
    return False

def init_database():
    """Initialize SQLite database with required schema"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    # Create table if not exists
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transaction_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            address TEXT UNIQUE NOT NULL,
            last_active_time TEXT NOT NULL,
            indicator TEXT NOT NULL,
            current_money REAL NOT NULL DEFAULT 0.0,
            status BOOLEAN NOT NULL DEFAULT TRUE,
            mother_address TEXT NOT NULL,
            last_transaction TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Add new columns if they don't exist (for existing databases)
    new_columns = [
        ("last_api_fetch", "TIMESTAMP"),
        ("api_fetch_status", "TEXT DEFAULT 'pending'"),
        ("cache_expires", "TIMESTAMP"),
        ("activity_level", "TEXT DEFAULT 'unknown'"),
        ("api_credits_used", "INTEGER DEFAULT 0")
    ]
    
    for column_name, column_def in new_columns:
        try:
            cursor.execute(f"ALTER TABLE transaction_log ADD COLUMN {column_name} {column_def}")
            print(f"✅ Added column: {column_name}")
        except sqlite3.OperationalError as e:
            if "duplicate column name" in str(e).lower():
                print(f"   ℹ️  Column {column_name} already exists")
            else:
                print(f"   ❌ Error adding column {column_name}: {e}")
    
    conn.commit()
    conn.close()

# Pydantic models
class AddressInsert(BaseModel):
    address: str
    indicator: str
    mother_address: Optional[str] = None

class BatchAddressItem(BaseModel):
    address: str
    mother_address: Optional[str] = None

class BatchInsert(BaseModel):
    good: Optional[List[BatchAddressItem]] = []
    bad: Optional[List[BatchAddressItem]] = []

class BatchProcessingResult(BaseModel):
    address: str
    status: str
    mother_address: Optional[str]
    validation: str
    error: Optional[str] = None

class BatchResponse(BaseModel):
    batch_id: str
    summary: dict
    results: dict
    processing_info: dict

class AddressLookupRequest(BaseModel):
    addresses: List[str]

class AddressLookupResponse(BaseModel):
    good: List[str]
    bad: List[str]
    unsure: List[str]
    summary: dict

class AddressRecord(BaseModel):
    id: int
    address: str
    last_active_time: str
    indicator: str
    current_money: float
    status: bool
    mother_address: str
    last_transaction: str
    created_at: str
    updated_at: str

class PaginatedResponse(BaseModel):
    data: List[AddressRecord]
    total: int
    page: int
    page_size: int
    total_pages: int

# Smart caching system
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

# Improved Solana API integration with QuickNode and caching
async def fetch_solana_data(address: str, force_refresh: bool = False) -> tuple:
    """Fetch balance and last transaction data with smart caching"""
    try:
        # Validate Solana address format
        if not is_valid_solana_address(address):
            print(f"❌ Invalid Solana address format: {address}")
            return create_fallback_data("Invalid address format")
        
        # Check cache first (unless force refresh)
        if not force_refresh:
            cached_data = await get_cached_data(address)
            if cached_data:
                return cached_data
        
        print(f"🔍 Fetching fresh data for {address[:20]}... (QuickNode API)")
        
        # Rate limiting before API call
        await rate_limited_api_call()
        
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=QUICKNODE_CONFIG["timeout"])) as session:
            rpc_url = QUICKNODE_CONFIG["endpoint"]
            headers = {'Content-Type': 'application/json'}
            
            print(f"🔍 Fetching data for address: {address[:20]}...")
            
            # Get account balance
            balance_payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getBalance",
                "params": [address]
            }
            
            balance = 0.0
            async with session.post(rpc_url, json=balance_payload, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    if 'result' in data and 'value' in data['result']:
                        balance = data['result']['value'] / 1000000000  # Convert lamports to SOL
                        print(f"   💰 Balance: {balance:.9f} SOL")
                    else:
                        print(f"   ❌ Balance API error: {data}")
                        return create_fallback_data("Balance API error")
                else:
                    print(f"   ❌ Balance request failed with status: {response.status}")
                    return create_fallback_data("Balance request failed")
            
            # Get transaction signatures (last 10 to find meaningful transactions)
            signatures_payload = {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "getSignaturesForAddress",
                "params": [
                    address,
                    {
                        "limit": 10,
                        "commitment": "confirmed"
                    }
                ]
            }
            
            async with session.post(rpc_url, json=signatures_payload, headers=headers) as response:
                if response.status == 200:
                    sig_data = await response.json()
                    
                    if 'result' in sig_data and isinstance(sig_data['result'], list):
                        signatures = sig_data['result']
                        print(f"   📋 Found {len(signatures)} total transactions")
                        
                        if len(signatures) > 0:
                            # Find the most recent MEANINGFUL transaction (skip system/fee transactions)
                            meaningful_transaction = None
                            
                            for sig_info in signatures:
                                # Check if transaction was successful
                                if sig_info.get('err') is None:
                                    # Check transaction age
                                    block_time = sig_info.get('blockTime')
                                    if block_time:
                                        tx_datetime = datetime.fromtimestamp(block_time)
                                        days_ago = (datetime.now() - tx_datetime).days
                                        
                                        print(f"   🔍 Checking transaction from {tx_datetime.strftime('%m/%d %H:%M:%S')} ({days_ago} days ago)")
                                        
                                        # Only consider recent transactions
                                        if days_ago <= 30:
                                            # Pre-check if this transaction is meaningful
                                            is_meaningful = await is_transaction_meaningful(session, sig_info, address, rpc_url, headers)
                                            
                                            if is_meaningful:
                                                meaningful_transaction = sig_info
                                                print(f"   ✅ Found meaningful transaction: {tx_datetime.strftime('%m/%d %H:%M:%S')}")
                                                break
                                            else:
                                                print(f"   ⏭️  Skipping system/fee transaction")
                                        else:
                                            print(f"   ⏳ Skipping old transaction ({days_ago} days)")
                                else:
                                    print(f"   ❌ Skipping failed transaction")
                            
                            if meaningful_transaction:
                                # Get detailed transaction data for the meaningful transaction
                                result = await get_transaction_details(session, meaningful_transaction, address, balance, rpc_url, headers)
                                
                                # Save successful fetch to cache
                                if result:
                                    activity_level = determine_activity_level(result[1])
                                    await save_to_cache(address, result[0], result[1], result[2], activity_level, len(signatures) + 2)
                                
                                return result
                            else:
                                print(f"   ℹ️  No meaningful transactions found - only system/fee transactions")
                                formatted_time = "No meaningful activity"
                                tx_info = {
                                    "is_sent": False,
                                    "amount": 0.0,
                                    "counterpart_address": "No meaningful transactions"
                                }
                                # Cache this result to avoid repeated API calls
                                activity_level = "inactive"
                                await save_to_cache(address, balance, formatted_time, json.dumps(tx_info), activity_level, len(signatures) + 1)
                                return balance, formatted_time, json.dumps(tx_info)
                        else:
                            print(f"   ℹ️  No transactions found - new/unused address")
                            formatted_time = "Never"
                            tx_info = {
                                "is_sent": False,
                                "amount": 0.0,
                                "counterpart_address": "No transactions"
                            }
                            return balance, formatted_time, json.dumps(tx_info)
                    else:
                        print(f"   ❌ Invalid signatures response: {sig_data}")
                        return create_fallback_data("Invalid signatures response", balance)
                else:
                    print(f"   ❌ Signatures request failed with status: {response.status}")
                    balance, fallback_time, fallback_tx = create_fallback_data("Signatures API error", balance)
                    
                    # Save error to cache with short expiry
                    activity_level = "unknown"
                    await save_error_to_cache(address, balance, fallback_time, fallback_tx, "api_error", 1)
                    return balance, fallback_time, fallback_tx
                    
    except asyncio.TimeoutError:
        print(f"   ⏰ Request timeout for address: {address[:20]}...")
        balance, fallback_time, fallback_tx = create_fallback_data("Request timeout")
        await save_error_to_cache(address, balance, fallback_time, fallback_tx, "timeout", 1)
        return balance, fallback_time, fallback_tx
    except Exception as e:
        print(f"   ❌ Error fetching Solana data: {e}")
        balance, fallback_time, fallback_tx = create_fallback_data(f"Exception: {str(e)}")
        await save_error_to_cache(address, balance, fallback_time, fallback_tx, "exception", 1)
        return balance, fallback_time, fallback_tx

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

async def is_transaction_meaningful(session, signature_info, address, rpc_url, headers) -> bool:
    """Quick check if transaction is meaningful without full parsing"""
    try:
        signature = signature_info['signature']
        
        # Get transaction details for quick analysis
        tx_payload = {
            "jsonrpc": "2.0",
            "id": 999,
            "method": "getTransaction",
            "params": [
                signature,
                {"encoding": "json", "maxSupportedTransactionVersion": 0}
            ]
        }
        
        await rate_limited_api_call()  # Rate limiting
        
        async with session.post(rpc_url, json=tx_payload, headers=headers) as tx_response:
            if tx_response.status == 200:
                tx_data = await tx_response.json()
                
                if 'result' in tx_data and tx_data['result']:
                    result = tx_data['result']
                    meta = result.get('meta', {})
                    
                    # Check if transaction failed
                    if meta.get('err'):
                        return False
                    
                    # Check balance changes
                    pre_balances = meta.get('preBalances', [])
                    post_balances = meta.get('postBalances', [])
                    account_keys = result.get('transaction', {}).get('message', {}).get('accountKeys', [])
                    
                    # Find our address in the account keys
                    address_index = -1
                    for i, acc in enumerate(account_keys):
                        if acc == address:
                            address_index = i
                            break
                    
                    if address_index != -1 and address_index < len(pre_balances) and address_index < len(post_balances):
                        # Calculate balance change
                        pre_balance = pre_balances[address_index]
                        post_balance = post_balances[address_index]
                        balance_change = abs(post_balance - pre_balance)
                        amount_sol = balance_change / 1000000000
                        
                        # Only consider meaningful amounts (> 0.001 SOL)
                        if amount_sol >= 0.001:
                            print(f"   ✅ Meaningful transaction found: {amount_sol:.6f} SOL")
                            return True
                        else:
                            print(f"   ⏭️  System/fee transaction: {amount_sol:.9f} SOL")
                            return False
                    
                    return False
                else:
                    return False
            else:
                print(f"   ❌ Quick transaction check failed: {tx_response.status}")
                return False
                
    except Exception as e:
        print(f"   ❌ Error in meaningful transaction check: {e}")
        return False

async def get_transaction_details(session, signature_info, address, balance, rpc_url, headers):
    """Get detailed transaction information"""
    try:
        signature = signature_info['signature']
        block_time = signature_info.get('blockTime', 0)
        
        # Format timestamp
        if block_time:
            dt = datetime.fromtimestamp(block_time)
            formatted_time = dt.strftime("%m/%d %H:%M:%S")
        else:
            formatted_time = datetime.now().strftime("%m/%d %H:%M:%S")
        
        # Get transaction details
        tx_payload = {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "getTransaction",
            "params": [
                signature,
                {"encoding": "json", "maxSupportedTransactionVersion": 0}
            ]
        }
        
        async with session.post(rpc_url, json=tx_payload, headers=headers) as tx_response:
            if tx_response.status == 200:
                tx_data = await tx_response.json()
                
                if 'result' in tx_data and tx_data['result']:
                    return parse_transaction_data_improved(tx_data['result'], signature_info, address, balance)
                else:
                    print(f"   ❌ Transaction details not found: {tx_data}")
                    # Return basic info without details
                    tx_info = {
                        "is_sent": False,
                        "amount": 0.0,
                        "counterpart_address": "Transaction details unavailable"
                    }
                    return balance, formatted_time, json.dumps(tx_info)
            else:
                print(f"   ❌ Transaction details request failed: {tx_response.status}")
                tx_info = {
                    "is_sent": False,
                    "amount": 0.0,
                    "counterpart_address": "API error"
                }
                return balance, formatted_time, json.dumps(tx_info)
                
    except Exception as e:
        print(f"   ❌ Error getting transaction details: {e}")
        tx_info = {
            "is_sent": False,
            "amount": 0.0,
            "counterpart_address": f"Error: {str(e)}"
        }
        return balance, formatted_time, json.dumps(tx_info)

def is_valid_solana_address(address: str) -> bool:
    """Validate Solana address format"""
    try:
        # Solana addresses are base58 encoded and should be 32-44 characters
        if not address or len(address) < 32 or len(address) > 44:
            return False
        # Check if it contains only base58 characters
        base58_chars = set('123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz')
        return all(c in base58_chars for c in address)
    except Exception:
        return False

def parse_transaction_data_improved(tx_result: dict, signature_info: dict, address: str, balance: float) -> tuple:
    """Parse transaction data from Solana RPC response with improved accuracy"""
    try:
        # Get timestamp
        block_time = signature_info.get('blockTime', 0)
        if block_time:
            dt = datetime.fromtimestamp(block_time)
            formatted_time = dt.strftime("%m/%d %H:%M:%S")
        else:
            formatted_time = datetime.now().strftime("%m/%d %H:%M:%S")
        
        print(f"   🔍 Parsing transaction from {formatted_time}")
        
        # Parse transaction metadata
        meta = tx_result.get('meta', {})
        
        # Check if transaction was successful
        if meta.get('err'):
            print(f"   ❌ Transaction failed: {meta['err']}")
            tx_info = {
                "is_sent": False,
                "amount": 0.0,
                "counterpart_address": "Failed transaction"
            }
            return balance, formatted_time, json.dumps(tx_info)
        
        # Get balance changes
        pre_balances = meta.get('preBalances', [])
        post_balances = meta.get('postBalances', [])
        account_keys = tx_result.get('transaction', {}).get('message', {}).get('accountKeys', [])
        
        print(f"   📊 Transaction has {len(account_keys)} accounts, {len(pre_balances)} balance changes")
        
        # Find our address in the account keys
        address_index = -1
        for i, acc in enumerate(account_keys):
            if acc == address:
                address_index = i
                break
        
        if address_index == -1:
            print(f"   ⚠️  Address not found in transaction accounts")
            tx_info = {
                "is_sent": False,
                "amount": 0.0,
                "counterpart_address": "Address not in transaction"
            }
            return balance, formatted_time, json.dumps(tx_info)
        
        # Calculate actual balance change for our address
        if address_index < len(pre_balances) and address_index < len(post_balances):
            pre_balance = pre_balances[address_index]
            post_balance = post_balances[address_index]
            balance_change = post_balance - pre_balance
            
            amount = abs(balance_change) / 1000000000  # Convert lamports to SOL
            is_sent = balance_change < 0
            
            print(f"   💰 Balance change: {balance_change} lamports ({amount:.9f} SOL)")
            print(f"   📤 Direction: {'Sent' if is_sent else 'Received'}")
            
            # Since we pre-filtered for meaningful transactions, this should be significant
            print(f"   💰 Meaningful transaction: {amount:.6f} SOL")
            
            # Find counterpart address (the other main account in the transaction)
            counterpart_address = "Unknown"
            
            # Look for other accounts that had significant balance changes
            for i, (pre, post) in enumerate(zip(pre_balances, post_balances)):
                if i != address_index and abs(post - pre) > 1000:  # More than 1000 lamports change
                    if i < len(account_keys):
                        counterpart_address = account_keys[i]
                        print(f"   🔗 Found counterpart: {counterpart_address[:20]}...")
                        break
            
            if counterpart_address == "Unknown":
                # For meaningful transactions without clear counterpart
                counterpart_address = "DeFi/Program interaction"
            
            # If no meaningful balance change detected
            if amount == 0.0:
                print(f"   ℹ️  No balance change detected - program interaction")
                counterpart_address = "Program interaction"
        else:
            print(f"   ❌ Balance data incomplete")
            amount = 0.0
            is_sent = False
            counterpart_address = "Data incomplete"
        
        tx_info = {
            "is_sent": is_sent,
            "amount": amount,
            "counterpart_address": counterpart_address
        }
        
        print(f"   ✅ Transaction parsed: {amount:.9f} SOL {'sent to' if is_sent else 'received from'} {counterpart_address[:20]}...")
        
        # Determine activity level and save to cache
        activity_level = determine_activity_level(formatted_time)
        # Note: Cache saving will be handled by the calling function
        
        return balance, formatted_time, json.dumps(tx_info)
        
    except Exception as e:
        print(f"   ❌ Error parsing transaction: {e}")
        return create_fallback_data("Parse error", balance)

def create_fallback_data(reason: str, balance: float = 0.0) -> tuple:
    """Create fallback data when API calls fail"""
    formatted_time = "API Error"
    tx_info = {
        "is_sent": False,
        "amount": 0.0,
        "counterpart_address": f"Error: {reason}"
    }
    return balance, formatted_time, json.dumps(tx_info)

async def fetch_solana_data_immediate(address: str) -> tuple:
    """Fetch Solana data immediately without rate limiting (for direct API calls)"""
    try:
        if not is_valid_solana_address(address):
            print(f"❌ Invalid address: {address}")
            return create_fallback_data("Invalid address")
        
        print(f"⚡ IMMEDIATE fetch for {address[:20]}...")
        
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
            rpc_url = QUICKNODE_CONFIG["endpoint"]
            headers = {'Content-Type': 'application/json'}
            
            # Get balance
            balance_payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getBalance", 
                "params": [address]
            }
            
            balance = 0.0
            async with session.post(rpc_url, json=balance_payload, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    if 'result' in data and 'value' in data['result']:
                        balance = data['result']['value'] / 1000000000
                        print(f"   💰 Balance: {balance:.9f} SOL")
                    else:
                        return create_fallback_data("Balance error")
                else:
                    return create_fallback_data("Balance request failed")
            
            # Get meaningful transactions
            signatures_payload = {
                "jsonrpc": "2.0",
                "id": 2, 
                "method": "getSignaturesForAddress",
                "params": [address, {"limit": 20}]
            }
            
            async with session.post(rpc_url, json=signatures_payload, headers=headers) as response:
                if response.status == 200:
                    sig_data = await response.json()
                    
                    if 'result' in sig_data and isinstance(sig_data['result'], list):
                        signatures = sig_data['result']
                        
                        # Search for first meaningful transaction
                        for sig_info in signatures:
                            if sig_info.get('err') is None:
                                block_time = sig_info.get('blockTime')
                                if block_time:
                                    tx_datetime = datetime.fromtimestamp(block_time)
                                    days_ago = (datetime.now() - tx_datetime).days
                                    
                                    if days_ago <= 90:
                                        # Check if meaningful immediately
                                        tx_payload = {
                                            "jsonrpc": "2.0",
                                            "id": 3,
                                            "method": "getTransaction",
                                            "params": [sig_info['signature'], {"encoding": "json", "maxSupportedTransactionVersion": 0}]
                                        }
                                        
                                        async with session.post(rpc_url, json=tx_payload, headers=headers) as tx_response:
                                            if tx_response.status == 200:
                                                tx_data = await tx_response.json()
                                                
                                                if 'result' in tx_data and tx_data['result']:
                                                    # Quick meaningful check
                                                    if await is_meaningful_quick(tx_data['result'], address):
                                                        # Parse and return
                                                        formatted_time = tx_datetime.strftime("%m/%d %H:%M:%S")
                                                        tx_info = await parse_meaningful_transaction(tx_data['result'], address)
                                                        print(f"   ✅ Found meaningful: {formatted_time}")
                                                        return balance, formatted_time, json.dumps(tx_info)
                        
                        # No meaningful transactions found
                        return balance, "No meaningful activity", json.dumps({
                            "is_sent": False,
                            "amount": 0.0,
                            "counterpart_address": "No meaningful transactions"
                        })
                    else:
                        return create_fallback_data("Invalid signatures", balance)
                else:
                    return create_fallback_data("Signatures failed", balance)
                    
    except Exception as e:
        return create_fallback_data(f"Exception: {str(e)}")

async def is_meaningful_quick(tx_result: dict, address: str) -> bool:
    """Quick check if transaction is meaningful"""
    try:
        meta = tx_result.get('meta', {})
        if meta.get('err'):
            return False
        
        pre_balances = meta.get('preBalances', [])
        post_balances = meta.get('postBalances', [])
        account_keys = tx_result.get('transaction', {}).get('message', {}).get('accountKeys', [])
        
        for i, acc in enumerate(account_keys):
            if acc == address and i < len(pre_balances) and i < len(post_balances):
                balance_change = abs(post_balances[i] - pre_balances[i])
                amount_sol = balance_change / 1000000000
                return amount_sol >= 0.001
        
        return False
    except:
        return False

async def parse_meaningful_transaction(tx_result: dict, address: str) -> dict:
    """Parse meaningful transaction details"""
    try:
        meta = tx_result.get('meta', {})
        pre_balances = meta.get('preBalances', [])
        post_balances = meta.get('postBalances', [])
        account_keys = tx_result.get('transaction', {}).get('message', {}).get('accountKeys', [])
        
        for i, acc in enumerate(account_keys):
            if acc == address and i < len(pre_balances) and i < len(post_balances):
                balance_change = post_balances[i] - pre_balances[i]
                amount = abs(balance_change) / 1000000000
                is_sent = balance_change < 0
                
                # Find counterpart
                counterpart = "Unknown"
                for j, (pre, post) in enumerate(zip(pre_balances, post_balances)):
                    if j != i and abs(post - pre) > 1000000 and j < len(account_keys):
                        counterpart = account_keys[j]
                        break
                
                if counterpart == "Unknown":
                    counterpart = "DeFi/Program"
                
                return {
                    "is_sent": is_sent,
                    "amount": amount,
                    "counterpart_address": counterpart
                }
        
        return {
            "is_sent": False,
            "amount": 0.0,
            "counterpart_address": "Parse error"
        }
    except:
        return {
            "is_sent": False,
            "amount": 0.0,
            "counterpart_address": "Parse error"
        }

# Batch processing functions

def generate_batch_id() -> str:
    """Generate unique batch ID"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = str(uuid.uuid4())[:8]
    return f"batch_{timestamp}_{unique_id}"

def validate_solana_address(address: str) -> tuple[bool, str]:
    """Validate Solana address and return status"""
    if not address:
        return False, "Address is required"
    
    if not is_valid_solana_address(address):
        return False, "Invalid Solana address format"
    
    return True, "Valid"

async def process_batch_addresses(batch_data: BatchInsert, batch_id: str):
    """Process batch of addresses in background"""
    results = {"good": [], "bad": []}
    
    # Process good addresses
    if batch_data.good:
        for item in batch_data.good:
            result = await process_single_address(item.address, "Good", item.mother_address, batch_id)
            results["good"].append(result)
    
    # Process bad addresses  
    if batch_data.bad:
        for item in batch_data.bad:
            result = await process_single_address(item.address, "Bad", item.mother_address, batch_id)
            results["bad"].append(result)
    
    print(f"🎯 Batch {batch_id} processing completed")
    return results

async def process_single_address(address: str, indicator: str, mother_address: Optional[str], batch_id: str) -> dict:
    """Process single address within batch"""
    try:
        # Validate address
        is_valid, validation_msg = validate_solana_address(address)
        if not is_valid:
            print(f"❌ Skipped invalid address in {batch_id}: {address} - {validation_msg}")
            return {
                "address": address,
                "status": "skipped",
                "mother_address": None,
                "validation": "invalid",
                "error": validation_msg
            }
        
        # Use address as mother_address if not provided
        final_mother_address = mother_address if mother_address else address
        
        # Fetch Solana data
        balance, last_active_time, last_transaction = await fetch_solana_data(address)
        
        # Update database
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        # Check if record exists
        cursor.execute("SELECT id FROM transaction_log WHERE address = ?", (address,))
        existing_record = cursor.fetchone()
        
        if existing_record:
            # Update existing record
            cursor.execute('''
                UPDATE transaction_log 
                SET last_active_time = ?, indicator = ?, current_money = ?, 
                    mother_address = ?, last_transaction = ?, updated_at = ?, status = ?
                WHERE address = ?
            ''', (last_active_time, indicator, balance, final_mother_address, last_transaction, 
                  datetime.now().isoformat(), True, address))
            
            print(f"✅ Updated existing record in {batch_id}: {address}")
        else:
            # Insert new record
            cursor.execute('''
                INSERT INTO transaction_log 
                (address, last_active_time, indicator, current_money, status, mother_address, last_transaction, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (address, last_active_time, indicator, balance, True, final_mother_address, last_transaction, datetime.now().isoformat()))
            
            print(f"✅ Inserted new record in {batch_id}: {address}")
        
        conn.commit()
        conn.close()
        
        return {
            "address": address,
            "status": "completed",
            "mother_address": final_mother_address,
            "validation": "valid",
            "balance": balance,
            "last_transaction": json.loads(last_transaction)
        }
        
    except Exception as e:
        print(f"❌ Error processing address {address} in {batch_id}: {e}")
        return {
            "address": address,
            "status": "failed",
            "mother_address": mother_address,
            "validation": "valid",
            "error": str(e)
        }

# Background worker system
background_worker_task = None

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

# Lifespan event handler (replaces deprecated on_event)
@asynccontextmanager
async def lifespan(app: FastAPI):
    global background_worker_task
    
    # Startup
    init_database()
    print("🚀 Database initialized successfully")
    load_ip_whitelist()
    print("🛡️  IP whitelist loaded successfully")
    
    # Start background worker
    background_worker_task = asyncio.create_task(background_worker())
    print("🔄 Background worker started")
    
    yield
    
    # Shutdown
    if background_worker_task:
        background_worker_task.cancel()
        try:
            await background_worker_task
        except asyncio.CancelledError:
            pass
    print("🔒 Application shutting down")

# Initialize FastAPI app with lifespan
app = FastAPI(title="Solana Transaction Monitor", lifespan=lifespan)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# IP Whitelisting Middleware
@app.middleware("http")
async def ip_whitelist_middleware(request: Request, call_next):
    """Middleware to check if client IP is whitelisted"""
    # Get client IP
    client_ip = request.client.host if request.client else "unknown"
    
    # Handle forwarded headers (for reverse proxies)
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        client_ip = forwarded_for.split(",")[0].strip()
    
    # Check if IP is allowed
    if not is_ip_allowed(client_ip):
        print(f"🚫 Blocked access from IP: {client_ip}")
        raise HTTPException(
            status_code=403,
            detail=f"Access denied. IP {client_ip} is not whitelisted."
        )
    
    print(f"✅ Allowed access from IP: {client_ip}")
    response = await call_next(request)
    return response

# Admin endpoint to reload IP whitelist
@app.post("/api/admin/reload-whitelist")
async def reload_whitelist():
    """Reload IP whitelist from .config file"""
    try:
        load_ip_whitelist()
        return {
            "message": "IP whitelist reloaded successfully",
            "allowed_ips": list(ALLOWED_IPS),
            "count": len(ALLOWED_IPS)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to reload whitelist: {str(e)}")

@app.get("/api/admin/whitelist-status")
async def get_whitelist_status():
    """Get current IP whitelist status"""
    return {
        "allowed_ips": list(ALLOWED_IPS),
        "count": len(ALLOWED_IPS),
        "config_file": CONFIG_FILE
    }

@app.get("/api/admin/api-usage")
async def get_api_usage():
    """Get QuickNode API usage statistics"""
    try:
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        # Get total credits used
        cursor.execute("SELECT SUM(api_credits_used) FROM transaction_log WHERE status = 1")
        total_credits = cursor.fetchone()[0] or 0
        
        # Get usage by activity level
        cursor.execute('''
            SELECT activity_level, COUNT(*), SUM(api_credits_used), AVG(api_credits_used)
            FROM transaction_log 
            WHERE status = 1
            GROUP BY activity_level
        ''')
        usage_by_activity = cursor.fetchall()
        
        # Get cache hit rate
        cursor.execute("SELECT api_fetch_status, COUNT(*) FROM transaction_log WHERE status = 1 GROUP BY api_fetch_status")
        cache_stats = cursor.fetchall()
        
        conn.close()
        
        return {
            "quicknode_endpoint": QUICKNODE_CONFIG["endpoint"][:50] + "...",
            "rate_limit": QUICKNODE_CONFIG["rate_limit"],
            "total_credits_used": total_credits,
            "monthly_limit": 10000000,
            "usage_percentage": (total_credits / 10000000) * 100,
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
            ],
            "refresh_intervals": REFRESH_INTERVALS,
            "cache_durations": CACHE_DURATIONS
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/test-address/{address}")
async def test_address(address: str):
    """Test endpoint to verify Solana API integration"""
    try:
        balance, last_active_time, last_transaction = await fetch_solana_data(address)
        return {
            "address": address,
            "balance": balance,
            "last_active_time": last_active_time,
            "last_transaction": json.loads(last_transaction),
            "status": "success"
        }
    except Exception as e:
        return {
            "address": address,
            "error": str(e),
            "status": "error"
        }

@app.post("/api/addresses/batch")
async def insert_addresses_batch(data: BatchInsert):
    """Insert multiple addresses in batch (supports both single and multiple)"""
    try:
        # Generate unique batch ID
        batch_id = generate_batch_id()
        
        # Validate input
        total_addresses = len(data.good or []) + len(data.bad or [])
        if total_addresses == 0:
            raise HTTPException(status_code=400, detail="No addresses provided")
        
        # Validate individual addresses and prepare results
        good_results = []
        bad_results = []
        valid_count = 0
        invalid_count = 0
        
        # Validate good addresses
        if data.good:
            for item in data.good:
                is_valid, validation_msg = validate_solana_address(item.address)
                if is_valid:
                    good_results.append({
                        "address": item.address,
                        "status": "queued",
                        "mother_address": item.mother_address or item.address,
                        "validation": "valid"
                    })
                    valid_count += 1
                else:
                    good_results.append({
                        "address": item.address,
                        "status": "skipped",
                        "mother_address": None,
                        "validation": "invalid",
                        "error": validation_msg
                    })
                    invalid_count += 1
        
        # Validate bad addresses
        if data.bad:
            for item in data.bad:
                is_valid, validation_msg = validate_solana_address(item.address)
                if is_valid:
                    bad_results.append({
                        "address": item.address,
                        "status": "queued",
                        "mother_address": item.mother_address or item.address,
                        "validation": "valid"
                    })
                    valid_count += 1
                else:
                    bad_results.append({
                        "address": item.address,
                        "status": "skipped", 
                        "mother_address": None,
                        "validation": "invalid",
                        "error": validation_msg
                    })
                    invalid_count += 1
        
        # Start background processing for valid addresses
        if valid_count > 0:
            asyncio.create_task(process_batch_addresses(data, batch_id))
        
        # Prepare response
        response = {
            "batch_id": batch_id,
            "summary": {
                "total_submitted": total_addresses,
                "total_valid": valid_count,
                "total_invalid": invalid_count,
                "good_count": len(data.good or []),
                "bad_count": len(data.bad or []),
                "processing_status": "in_progress" if valid_count > 0 else "completed"
            },
            "results": {
                "good": good_results,
                "bad": bad_results
            },
            "processing_info": {
                "estimated_completion": f"{valid_count * 2}-{valid_count * 4} seconds",
                "background_tasks": valid_count
            }
        }
        
        print(f"🚀 Batch {batch_id} submitted: {valid_count} valid, {invalid_count} invalid")
        return response
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/address")
async def insert_address_direct(data: AddressInsert):
    """Insert single address with immediate processing (no rate limiting delays)"""
    try:
        print(f"🚀 Direct insert request for: {data.address[:20]}...")
        
        # Validate input
        if not data.address:
            raise HTTPException(status_code=400, detail="Address is required")
        
        if data.indicator not in ["good", "bad", "unsure"]:
            raise HTTPException(status_code=400, detail="Indicator must be 'good', 'bad', or 'unsure'")
        
        # Use address as mother_address if not provided
        mother_addr = data.mother_address if data.mother_address else data.address
        
        # Fetch data immediately (bypass rate limiting for direct requests)
        balance, last_active_time, last_transaction = await fetch_solana_data_immediate(data.address)
        
        # Insert/Update database immediately
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        # Check if record exists
        cursor.execute("SELECT id FROM transaction_log WHERE address = ?", (data.address,))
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
            ''', (last_active_time, data.indicator.title(), balance, mother_addr, last_transaction, 
                  now, now, True, data.address))
            
            print(f"✅ Updated existing record: {data.address[:20]}...")
            operation = "updated"
        else:
            # Insert new record
            cursor.execute('''
                INSERT INTO transaction_log 
                (address, last_active_time, indicator, current_money, status, mother_address, 
                 last_transaction, updated_at, last_api_fetch, api_fetch_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (data.address, last_active_time, data.indicator.title(), balance, True, mother_addr, 
                  last_transaction, now, now, 'success'))
            
            print(f"✅ Inserted new record: {data.address[:20]}...")
            operation = "inserted"
        
        conn.commit()
        conn.close()
        
        # Parse transaction for response
        try:
            tx_data = json.loads(last_transaction)
        except:
            tx_data = {"is_sent": False, "amount": 0.0, "counterpart_address": "Parse error"}
        
        return {
            "message": f"Address {operation} successfully",
            "status": "completed",
            "data": {
                "address": data.address,
                "indicator": data.indicator.title(),
                "mother_address": mother_addr,
                "balance": balance,
                "last_active_time": last_active_time,
                "last_transaction": tx_data,
                "operation": operation
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Direct insert error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/addresses/lookup", response_model=AddressLookupResponse)
async def lookup_address_labels(data: AddressLookupRequest):
    """Look up address labels from database and categorize by indicator"""
    try:
        print(f"🔍 Looking up labels for {len(data.addresses)} addresses...")
        
        # Initialize result categories
        good_addresses = []
        bad_addresses = []
        unsure_addresses = []
        found_count = 0
        not_found_count = 0
        
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        for address in data.addresses:
            # Validate address format
            if not is_valid_solana_address(address):
                print(f"   ❌ Invalid address format: {address[:20]}... - adding to unsure")
                unsure_addresses.append(address)
                not_found_count += 1
                continue
            
            # Search in database
            cursor.execute('''
                SELECT indicator, last_active_time, current_money 
                FROM transaction_log 
                WHERE address = ? AND status = 1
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
                # Address not found in database - add as unsure
                not_found_count += 1
                unsure_addresses.append(address)
                print(f"   ❓ Not found: {address[:20]}... - adding as UNSURE")
                
                # Insert as unsure in database (immediate fetch)
                try:
                    balance, last_active_time, last_transaction = await fetch_solana_data_immediate(address)
                    
                    now = datetime.now().isoformat()
                    cursor.execute('''
                        INSERT INTO transaction_log 
                        (address, last_active_time, indicator, current_money, status, mother_address, 
                         last_transaction, updated_at, last_api_fetch, api_fetch_status)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (address, last_active_time, 'Unsure', balance, True, address, 
                          last_transaction, now, now, 'success'))
                    
                    print(f"   ➕ Added as UNSURE: {address[:20]}... (Balance: {balance:.6f} SOL)")
                    
                except Exception as e:
                    print(f"   ❌ Error adding unsure address {address[:20]}...: {e}")
        
        conn.commit()
        conn.close()
        
        # Prepare response
        response = AddressLookupResponse(
            good=good_addresses,
            bad=bad_addresses,
            unsure=unsure_addresses,
            summary={
                "total_addresses": len(data.addresses),
                "found_in_database": found_count,
                "not_found_added_as_unsure": not_found_count,
                "good_count": len(good_addresses),
                "bad_count": len(bad_addresses),
                "unsure_count": len(unsure_addresses)
            }
        )
        
        print(f"📊 Lookup complete: {found_count} found, {not_found_count} added as unsure")
        print(f"   🟢 Good: {len(good_addresses)}")
        print(f"   🔴 Bad: {len(bad_addresses)}")
        print(f"   🟡 Unsure: {len(unsure_addresses)}")
        
        return response
        
    except Exception as e:
        print(f"❌ Lookup error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Old function removed - now using unified batch processing

@app.get("/api/addresses", response_model=PaginatedResponse)
async def get_addresses(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    search: Optional[str] = Query(None),
    indicator: Optional[str] = Query(None),
    balance_min: Optional[float] = Query(None),
    balance_max: Optional[float] = Query(None),
    transaction_type: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None)
):
    """Get paginated addresses with optional search and filters"""
    try:
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        # Build query with filters (always include status = true)
        where_conditions = ["status = 1"]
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
            where_conditions.append("DATE(updated_at) >= ?")
            params.append(date_from)
            
        if date_to:
            where_conditions.append("DATE(updated_at) <= ?")
            params.append(date_to)
        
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
            ORDER BY updated_at DESC
            LIMIT ? OFFSET ?
        '''
        cursor.execute(data_query, params + [page_size, offset])
        
        rows = cursor.fetchall()
        conn.close()
        
        # Convert to AddressRecord objects
        records = []
        for row in rows:
            records.append(AddressRecord(
                id=row[0],
                address=row[1],
                last_active_time=row[2],
                indicator=row[3],
                current_money=row[4],
                status=row[5],
                mother_address=row[6],
                last_transaction=row[7],
                created_at=row[8],
                updated_at=row[9]
            ))
        
        total_pages = (total + page_size - 1) // page_size
        
        return PaginatedResponse(
            data=records,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.put("/api/addresses/{address_id}/status")
async def update_address_status(address_id: int):
    """Update address status to false (soft delete)"""
    try:
        conn = sqlite3.connect(DATABASE_PATH)
        cursor = conn.cursor()
        
        cursor.execute(
            "UPDATE transaction_log SET status = ?, updated_at = ? WHERE id = ?",
            (False, datetime.now().isoformat(), address_id)
        )
        
        if cursor.rowcount == 0:
            conn.close()
            raise HTTPException(status_code=404, detail="Address not found")
        
        conn.commit()
        conn.close()
        
        return {"message": "Status updated successfully"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Create static directory if it doesn't exist
if not os.path.exists("static"):
    os.makedirs("static")
    os.makedirs("static/css")
    os.makedirs("static/js")

# Serve static files (frontend)
app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    uvicorn.run("backend:app", host="0.0.0.0", port=8000, reload=True)
