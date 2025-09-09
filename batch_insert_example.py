#!/usr/bin/env python3
"""
Batch Address Insertion Example
Demonstrates how to use the batch API to insert multiple Solana addresses
"""

import requests
import json
import time
from typing import List, Dict, Optional

class SolanaTransactionAPI:
    """API client for Solana Transaction Monitor"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json'
        })
    
    def insert_batch(self, good_addresses: List[Dict] = None, bad_addresses: List[Dict] = None) -> Dict:
        """
        Insert multiple addresses using batch endpoint
        
        Args:
            good_addresses: List of {"address": str, "mother_address": str (optional)}
            bad_addresses: List of {"address": str, "mother_address": str (optional)}
        
        Returns:
            Batch response with detailed status
        """
        batch_data = {}
        
        if good_addresses:
            batch_data["good"] = good_addresses
        
        if bad_addresses:
            batch_data["bad"] = bad_addresses
        
        if not good_addresses and not bad_addresses:
            raise ValueError("At least one address list must be provided")
        
        try:
            response = self.session.post(
                f"{self.base_url}/api/addresses/batch",
                json=batch_data
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                return {
                    "error": f"HTTP {response.status_code}",
                    "detail": response.text
                }
                
        except Exception as e:
            return {
                "error": "Request failed",
                "detail": str(e)
            }
    
    def get_batch_status(self, batch_id: str) -> Dict:
        """Get status of a specific batch"""
        try:
            response = self.session.get(f"{self.base_url}/api/admin/whitelist-status")
            return response.json() if response.status_code == 200 else {"error": response.text}
        except Exception as e:
            return {"error": str(e)}

def main():
    """Example usage of batch insertion"""
    
    print("🚀 Solana Transaction Monitor - Batch Insert Example")
    print("=" * 60)
    
    # Initialize API client
    api = SolanaTransactionAPI()
    
    # Example 1: Mixed batch with good and bad addresses
    print("\n1️⃣  Example 1: Mixed Batch (Good + Bad addresses)")
    
    good_addresses = [
        {
            "address": "D6mkyivneij3pVjkfiUN7yrqTsa65EKAWX2eP7SUKTHz",  "mother_address":"4daxRFKDKpnAj7eUKivevh3hKD6k1MbNeAwKo29u9cz5"
        },
        {
            "address": "4daxRFKDKpnAj7eUKivevh3hKD6k1MbNeAwKo29u9cz5"  
        },
        {
            "address": "DsNrwmsRBCjGSQraLswKgkA6b3Ho6a5ogjvApYUgFT96"  
        },
        {
            "address": "HhqqDDt9uRq8PyjujWp37ToJBotfKJtQ344noYhPi1aq"  
        },
        {
            "address": "6LdZsPGLq5Hg1UZeBxauoshdeKi4wWAtSQrPgATJQKoC"  
        },
        {
            "address": "DHG71tiyC4Gi1dTR9JVRAwaj35rQNe8V7vsDLZYYK5mf"  
        },
        {
            "address": "9DEVSQcPxVSWHTxNNDU4zmQu4XU7yHCCuNAY3ASsjLZC"  
        },
        {
            "address": "BCHKaZUxsNpPZD6AwVTE9St5grR68Ump5Pawhby26pxq"  
        },
        {
            "address": "F3qiFNwocfPoTbEh3BEDZYHZ4NHKUgdn4r5DkxyxF4TZ"  
        },
        {
            "address": "tmiFyRCGsxpXqCG6682q3H3HTMPQQq4MjUDe7jaaqUX"  
        },
        {
            "address": "8QMnbx7GRnRGLznBPQrbZbHYV8aoQJwxqyLXw1h8kSRb"  
        },
        {
            "address": "2NbcY2oCxN5eJpb2QJcR2dnuocYBrxN6GhCCEwBjDeKq"  
        },
        {
            "address": "e4HrQs6SKJAHxCMkELaDGpvaWNCqWPzTf2PR5KatJGF"  
        },
        {
            "address": "J3y2x4geLookiWhR6da2SJZj6F6JqVUb9H15f4q7hVPv"  
        },
        {
            "address": "8oFNuyY7tA4Cw6dqamxzciAUYqPPCvckoT9srhvvUWkx"  
        },
        {
            "address": "3qVEWHLehH7aV63mBRYu8U2SyScPgpuAppoZbxafbdit"  
        },
        {
            "address": "HYj34ZEQBd54AftwQ2VRpfuWTwwuQ2GhYpazseGJeQrW"  
        },
        {
            "address": "HpWXaowaFPASTkpov6Uho6E8umFvDc4tH1K22qu2HzRT"  
        },
        {
            "address": "5TCHaMSSpE2dtBtZupXdtJ3X95j58jZH9BCNXSaG5uAh"  
        },
        {
            "address": "8AuvVLKgFFKNg2xqNQhnV2gwR5Q9U3EWWwqNBn5AeHUy"  
        },
        {
            "address": "28iiy9ag6hXVQzoFLz8rt3cCfCk33sf7MD6r1MVDfZyN"  
        },
        {
            "address": "EaffAeUjgxwDFpBa8XmhsZYvAezRyXjqWLVzEgeQa3HQ"  
        },
        {
            "address": "5qHMJXbpjUsKaV4ArUmKF4eLD3phX3t5L7dr2AdmoruA"  
        },
        {
            "address": "AA43KbZX79oxWUVdkJ7QXQdiG3mR6cFbPe1KKve2Heik"  
        },
        {
            "address": "N8KKWWuqbcd4V7PRBeiUfpDwRuGw1pkzK4xmYVnrVdW"  
        },
        {
            "address": "AJW8KfCdeWdoxzKuggm5crXUwbHZ9UFP1xEPbykQHBG4"  
        },
    ]

    
    result = api.insert_batch(good_addresses=good_addresses)
    
    print(f"📋 Batch ID: {result.get('batch_id', 'N/A')}")
    print(f"📊 Summary: {json.dumps(result.get('summary', {}), indent=2)}")
    
    if 'results' in result:
        print(f"✅ Good addresses processed: {len(result['results'].get('good', []))}")
        print(f"❌ Bad addresses processed: {len(result['results'].get('bad', []))}")
    
    print("\n" + "=" * 60)
    print("🎯 Batch Insert Examples Complete!")
    print("\n💡 Tips for your other applications:")
    print("   - Use the same batch format for consistency")
    print("   - Check 'validation' field for each address result") 
    print("   - Monitor 'status' field for processing progress")
    print("   - Invalid addresses are skipped, valid ones process")
    print("   - Mother address auto-fills if not provided")

# Real-world usage examples
def example_crypto_portfolio_sync():
    """Example: Sync addresses from a crypto portfolio app"""
    api = SolanaTransactionAPI()
    
    # Portfolio addresses categorized by risk assessment
    portfolio_data = {
        "good": [
            {"address": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"},  # Token program
            {"address": "11111111111111111111111111111112"}              # System program
        ],
        "bad": [
            {"address": "So11111111111111111111111111111111111111112"}   # Wrapped SOL
        ]
    }
    
    result = api.insert_batch(**portfolio_data)
    return result

def example_trading_bot_integration():
    """Example: Trading bot adding monitored addresses"""
    api = SolanaTransactionAPI()
    
    # Addresses from trading bot with custom mother addresses
    trading_addresses = {
        "good": [
            {
                "address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
                "mother_address": "11111111111111111111111111111112"         # System as parent
            }
        ]
    }
    
    result = api.insert_batch(**trading_addresses)
    print(f"🤖 Trading bot batch: {result.get('batch_id')}")
    return result

if __name__ == "__main__":
    # Run examples
    main()
    
    # print("\n" + "=" * 60)
    # print("🔗 Additional Examples:")
    # print("\n📈 Portfolio Sync:")
    # portfolio_result = example_crypto_portfolio_sync()
    # print(f"   Batch ID: {portfolio_result.get('batch_id', 'Failed')}")
    
    # print("\n🤖 Trading Bot Integration:")
    # trading_result = example_trading_bot_integration()
    # print(f"   Batch ID: {trading_result.get('batch_id', 'Failed')}")
