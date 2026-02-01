import sqlite3

def init_db():
    conn = sqlite3.connect('shop.db')
    cursor = conn.cursor()
    # Таблица пользователей
    cursor.execute('''CREATE TABLE IF NOT EXISTS users 
                      (id INTEGER PRIMARY KEY, tg_id INTEGER UNIQUE, name TEXT)''')
    # Таблица товаров
    cursor.execute('''CREATE TABLE IF NOT EXISTS products 
                      (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, price TEXT, stock INTEGER, photo_id TEXT)''')
    conn.commit()
    conn.close()

def add_user(tg_id, name):
    conn = sqlite3.connect('shop.db')
    cursor = conn.cursor()
    cursor.execute("INSERT OR IGNORE INTO users (tg_id, name) VALUES (?, ?)", (tg_id, name))
    conn.commit()
    conn.close()

def get_products():
    conn = sqlite3.connect('shop.db')
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM products")
    rows = cursor.fetchall()
    conn.close()
    return rows

def get_product_details(p_id):
    conn = sqlite3.connect('shop.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM products WHERE id = ?", (p_id,))
    row = cursor.fetchone()
    conn.close()
    return row

def delete_product(p_id):
    conn = sqlite3.connect('shop.db')
    cursor = conn.cursor()
    cursor.execute("DELETE FROM products WHERE id = ?", (p_id,))
    conn.commit()
    conn.close()

def add_product(name, price, stock, photo_id):
    conn = sqlite3.connect('shop.db')
    cursor = conn.cursor()
    cursor.execute("INSERT INTO products (name, price, stock, photo_id) VALUES (?, ?, ?, ?)", 
                   (name, price, stock, photo_id))
    conn.commit()
    conn.close()

# ВОТ ЗДЕСЬ БЫЛА ОШИБКА. Теперь отступы правильные:
def update_stock(p_id, count):
    conn = sqlite3.connect('shop.db')
    cursor = conn.cursor()
    # Прибавляем или отнимаем количество
    cursor.execute("UPDATE products SET stock = stock + ? WHERE id = ?", (count, p_id))
    conn.commit()
    conn.close()