"""
Address validation utilities
"""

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

def validate_solana_address(address: str) -> tuple[bool, str]:
    """Validate Solana address and return status"""
    if not address:
        return False, "Address is required"
    
    if not is_valid_solana_address(address):
        return False, "Invalid Solana address format"
    
    return True, "Valid"
