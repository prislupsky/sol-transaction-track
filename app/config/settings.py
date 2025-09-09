"""
Application configuration and settings
Loads all configuration from .config file
"""

from typing import Dict, Any
from .parser import get_config

# Load configuration from .config file
_config = None

def load_config():
    """Load configuration from .config file"""
    global _config
    if _config is None:
        _config = get_config()
    return _config

def get_database_config() -> Dict[str, Any]:
    """Get database configuration"""
    config = load_config()
    return config.get("database", {"path": "transaction_log.db", "timeout": 30})

def get_quicknode_config() -> Dict[str, Any]:
    """Get QuickNode API configuration"""
    config = load_config()
    return config.get("quicknode", {
        "endpoint": "",
        "rate_limit": 10,
        "timeout": 5,
        "retry_attempts": 3,
        "retry_delay": 1,
        "monthly_credit_limit": 10000000
    })

def get_refresh_intervals() -> Dict[str, int]:
    """Get refresh interval configuration"""
    config = load_config()
    return config.get("refresh_intervals", {
        "new_address": 0,
        "active_address": 900,
        "inactive_address": 14400,
        "ui_cache": 30,
        "background_cycle": 60
    })

def get_cache_durations() -> Dict[str, int]:
    """Get cache duration configuration"""
    config = load_config()
    return config.get("cache_durations", {
        "balance_active": 120,
        "balance_inactive": 14400,
        "transaction_active": 600,
        "transaction_inactive": 86400,
        "error_retry": 30
    })

def get_transaction_filters() -> Dict[str, Any]:
    """Get transaction filtering configuration"""
    config = load_config()
    return config.get("transaction_filters", {
        "meaningful_amount_sol": 0.001,
        "meaningful_lamports": 1000000,
        "max_days_back": 90,
        "max_signatures_check": 20
    })

def get_app_config() -> Dict[str, Any]:
    """Get application configuration"""
    config = load_config()
    return config.get("app", {
        "host": "0.0.0.0",
        "port": 8000,
        "debug": True,
        "log_level": "INFO"
    })

def get_ip_whitelist() -> list:
    """Get IP whitelist from configuration"""
    config = load_config()
    return config.get("ip_whitelist", ["127.0.0.1", "localhost", "::1"])

def reload_config():
    """Reload configuration from file"""
    global _config
    _config = None
    return load_config()

# Legacy compatibility - expose commonly used configs
DATABASE_PATH = get_database_config()["path"]
CONFIG_FILE = ".config"
QUICKNODE_CONFIG = get_quicknode_config()
REFRESH_INTERVALS = get_refresh_intervals()
CACHE_DURATIONS = get_cache_durations()
TRANSACTION_FILTERS = get_transaction_filters()
