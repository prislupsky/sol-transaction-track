"""
Admin API endpoints
"""

import json
from fastapi import APIRouter, HTTPException
from ..models.schemas import ApiUsageResponse
from ..config.security import load_ip_whitelist, get_allowed_ips
from ..config.settings import (
    get_quicknode_config, get_refresh_intervals, get_cache_durations, 
    reload_config, CONFIG_FILE
)
from ..services.database_service import DatabaseService
from ..services.solana_service import fetch_solana_data_immediate

router = APIRouter()

@router.post("/admin/reload-config")
async def reload_configuration():
    """Reload all configuration from .config file"""
    try:
        # Reload all configuration
        config = reload_config()
        
        # Reload IP whitelist
        load_ip_whitelist()
        allowed_ips = get_allowed_ips()
        
        return {
            "message": "Configuration reloaded successfully",
            "config_sections": list(config.keys()),
            "ip_whitelist": {
                "allowed_ips": list(allowed_ips),
                "count": len(allowed_ips)
            },
            "quicknode": get_quicknode_config(),
            "refresh_intervals": get_refresh_intervals(),
            "cache_durations": get_cache_durations()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to reload configuration: {str(e)}")

@router.post("/admin/reload-whitelist")
async def reload_whitelist():
    """Reload IP whitelist from .config file (legacy endpoint)"""
    try:
        load_ip_whitelist()
        allowed_ips = get_allowed_ips()
        return {
            "message": "IP whitelist reloaded successfully",
            "allowed_ips": list(allowed_ips),
            "count": len(allowed_ips)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to reload whitelist: {str(e)}")

@router.get("/admin/whitelist-status")
async def get_whitelist_status():
    """Get current IP whitelist status"""
    allowed_ips = get_allowed_ips()
    return {
        "allowed_ips": list(allowed_ips),
        "count": len(allowed_ips),
        "config_file": CONFIG_FILE
    }

@router.get("/admin/api-usage", response_model=ApiUsageResponse)
async def get_api_usage():
    """Get QuickNode API usage statistics"""
    try:
        usage_stats = DatabaseService.get_api_usage_stats()
        
        quicknode_config = get_quicknode_config()
        refresh_intervals = get_refresh_intervals()
        cache_durations = get_cache_durations()
        
        monthly_limit = quicknode_config.get("monthly_credit_limit", 10000000)
        
        return ApiUsageResponse(
            quicknode_endpoint=quicknode_config["endpoint"][:50] + "...",
            rate_limit=quicknode_config["rate_limit"],
            total_credits_used=usage_stats["total_credits_used"],
            monthly_limit=monthly_limit,
            usage_percentage=(usage_stats["total_credits_used"] / monthly_limit) * 100,
            usage_by_activity=usage_stats["usage_by_activity"],
            cache_statistics=usage_stats["cache_statistics"],
            refresh_intervals=refresh_intervals,
            cache_durations=cache_durations
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/test-address/{address}")
async def test_address(address: str):
    """Test endpoint to verify Solana API integration"""
    try:
        balance, last_active_time, last_transaction = await fetch_solana_data_immediate(address)
        return {
            "address": address,
            "balance": balance,
            "last_active_time": last_active_time,
            "last_transaction": json.loads(last_transaction) if last_transaction else None,
            "status": "success"
        }
    except Exception as e:
        return {
            "address": address,
            "error": str(e),
            "status": "error"
        }
