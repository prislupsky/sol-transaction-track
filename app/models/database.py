"""
Database models and schema management
"""

import sqlite3
from datetime import datetime
from ..config.settings import DATABASE_PATH

def init_database():
    """Initialize SQLite database with required schema"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    # Create table if not exists
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transaction_log (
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
    ''')
    
    # Add new columns if they don't exist (for existing databases)
    new_columns = [
        ("last_api_fetch", "TIMESTAMP"),
        ("api_fetch_status", "TEXT DEFAULT 'pending'"),
        ("cache_expires", "TIMESTAMP"),
        ("activity_level", "TEXT DEFAULT 'unknown'"),
        ("api_credits_used", "INTEGER DEFAULT 0")
    ]
    
    for column_name, column_def in new_columns:
        try:
            cursor.execute(f"ALTER TABLE transaction_log ADD COLUMN {column_name} {column_def}")
            print(f"✅ Added column: {column_name}")
        except sqlite3.OperationalError as e:
            if "duplicate column name" in str(e).lower():
                print(f"   ℹ️  Column {column_name} already exists")
            else:
                print(f"   ❌ Error adding column {column_name}: {e}")
    
    conn.commit()
    conn.close()

class DatabaseConnection:
    """Context manager for database connections"""
    
    def __init__(self):
        self.conn = None
        self.cursor = None
    
    def __enter__(self):
        self.conn = sqlite3.connect(DATABASE_PATH)
        self.cursor = self.conn.cursor()
        return self.cursor
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.conn:
            if exc_type is None:
                self.conn.commit()
            else:
                self.conn.rollback()
            self.conn.close()
