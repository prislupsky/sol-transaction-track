# 🚀 Solana Transaction Monitor

A real-time web application for monitoring Solana wallet addresses with transaction tracking, balance monitoring, and advanced filtering capabilities.

## ✨ Features

- **Real-time Solana Integration** - Fetches live data using official Solana RPC API
- **Async Operations** - Non-blocking UI with background processing
- **Advanced Filtering** - Filter by time, indicator, balance, transaction type
- **Auto-refresh** - Updates every 5 seconds automatically
- **Responsive Design** - Works on desktop and mobile devices
- **Address Validation** - Client and server-side Solana address validation
- **Test Functionality** - Test addresses before adding them

## 🛠️ Setup Instructions

### 1. Install Dependencies

```bash
# Install Python packages
pip install -r requirements.txt
```

### 2. Run the Application

```bash
# Start the server
python backend.py
```

### 3. Access the Application

Open your browser and navigate to: `http://localhost:8000`

## 🔧 API Endpoints

- `GET /` - Main application interface
- `POST /api/addresses` - Add new address for monitoring
- `GET /api/addresses` - Get paginated addresses with filters
- `PUT /api/addresses/{id}/status` - Soft delete address
- `GET /api/test-address/{address}` - Test Solana address integration

## 🧪 Testing the Application

### Sample Solana Addresses for Testing

You can use these real Solana addresses to test the application:

1. **Solana Foundation Treasury**
   ```
   3FFaheyqtyAXZSYxDzsr5CVKvJuvZD1WE1VEsBtDbRqB
   ```

2. **Popular Solana Address**
   ```
   9WzDXwBbmkg8ZTbNMqUxvQRAyrZzDsGYdLVL9zYtAWWM
   ```

3. **Another Active Address**
   ```
   DCAKxn5PFNN1mBREPWGdk1RXg5aVH9rPErLfBFEi2Emb
   ```

### How to Test

1. **Test Address Feature**:
   - Enter a Solana address in the "Address" field
   - Click "Test Address" button
   - View the results in the notification

2. **Add Address**:
   - Fill in Address, Mother Address, and select G/B indicator
   - Click "Insert" button
   - Data will appear in the table after processing

3. **Use Filters**:
   - Click dropdown arrows (▼) in table headers
   - Select filter options
   - Table updates automatically

## 🏗️ Architecture

### Backend (FastAPI)
- **FastAPI** - High-performance async web framework
- **SQLite** - Local database for storing address records
- **Solana RPC API** - Official Solana blockchain API integration
- **Async Processing** - Background tasks for blockchain data fetching

### Frontend (Custom HTML/CSS/JS)
- **Vanilla JavaScript** - No external dependencies
- **Custom CSS** - Blue theme with responsive design
- **Real-time Updates** - Auto-refresh and async operations
- **Advanced UI** - Dropdown filters, pagination, notifications

## 📊 Database Schema

```sql
CREATE TABLE transaction_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    address TEXT UNIQUE NOT NULL,
    last_active_time TEXT NOT NULL,
    indicator TEXT NOT NULL,
    current_money REAL NOT NULL DEFAULT 0.0,
    status BOOLEAN NOT NULL DEFAULT TRUE,
    mother_address TEXT NOT NULL,
    last_transaction TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
```

## 🔄 API Integration

The application uses the **official Solana RPC API** at `https://api.mainnet-beta.solana.com` with these methods:

- `getBalance` - Fetch account balance in lamports
- `getSignaturesForAddress` - Get recent transaction signatures
- `getTransaction` - Get detailed transaction information

### Fallback Handling

If the Solana API is unavailable, the application provides demo data to ensure functionality continues.

## 🎯 Key Features Explained

### Insert Panel
- **Address**: Solana wallet address to monitor
- **Mother Address**: Reference/parent address
- **G/B Toggle**: Good/Bad indicator for the address
- **Insert Button**: Submits for async processing
- **Test Button**: Tests address without saving

### Display Panel
- **Auto-refresh**: Updates every 5 seconds
- **Filtering**: Dropdown filters for all columns except address/mother address
- **Search**: Real-time address search
- **Pagination**: Configurable page sizes (10/25/50/100)
- **Actions**: S, G (placeholders), D (delete/deactivate)

### Status Management
- Only shows active records (`status = true`)
- Delete button sets `status = false` (soft delete)
- Records are preserved in database but hidden from UI

## 🚦 Error Handling

- **Address Validation**: Client and server-side validation
- **API Failures**: Graceful fallback with demo data
- **Network Errors**: User-friendly error messages
- **Rate Limiting**: Handles Solana RPC rate limits

## 🔒 Security Features

- **Input Validation**: Validates Solana address format
- **SQL Injection Protection**: Uses parameterized queries
- **CORS Configuration**: Properly configured for web access
- **Error Sanitization**: Doesn't expose sensitive error details

## 📱 Responsive Design

The application is fully responsive and works on:
- Desktop computers
- Tablets
- Mobile phones
- Various screen sizes and orientations

## 🎨 UI/UX Features

- **Loading States**: Spinners and progress indicators
- **Notifications**: Success/error message system
- **Hover Effects**: Interactive button and table row effects
- **Clean Design**: Professional blue theme
- **Accessibility**: Keyboard navigation and screen reader friendly

---

## 🚀 Ready to Use!

The application is fully functional and ready for production use. Start the server and begin monitoring your Solana addresses!

For questions or issues, check the console logs for debugging information.
