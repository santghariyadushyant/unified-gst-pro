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
        CREATE TABLE IF NOT EXISTS sellers (
            seller_id INTEGER PRIMARY KEY AUTOINCREMENT,
            business_name TEXT NOT NULL,
            gstin TEXT UNIQUE NOT NULL,
            home_state TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS unified_orders (
            order_uid INTEGER PRIMARY KEY AUTOINCREMENT,
            seller_id INTEGER NOT NULL DEFAULT 1,
            filing_period TEXT NOT NULL DEFAULT '112026',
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

    cur.execute("""
        INSERT OR IGNORE INTO sellers (seller_id, business_name, gstin, home_state)
        VALUES (1, 'Demo Seller Enterprise', '09ABCDE1234F1Z5', 'Uttar Pradesh')
    """)

    conn.commit()
    conn.close()

def add_seller(business_name, gstin, home_state):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO sellers (business_name, gstin, home_state) VALUES (?, ?, ?)",
            (business_name.strip(), gstin.strip().upper(), home_state.strip())
        )
        conn.commit()
        return True, "Seller added successfully!"
    except sqlite3.IntegrityError:
        return False, "यह GSTIN पहले से रजिस्टर्ड है।"
    finally:
        conn.close()

def reset_test_data():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM unified_orders")
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database v2 initialized successfully!")
