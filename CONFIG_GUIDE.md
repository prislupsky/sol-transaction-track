# ⚙️ Configuration Guide

## 📋 Overview

All application settings are now centralized in the `.config` file. This makes deployment, customization, and management much easier.

## 📁 Configuration File Structure

The `.config` file uses a simple INI-like format with sections:

```ini
# ========================================
# Solana Transaction Monitor Configuration
# ========================================

[SECTION_NAME]
key = value
another_key = another_value

[ANOTHER_SECTION]
# Comments start with #
setting = value
```

## 🔧 Configuration Sections

### **🔒 IP_WHITELIST Section**
Controls who can access your application:

```ini
[IP_WHITELIST]
127.0.0.1          # Local machine
localhost          # Local development
::1               # IPv6 localhost
192.168.1.100     # Specific IP
192.168.1.0/24    # Network range
```

### **⚡ QUICKNODE Section**
QuickNode API configuration:

```ini
[QUICKNODE]
endpoint = https://your-endpoint.quiknode.pro/your-token/
rate_limit = 10                    # Requests per second
timeout = 5                        # Request timeout
retry_attempts = 3                 # Retry failed requests
retry_delay = 1                    # Delay between retries
monthly_credit_limit = 10000000    # Your plan's credit limit
```

### **🔄 REFRESH_INTERVALS Section**
How often to update data (in seconds):

```ini
[REFRESH_INTERVALS]
new_address = 0          # Immediate processing for new addresses
active_address = 900     # 15 minutes for active addresses
inactive_address = 14400 # 4 hours for inactive addresses
ui_cache = 30           # UI refresh interval
background_cycle = 60   # Background worker cycle
```

### **💾 CACHE_DURATIONS Section**
How long to cache data (in seconds):

```ini
[CACHE_DURATIONS]
balance_active = 120        # 2 minutes for active address balances
balance_inactive = 14400    # 4 hours for inactive address balances
transaction_active = 600    # 10 minutes for active transactions
transaction_inactive = 86400 # 24 hours for inactive transactions
error_retry = 30           # 30 seconds before retrying errors
```

### **🎯 TRANSACTION_FILTERS Section**
Transaction filtering settings:

```ini
[TRANSACTION_FILTERS]
meaningful_amount_sol = 0.001    # Minimum SOL to consider meaningful
meaningful_lamports = 1000000    # Minimum lamports for counterpart detection
max_days_back = 90              # How far back to look for transactions
max_signatures_check = 20       # Max transaction signatures to check
```

### **🗄️ DATABASE Section**
Database configuration:

```ini
[DATABASE]
path = transaction_log.db    # Database file location
timeout = 30                # Connection timeout
```

### **🚀 APP Section**
Application server settings:

```ini
[APP]
host = 0.0.0.0      # Server host (0.0.0.0 for all interfaces)
port = 8000         # Server port
debug = true        # Debug mode (true/false)
log_level = INFO    # Logging level (DEBUG, INFO, WARNING, ERROR)
```

## 🔧 Configuration Management

### **📝 Editing Configuration**
1. **Stop the server** (if running)
2. **Edit `.config` file** with any text editor
3. **Restart the server** or use reload endpoint
4. **Verify changes** in admin panel

### **🔄 Reloading Configuration**
Without restarting the server:

```bash
# Reload all configuration
curl -X POST http://localhost:8000/api/admin/reload-config

# Reload only IP whitelist (legacy)
curl -X POST http://localhost:8000/api/admin/reload-whitelist
```

### **📊 Checking Current Configuration**
```bash
# View current API usage and settings
curl http://localhost:8000/api/admin/api-usage

# View IP whitelist status
curl http://localhost:8000/api/admin/whitelist-status
```

## 💡 Common Configuration Scenarios

### **🏠 Home Development Setup**
```ini
[IP_WHITELIST]
127.0.0.1
localhost
192.168.1.0/24    # Your home network

[QUICKNODE]
endpoint = https://your-free-endpoint.quiknode.pro/token/
rate_limit = 5    # Conservative for free plan
monthly_credit_limit = 10000000

[REFRESH_INTERVALS]
active_address = 1800     # 30 minutes (less frequent)
inactive_address = 28800  # 8 hours
```

### **🏢 Office/Production Setup**
```ini
[IP_WHITELIST]
203.0.113.0/24    # Office network
10.0.0.0/16       # Internal network
198.51.100.50     # VPN server

[QUICKNODE]
endpoint = https://your-paid-endpoint.quiknode.pro/token/
rate_limit = 15   # Higher for paid plans
monthly_credit_limit = 50000000

[REFRESH_INTERVALS]
active_address = 300      # 5 minutes (more frequent)
inactive_address = 7200   # 2 hours

[APP]
debug = false    # Production mode
log_level = WARNING
```

### **⚡ High-Performance Setup**
```ini
[QUICKNODE]
rate_limit = 20   # Maximum for enterprise plans
timeout = 3       # Faster timeout

[CACHE_DURATIONS]
balance_active = 60        # 1 minute cache
transaction_active = 300   # 5 minutes cache

[REFRESH_INTERVALS]
active_address = 300       # 5 minutes
background_cycle = 30      # Check every 30 seconds
```

## 🛡️ Security Best Practices

### **🔒 IP Whitelisting**
```ini
# ✅ Specific IPs (most secure)
[IP_WHITELIST]
203.0.113.42
198.51.100.50

# ✅ Network ranges (good for offices)
[IP_WHITELIST]
192.168.1.0/24
10.0.0.0/16

# ❌ Avoid (too permissive)
[IP_WHITELIST]
0.0.0.0/0    # Allows everyone
```

### **🔐 API Security**
- **Keep QuickNode endpoint private** - never share publicly
- **Use environment variables** for sensitive endpoints in production
- **Regular monitoring** of credit usage
- **Set conservative rate limits** to avoid overages

## 🔧 Troubleshooting

### **Configuration Errors**
```bash
# Check configuration syntax
python -c "from app.config.parser import get_config; print('Config OK')"

# View parsed configuration
python -c "from app.config.parser import get_config; import json; print(json.dumps(get_config(), indent=2))"
```

### **Common Issues**

1. **"Configuration validation failed"**
   - Check section names are correct: `[QUICKNODE]`, `[IP_WHITELIST]`, etc.
   - Ensure required keys are present
   - Check value formats (numbers, strings, booleans)

2. **"QuickNode endpoint is required"**
   - Add your QuickNode URL to `[QUICKNODE]` section
   - Format: `endpoint = https://your-endpoint.quiknode.pro/token/`

3. **IP access denied**
   - Add your IP to `[IP_WHITELIST]` section
   - Use `curl ipinfo.io/ip` to find your public IP
   - Reload whitelist: `POST /api/admin/reload-config`

---

🎯 **All configuration is now centralized in `.config` file for easy management and deployment!**
