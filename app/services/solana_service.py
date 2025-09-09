"""
Solana blockchain API service
All Solana API interactions and transaction processing
"""

import asyncio
import aiohttp
import json
from datetime import datetime
from ..config.settings import QUICKNODE_CONFIG, TRANSACTION_FILTERS
from ..utils.validators import is_valid_solana_address
from ..utils.rate_limiter import rate_limited_api_call
from ..utils.helpers import determine_activity_level
from .cache_service import save_to_cache, save_error_to_cache

async def fetch_solana_data(address: str, force_refresh: bool = False) -> tuple:
    """Fetch balance and last transaction data with smart caching"""
    try:
        # Validate Solana address format
        if not is_valid_solana_address(address):
            print(f"❌ Invalid Solana address format: {address}")
            return create_fallback_data("Invalid address format")
        
        # Check cache first (unless force refresh)
        if not force_refresh:
            from .cache_service import get_cached_data
            cached_data = await get_cached_data(address)
            if cached_data:
                return cached_data
        
        print(f"🔍 Fetching fresh data for {address[:20]}... (QuickNode API)")
        
        # Rate limiting before API call
        await rate_limited_api_call()
        
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=QUICKNODE_CONFIG["timeout"])) as session:
            rpc_url = QUICKNODE_CONFIG["endpoint"]
            headers = {'Content-Type': 'application/json'}
            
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
            
            # Get meaningful transactions
            return await get_meaningful_transaction(session, address, balance, rpc_url, headers)
                    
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
            
            # Get meaningful transactions immediately
            return await get_meaningful_transaction_immediate(session, address, balance, rpc_url, headers)
                    
    except Exception as e:
        return create_fallback_data(f"Exception: {str(e)}")

async def get_meaningful_transaction(session, address, balance, rpc_url, headers):
    """Find meaningful transactions with rate limiting"""
    signatures_payload = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "getSignaturesForAddress",
        "params": [
            address,
            {
                "limit": TRANSACTION_FILTERS["max_signatures_check"],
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
                    # Find the most recent MEANINGFUL transaction
                    meaningful_transaction = None
                    
                    for sig_info in signatures:
                        if sig_info.get('err') is None:
                            block_time = sig_info.get('blockTime')
                            if block_time:
                                tx_datetime = datetime.fromtimestamp(block_time)
                                days_ago = (datetime.now() - tx_datetime).days
                                
                                print(f"   🔍 Checking transaction from {tx_datetime.strftime('%m/%d %H:%M:%S')} ({days_ago} days ago)")
                                
                                if days_ago <= TRANSACTION_FILTERS["max_days_back"]:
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
                        # Get detailed transaction data
                        result = await get_transaction_details(session, meaningful_transaction, address, balance, rpc_url, headers)
                        
                        # Save successful fetch to cache
                        if result:
                            activity_level = determine_activity_level(result[1])
                            await save_to_cache(address, result[0], result[1], result[2], activity_level, len(signatures) + 2)
                        
                        return result
                    else:
                        print(f"   ℹ️  No meaningful transactions found")
                        formatted_time = "No meaningful activity"
                        tx_info = {
                            "is_sent": False,
                            "amount": 0.0,
                            "counterpart_address": "No meaningful transactions"
                        }
                        # Cache this result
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
                print(f"   ❌ Invalid signatures response")
                return create_fallback_data("Invalid signatures response", balance)
        else:
            print(f"   ❌ Signatures request failed with status: {response.status}")
            balance, fallback_time, fallback_tx = create_fallback_data("Signatures API error", balance)
            await save_error_to_cache(address, balance, fallback_time, fallback_tx, "api_error", 1)
            return balance, fallback_time, fallback_tx

async def get_meaningful_transaction_immediate(session, address, balance, rpc_url, headers):
    """Find meaningful transactions immediately without rate limiting"""
    signatures_payload = {
        "jsonrpc": "2.0",
        "id": 2, 
        "method": "getSignaturesForAddress",
        "params": [address, {"limit": TRANSACTION_FILTERS["max_signatures_check"]}]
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
                            
                            if days_ago <= TRANSACTION_FILTERS["max_days_back"]:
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
                                            if is_meaningful_quick(tx_data['result'], address):
                                                # Parse and return
                                                formatted_time = tx_datetime.strftime("%m/%d %H:%M:%S")
                                                tx_info = parse_meaningful_transaction(tx_data['result'], address)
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

async def is_transaction_meaningful(session, signature_info, address, rpc_url, headers) -> bool:
    """Quick check if transaction is meaningful without full parsing"""
    try:
        signature = signature_info['signature']
        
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
                    return is_meaningful_quick(tx_data['result'], address)
                else:
                    return False
            else:
                print(f"   ❌ Quick transaction check failed: {tx_response.status}")
                return False
                
    except Exception as e:
        print(f"   ❌ Error in meaningful transaction check: {e}")
        return False

def is_meaningful_quick(tx_result: dict, address: str) -> bool:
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
                return amount_sol >= TRANSACTION_FILTERS["meaningful_amount_sol"]
        
        return False
    except:
        return False

def parse_meaningful_transaction(tx_result: dict, address: str) -> dict:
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
                    if j != i and abs(post - pre) > TRANSACTION_FILTERS["meaningful_lamports"] and j < len(account_keys):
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

async def get_transaction_details(session, signature_info, address, balance, rpc_url, headers):
    """Get detailed transaction information"""
    try:
        signature = signature_info['signature']
        block_time = signature_info.get('blockTime', 0)
        
        if block_time:
            dt = datetime.fromtimestamp(block_time)
            formatted_time = dt.strftime("%m/%d %H:%M:%S")
        else:
            formatted_time = datetime.now().strftime("%m/%d %H:%M:%S")
        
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
                    print(f"   ❌ Transaction details not found")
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
            
            # Find counterpart address
            counterpart_address = "Unknown"
            
            # Look for other accounts that had significant balance changes
            for i, (pre, post) in enumerate(zip(pre_balances, post_balances)):
                if i != address_index and abs(post - pre) > TRANSACTION_FILTERS["meaningful_lamports"]:
                    if i < len(account_keys):
                        counterpart_address = account_keys[i]
                        print(f"   🔗 Found counterpart: {counterpart_address[:20]}...")
                        break
            
            if counterpart_address == "Unknown":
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
