# 🚀 Solana Transaction Monitor

A secure web application for monitoring Solana cryptocurrency addresses with real-time data fetching and IP whitelisting protection.

## ✨ Features

- **Real-time Monitoring**: Track Solana address balances and transactions
- **Secure Access**: IP whitelisting for controlled access
- **Modern UI**: Responsive web interface with filtering and pagination
- **Click-to-Copy**: Easy address copying functionality
- **Auto-refresh**: Automatic data updates every 5 seconds
- **Transaction Details**: View last transaction information
- **Multiple Filters**: Filter by indicator, balance, transaction type, and date

## 🛡️ Security

- **IP Whitelisting**: Only authorized IP addresses can access the application
- **Configuration File**: Simple `.config` file for managing allowed IPs
- **Real-time Blocking**: Unauthorized access attempts are blocked and logged

## 📋 Requirements

- Python 3.7+
- FastAPI
- Uvicorn
- aiohttp
- SQLite (included with Python)

## 🚀 Quick Start

1. **Clone or download the project**
2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
3. **Configure IP whitelist** (edit `.config`):
   ```
   127.0.0.1
   localhost
   # Add your IP addresses here
   ```
4. **Run the server**:
   ```bash
   python run.py
   ```
5. **Open your browser**: `http://localhost:8000`

## 🔧 Configuration

### IP Whitelist (`.config`)

Add allowed IP addresses one per line:

```
# Local development
127.0.0.1
localhost
::1

# Specific IPs
192.168.1.100
10.0.0.50

# Network ranges (CIDR)
192.168.1.0/24
10.0.0.0/8
```

## 📊 Usage

### Adding Addresses

1. Enter Solana address in the input field
2. Enter mother address for reference
3. Select Good/Bad indicator
4. Click "Insert" to add to monitoring

### Monitoring Features

- **Auto-refresh**: Data updates every 5 seconds
- **Filtering**: Use dropdown filters to narrow results
- **Search**: Search by address
- **Pagination**: Navigate through multiple records
- **Actions**: Open in SolScan, GmGn, or delete records

### Click-to-Copy

- Click any address in the table to copy it to clipboard
- Notification confirms successful copy

## 🔒 Admin Endpoints

- **Check whitelist**: `GET /api/admin/whitelist-status`
- **Reload whitelist**: `POST /api/admin/reload-whitelist`

## 📁 Project Structure

```
transaction_log/
├── app/                          # Main application package
│   ├── config/                   # Configuration management
│   │   ├── settings.py           # App settings and QuickNode config
│   │   └── security.py           # IP whitelist management
│   ├── models/                   # Data models
│   │   ├── database.py           # Database schema and connections
│   │   └── schemas.py            # Pydantic request/response models
│   ├── services/                 # Business logic services
│   │   ├── solana_service.py     # Solana API integration
│   │   ├── database_service.py   # Database operations
│   │   ├── cache_service.py      # Caching logic
│   │   └── background_service.py # Background worker
│   ├── api/                      # API routes
│   │   ├── addresses.py          # Address endpoints
│   │   ├── admin.py              # Admin endpoints
│   │   └── middleware.py         # Custom middleware
│   ├── utils/                    # Utility functions
│   │   ├── validators.py         # Address validation
│   │   ├── rate_limiter.py       # Rate limiting logic
│   │   └── helpers.py            # Common helpers
│   └── main.py                   # FastAPI app initialization
├── static/                       # Frontend files
│   ├── index.html                # Main UI
│   ├── css/styles.css            # Styling
│   └── js/app.js                 # Frontend logic
├── scripts/                      # Utility scripts
│   ├── batch_insert_example.py   # API usage examples
│   ├── monitor_api_usage.py      # Usage monitoring
│   └── service management scripts
├── .config                       # IP whitelist configuration
├── transaction_log.db            # SQLite database
├── requirements.txt              # Python dependencies
├── run.py                        # Application entry point
└── README.md                     # Documentation
```

## 🛠️ Development

### Database Schema

The application uses SQLite with the following schema:

```sql
CREATE TABLE transaction_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    address TEXT NOT NULL,
    last_active_time TEXT,
    indicator TEXT,
    current_money REAL,
    status BOOLEAN DEFAULT 1,
    mother_address TEXT,
    last_transaction TEXT
);
```

### API Endpoints

- `GET /` - Main web interface
- `GET /api/addresses` - Get paginated address list
- `POST /api/addresses` - Add new address
- `PUT /api/addresses/{id}/status` - Update address status
- `GET /api/test-address/{address}` - Test Solana API integration

## 🌐 Solana Integration

The application fetches real-time data from Solana's mainnet RPC:
- Balance information
- Last transaction details
- Transaction history
- Address validation

## 🚨 Security Notes

1. **Default Security**: Only localhost access allowed by default
2. **Production Setup**: Add your production IPs to `.config`
3. **Monitoring**: Check server logs for blocked access attempts
4. **Regular Updates**: Keep IP whitelist current

## 🔧 Troubleshooting

### Access Denied (403)
- Check your IP: `curl ipinfo.io/ip`
- Add your IP to `.config`
- Reload whitelist: `POST /api/admin/reload-whitelist`

### Database Issues
- Database is created automatically on first run
- Located at `transaction_log.db`
- Use SQLite browser to inspect data

### API Issues
- Check Solana RPC connectivity
- Verify address format (base58)
- Monitor server logs for errors

## 📝 License

This project is for educational and personal use.

---

🔗 **Solana Mainnet RPC**: `https://api.mainnet-beta.solana.com`
🔍 **SolScan**: `https://solscan.io`
📊 **GmGn**: `https://gmgn.ai`
