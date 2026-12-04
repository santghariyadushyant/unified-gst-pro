import sqlite3
from pathlib import Path

DB_PATH = Path("gst_unified.db")

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            recovery_pin TEXT NOT NULL DEFAULT '1234',
            account_type TEXT NOT NULL DEFAULT 'Individual',
            max_sellers INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Ensure recovery_pin column exists if DB was created earlier
    try:
        cur.execute("ALTER TABLE users ADD COLUMN recovery_pin TEXT NOT NULL DEFAULT '1234'")
    except sqlite3.OperationalError:
        pass

    cur.execute("""
        CREATE TABLE IF NOT EXISTS sellers (
            seller_id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_user_id INTEGER NOT NULL,
            business_name TEXT NOT NULL,
            gstin TEXT NOT NULL,
            home_state TEXT NOT NULL,
            UNIQUE(owner_user_id, gstin),
            FOREIGN KEY (owner_user_id) REFERENCES users(user_id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS unified_orders (
            order_uid INTEGER PRIMARY KEY AUTOINCREMENT,
            seller_id INTEGER NOT NULL,
            filing_period TEXT NOT NULL DEFAULT '102026',
            platform TEXT NOT NULL,
            order_id TEXT NOT NULL,
            invoice_date TEXT,
            transaction_type TEXT NOT NULL,
            buyer_gstin TEXT,
            place_of_supply TEXT,
            hsn_code TEXT DEFAULT '9999',
            taxable_value REAL DEFAULT 0,
            igst REAL DEFAULT 0,
            cgst REAL DEFAULT 0,
            sgst REAL DEFAULT 0,
            UNIQUE(seller_id, filing_period, platform, order_id, transaction_type)
        )
    """)

    conn.commit()
    conn.close()

def add_seller(owner_user_id, max_sellers, business_name, gstin, home_state):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM sellers WHERE owner_user_id = ?", (owner_user_id,))
    if cur.fetchone()[0] >= max_sellers:
        conn.close()
        return False, f"⚠️ आपकी प्लान सीमा ({max_sellers} GSTIN) पूरी हो चुकी है!"
    try:
        cur.execute(
            "INSERT INTO sellers (owner_user_id, business_name, gstin, home_state) VALUES (?, ?, ?, ?)",
            (owner_user_id, business_name.strip(), gstin.strip().upper(), home_state.strip())
        )
        conn.commit()
        return True, "✅ नया सेलर / क्लाइंट जुड़ गया!"
    except sqlite3.IntegrityError:
        return False, "⚠️ यह GSTIN पहले से जुड़ा हुआ है।"
    finally:
        conn.close()

def reset_seller_orders(seller_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM unified_orders WHERE seller_id = ?", (seller_id,))
    conn.commit()
    conn.close()
