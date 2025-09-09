#!/usr/bin/env python3
"""
Application entry point
Professional Solana Transaction Monitor
"""

import uvicorn
from app.main import app
from app.config.settings import get_app_config, get_quicknode_config

if __name__ == "__main__":
    # Load configuration
    app_config = get_app_config()
    quicknode_config = get_quicknode_config()
    
    print("🚀 Starting Solana Transaction Monitor")
    print("=" * 50)
    print(f"🌐 Web Interface: http://localhost:{app_config['port']}")
    print(f"📊 Admin Panel: http://localhost:{app_config['port']}/api/admin/api-usage")
    print("🛡️  Security: IP Whitelisting Active")
    print("⚡ API: QuickNode Integration")
    print(f"🔗 Endpoint: {quicknode_config['endpoint'][:50]}...")
    print(f"⚡ Rate Limit: {quicknode_config['rate_limit']} req/sec")
    print("📁 Config: All settings loaded from .config file")
    print("=" * 50)
    
    uvicorn.run(
        "app.main:app",
        host=app_config["host"],
        port=app_config["port"],
        reload=app_config["debug"],
        log_level=app_config["log_level"].lower()
    )
