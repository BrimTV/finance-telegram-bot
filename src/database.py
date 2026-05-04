import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "finance.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Categories table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER, -- 0 for default categories
            name TEXT NOT NULL,
            UNIQUE(user_id, name)
        )
    ''')
    
    # Transactions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            amount REAL NOT NULL,
            category_id INTEGER,
            description TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(user_id),
            FOREIGN KEY(category_id) REFERENCES categories(id)
        )
    ''')
    
    # Default categories with emojis
    defaults = [
        '🛒 Продукты', '🚕 Транспорт', '🏠 Жилье', '🎬 Развлечения', 
        '💊 Здоровье', '📱 Связь', '👕 Одежда', '🎁 Подарки', '☕️ Кафе', '🍕 Еда'
    ]
    for cat in defaults:
        cursor.execute('INSERT OR IGNORE INTO categories (user_id, name) VALUES (?, ?)', (0, cat))
        
    conn.commit()
    conn.close()

def add_user(user_id, username):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)', (user_id, username))
    conn.commit()
    conn.close()

def get_categories(user_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT id, name FROM categories WHERE user_id = 0 OR user_id = ?', (user_id,))
    cats = cursor.fetchall()
    conn.close()
    return cats

def add_category(user_id, name):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute('INSERT INTO categories (user_id, name) VALUES (?, ?)', (user_id, name))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def add_transaction(user_id, amount, category_id, description=""):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO transactions (user_id, amount, category_id, description) 
        VALUES (?, ?, ?, ?)
    ''', (user_id, amount, category_id, description))
    conn.commit()
    conn.close()

def get_stats(user_id, days=30):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        SELECT c.name, SUM(t.amount) 
        FROM transactions t
        JOIN categories c ON t.category_id = c.id
        WHERE t.user_id = ? AND t.created_at >= date('now', ?)
        GROUP BY c.name
    ''', (user_id, f'-{days} days'))
    stats = cursor.fetchall()
    conn.close()
    return stats
