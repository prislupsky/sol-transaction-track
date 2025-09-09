"""
Custom middleware for the application
"""

from fastapi import Request, HTTPException
from ..config.security import is_ip_allowed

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
