"""
Configuration file parser for .config file
"""

import os
from typing import Dict, Any, List

CONFIG_FILE = ".config"

def parse_config_file() -> Dict[str, Any]:
    """Parse the .config file and return structured configuration"""
    
    if not os.path.exists(CONFIG_FILE):
        raise FileNotFoundError(f"Configuration file {CONFIG_FILE} not found")
    
    config = {
        "ip_whitelist": [],
        "quicknode": {},
        "refresh_intervals": {},
        "cache_durations": {},
        "transaction_filters": {},
        "database": {},
        "app": {}
    }
    
    current_section = None
    
    try:
        with open(CONFIG_FILE, 'r') as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                
                # Skip empty lines and comments
                if not line or line.startswith('#'):
                    continue
                
                # Handle section headers
                if line.startswith('[') and line.endswith(']'):
                    section_name = line[1:-1].lower()
                    current_section = section_name
                    continue
                
                # Handle configuration values
                if current_section == 'ip_whitelist':
                    # IP addresses (one per line)
                    config["ip_whitelist"].append(line)
                
                elif '=' in line and current_section:
                    # Key-value pairs
                    key, value = line.split('=', 1)
                    key = key.strip()
                    value = value.strip()
                    
                    # Convert values to appropriate types
                    parsed_value = parse_config_value(value)
                    
                    if current_section == 'quicknode':
                        config["quicknode"][key] = parsed_value
                    elif current_section == 'refresh_intervals':
                        config["refresh_intervals"][key] = parsed_value
                    elif current_section == 'cache_durations':
                        config["cache_durations"][key] = parsed_value
                    elif current_section == 'transaction_filters':
                        config["transaction_filters"][key] = parsed_value
                    elif current_section == 'database':
                        config["database"][key] = parsed_value
                    elif current_section == 'app':
                        config["app"][key] = parsed_value
                
                elif current_section == 'ip_whitelist':
                    # Handle IP addresses without section headers
                    config["ip_whitelist"].append(line)
        
        return config
        
    except Exception as e:
        raise Exception(f"Error parsing config file at line {line_num}: {e}")

def parse_config_value(value: str) -> Any:
    """Parse configuration value to appropriate type"""
    # Remove quotes if present
    if value.startswith('"') and value.endswith('"'):
        value = value[1:-1]
    elif value.startswith("'") and value.endswith("'"):
        value = value[1:-1]
    
    # Convert to appropriate type
    if value.lower() in ('true', 'false'):
        return value.lower() == 'true'
    
    # Try to convert to number
    try:
        if '.' in value:
            return float(value)
        else:
            return int(value)
    except ValueError:
        pass
    
    # Return as string
    return value

def validate_config(config: Dict[str, Any]) -> List[str]:
    """Validate configuration and return list of errors"""
    errors = []
    
    # Validate QuickNode config
    quicknode = config.get("quicknode", {})
    if not quicknode.get("endpoint"):
        errors.append("QuickNode endpoint is required")
    
    if not isinstance(quicknode.get("rate_limit"), int) or quicknode.get("rate_limit", 0) <= 0:
        errors.append("QuickNode rate_limit must be a positive integer")
    
    # Validate refresh intervals
    refresh = config.get("refresh_intervals", {})
    required_intervals = ["new_address", "active_address", "inactive_address", "ui_cache", "background_cycle"]
    for interval in required_intervals:
        if interval not in refresh:
            errors.append(f"Missing refresh interval: {interval}")
    
    # Validate cache durations
    cache = config.get("cache_durations", {})
    required_cache = ["balance_active", "balance_inactive", "transaction_active", "transaction_inactive", "error_retry"]
    for cache_type in required_cache:
        if cache_type not in cache:
            errors.append(f"Missing cache duration: {cache_type}")
    
    # Validate transaction filters
    filters = config.get("transaction_filters", {})
    if not isinstance(filters.get("meaningful_amount_sol"), (int, float)):
        errors.append("meaningful_amount_sol must be a number")
    
    # Validate app settings
    app_config = config.get("app", {})
    if not isinstance(app_config.get("port"), int):
        errors.append("App port must be an integer")
    
    return errors

def get_config() -> Dict[str, Any]:
    """Get validated configuration"""
    config = parse_config_file()
    errors = validate_config(config)
    
    if errors:
        print("❌ Configuration errors found:")
        for error in errors:
            print(f"   • {error}")
        raise Exception(f"Configuration validation failed: {len(errors)} errors")
    
    print("✅ Configuration loaded and validated successfully")
    return config
