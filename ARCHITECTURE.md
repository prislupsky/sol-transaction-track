# 🏗️ Professional Architecture Guide

## 📋 Overview

The Solana Transaction Monitor has been refactored from a monolithic structure into a professional, modular architecture following Python best practices.

## 🎯 Architecture Principles

### **Separation of Concerns**
- **Configuration**: Centralized settings and security
- **Models**: Data structures and database schema
- **Services**: Business logic and external integrations
- **API**: Route handling and request/response
- **Utils**: Reusable utilities and helpers

### **Dependency Flow**
```
API Layer (routes) 
    ↓
Service Layer (business logic)
    ↓  
Data Layer (database, cache)
    ↓
Utils Layer (validators, helpers)
```

## 📁 Module Structure

### **`app/config/`** - Configuration Management
- **`settings.py`**: QuickNode config, refresh intervals, cache durations
- **`security.py`**: IP whitelist management and validation

### **`app/models/`** - Data Models
- **`schemas.py`**: Pydantic models for API requests/responses
- **`database.py`**: Database schema and connection management

### **`app/services/`** - Business Logic
- **`solana_service.py`**: Solana API integration and transaction processing
- **`database_service.py`**: Database operations and queries
- **`cache_service.py`**: Caching logic and cache management
- **`background_service.py`**: Background worker for automatic updates

### **`app/api/`** - API Routes
- **`addresses.py`**: Address-related endpoints (`/api/address`, `/api/addresses/*`)
- **`admin.py`**: Admin endpoints (`/api/admin/*`)
- **`middleware.py`**: Custom middleware (IP whitelisting)

### **`app/utils/`** - Utilities
- **`validators.py`**: Solana address validation
- **`rate_limiter.py`**: QuickNode rate limiting
- **`helpers.py`**: Common helper functions

### **`app/main.py`** - Application Factory
- FastAPI app creation and configuration
- Middleware registration
- Router inclusion
- Lifespan management

## 🚀 Key Benefits

### **🔧 Maintainability**
- **Single Responsibility**: Each module has one clear purpose
- **Easy Testing**: Isolated components can be tested independently
- **Clear Dependencies**: Explicit imports show relationships
- **Code Reusability**: Services can be used across different endpoints

### **📈 Scalability**
- **Horizontal Scaling**: Services can be distributed across servers
- **Feature Addition**: New endpoints/services easy to add
- **Team Development**: Multiple developers can work on different modules
- **Performance Optimization**: Individual services can be optimized

### **🛡️ Security & Reliability**
- **Centralized Config**: All settings in one place
- **Error Isolation**: Failures in one service don't affect others
- **Logging**: Each service has focused logging
- **Testing**: Easier to write unit and integration tests

## 📊 API Endpoints

### **Address Management**
- `POST /api/address` - Insert single address (immediate)
- `POST /api/addresses/lookup` - Lookup address labels
- `GET /api/addresses` - Get paginated addresses with filters
- `PUT /api/addresses/{id}/status` - Update address status

### **Admin & Monitoring**
- `GET /api/admin/api-usage` - QuickNode usage statistics
- `GET /api/admin/whitelist-status` - IP whitelist status
- `POST /api/admin/reload-whitelist` - Reload IP configuration
- `GET /api/test-address/{address}` - Test Solana integration

## 🔄 Service Interactions

### **Address Insert Flow**
```
API Route (addresses.py) 
    ↓
Solana Service (fetch data)
    ↓
Database Service (insert/update)
    ↓
Cache Service (store with expiry)
```

### **Background Update Flow**
```
Background Service (background_service.py)
    ↓
Database Service (find expired cache)
    ↓
Solana Service (refresh data)
    ↓
Cache Service (update cache)
```

## 🎯 Development Guidelines

### **Adding New Features**
1. **New API endpoint**: Add to appropriate router in `app/api/`
2. **New business logic**: Add to relevant service in `app/services/`
3. **New data model**: Add to `app/models/schemas.py`
4. **New configuration**: Add to `app/config/settings.py`

### **Testing**
- **Unit tests**: Test individual services and utilities
- **Integration tests**: Test API endpoints end-to-end
- **Service tests**: Test service interactions
- **Performance tests**: Test rate limiting and caching

### **Deployment**
- **Development**: `python run.py`
- **Production**: Use `scripts/install_service.bat` for Windows service
- **Monitoring**: Use `scripts/monitor_api_usage.py`

## 📚 Best Practices Implemented

### **✅ Python Standards**
- **PEP 8**: Code formatting and naming conventions
- **Type hints**: Full type annotation throughout
- **Docstrings**: Comprehensive documentation
- **Error handling**: Proper exception management

### **✅ FastAPI Best Practices**
- **Dependency injection**: Services injected where needed
- **Response models**: Typed API responses
- **Request validation**: Automatic request validation
- **Middleware**: Custom middleware for cross-cutting concerns

### **✅ Database Best Practices**
- **Connection management**: Proper connection handling
- **Transaction safety**: Atomic operations
- **Error recovery**: Graceful failure handling
- **Performance**: Efficient queries and indexing

### **✅ Security Best Practices**
- **Input validation**: All inputs validated
- **IP whitelisting**: Network-level security
- **Error sanitization**: No sensitive data in errors
- **Rate limiting**: API abuse prevention

---

🎯 **The architecture is now production-ready and follows enterprise standards for maintainability, scalability, and security.**
