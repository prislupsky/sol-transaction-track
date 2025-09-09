#!/usr/bin/env python3
"""
Monitor QuickNode API usage and performance
"""

import requests
import json
import time

def check_api_usage():
    """Check current QuickNode API usage"""
    try:
        response = requests.get("http://localhost:8000/api/admin/api-usage")
        
        if response.status_code == 200:
            data = response.json()
            
            print("🔍 QuickNode API Usage Monitor")
            print("=" * 50)
            
            print(f"\n📊 Credit Usage:")
            print(f"   Used: {data['total_credits_used']:,} credits")
            print(f"   Limit: {data['monthly_limit']:,} credits/month")
            print(f"   Usage: {data['usage_percentage']:.2f}%")
            
            remaining = data['monthly_limit'] - data['total_credits_used']
            print(f"   Remaining: {remaining:,} credits")
            
            print(f"\n⚙️  Configuration:")
            print(f"   Endpoint: {data['quicknode_endpoint']}")
            print(f"   Rate Limit: {data['rate_limit']} req/sec")
            
            print(f"\n📈 Usage by Activity Level:")
            for usage in data['usage_by_activity']:
                print(f"   {usage['activity_level'].title()}: {usage['address_count']} addresses, "
                      f"{usage['credits_used']} credits, "
                      f"{usage['avg_credits_per_address']:.1f} avg/addr")
            
            print(f"\n💾 Cache Statistics:")
            for cache_stat in data['cache_statistics']:
                print(f"   {cache_stat['status'].title()}: {cache_stat['count']} addresses")
            
            print(f"\n⏰ Refresh Intervals:")
            intervals = data['refresh_intervals']
            print(f"   New Address: {intervals['new_address']}s (immediate)")
            print(f"   Active Address: {intervals['active_address']}s ({intervals['active_address']//60} min)")
            print(f"   Inactive Address: {intervals['inactive_address']}s ({intervals['inactive_address']//3600} hours)")
            print(f"   UI Cache: {intervals['ui_cache']}s")
            
            # Calculate daily usage projection
            if data['total_credits_used'] > 0:
                addresses_count = sum(usage['address_count'] for usage in data['usage_by_activity'])
                if addresses_count > 0:
                    avg_credits_per_addr = data['total_credits_used'] / addresses_count
                    daily_projection = addresses_count * avg_credits_per_addr * (86400 / 3600)  # Rough estimate
                    monthly_projection = daily_projection * 30
                    
                    print(f"\n📊 Projections:")
                    print(f"   Daily Usage: ~{daily_projection:,.0f} credits")
                    print(f"   Monthly Projection: ~{monthly_projection:,.0f} credits ({(monthly_projection/10000000)*100:.1f}%)")
            
            return data
        else:
            print(f"❌ API Error: {response.status_code}")
            print(f"Response: {response.text}")
            return None
            
    except requests.exceptions.ConnectionError:
        print("❌ Connection Error: Make sure the server is running")
        return None
    except Exception as e:
        print(f"❌ Error: {e}")
        return None

def test_address_with_monitoring(address):
    """Test an address and show the caching behavior"""
    print(f"\n🧪 Testing Address: {address}")
    print("-" * 40)
    
    try:
        # First call - should fetch from API
        start_time = time.time()
        response1 = requests.get(f"http://localhost:8000/api/test-address/{address}")
        duration1 = time.time() - start_time
        
        if response1.status_code == 200:
            data1 = response1.json()
            print(f"✅ First call: {duration1:.2f}s - {data1.get('status', 'unknown')}")
            
            # Second call - should use cache
            time.sleep(1)
            start_time = time.time()
            response2 = requests.get(f"http://localhost:8000/api/test-address/{address}")
            duration2 = time.time() - start_time
            
            if response2.status_code == 200:
                data2 = response2.json()
                print(f"✅ Second call: {duration2:.2f}s - {data2.get('status', 'unknown')}")
                
                if duration2 < duration1 * 0.5:
                    print("   💾 Cache hit detected (faster response)")
                else:
                    print("   🔄 Fresh API call (similar response time)")
            else:
                print(f"   ❌ Second call failed: {response2.status_code}")
        else:
            print(f"❌ First call failed: {response1.status_code}")
            
    except Exception as e:
        print(f"❌ Test error: {e}")

if __name__ == "__main__":
    print("🚀 Solana Transaction Monitor - API Usage Monitor")
    
    # Check overall usage
    usage_data = check_api_usage()
    
    if usage_data:
        # Test caching with the problematic address
        problem_address = "AJW8KfCdeWdoxzKuggm5crXUwbHZ9UFP1xEPbykQHBG4"
        test_address_with_monitoring(problem_address)
        
        # Show updated usage after test
        print("\n" + "=" * 50)
        print("📊 Updated Usage After Test:")
        updated_usage = check_api_usage()
        
        if updated_usage:
            credit_increase = updated_usage['total_credits_used'] - usage_data['total_credits_used']
            print(f"\n💳 Credits used in this test: {credit_increase}")
    
    print("\n🎯 Monitor complete!")
    print("\n💡 Tips:")
    print("   - Check this regularly to monitor credit usage")
    print("   - Cache hits should be common for repeated requests")
    print("   - Background worker keeps data fresh automatically")
