"""
Security configuration and IP whitelist management
"""

import ipaddress
from typing import Set
from .parser import get_config

# Global whitelist set
ALLOWED_IPS: Set[str] = set()

def load_ip_whitelist():
    """Load IP whitelist from .config file"""
    global ALLOWED_IPS
    ALLOWED_IPS.clear()
    
    try:
        config = get_config()
        ip_list = config.get("ip_whitelist", ["127.0.0.1", "localhost", "::1"])
        
        for line in ip_list:
            line = line.strip()
            # Skip empty lines
            if not line:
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

def get_allowed_ips() -> Set[str]:
    """Get current allowed IPs"""
    return ALLOWED_IPS.copy()
