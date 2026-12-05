import sqlite3
from pathlib import Path
import streamlit as st

try:
    import psycopg2
    import psycopg2.extras
    HAS_PG = True
except ImportError:
    HAS_PG = False

DB_PATH = Path("gst_unified.db")

def _get_db_url():
    try:
        return st.secrets.get("DATABASE_URL", "").strip()
    except Exception:
        return ""

class _PgCursorWrapper:
    def __init__(self, cur):
        self._cur = cur
        self.lastrowid = None

    @property
    def description(self):
        return self._cur.description

    @property
    def arraysize(self):
        return self._cur.arraysize

    @arraysize.setter
    def arraysize(self, val):
        self._cur.arraysize = val

    def execute(self, query, params=None):
        q = query.replace("?", "%s")
        if "INSERT OR IGNORE INTO" in q.upper():
            q = q.replace("INSERT OR IGNORE INTO", "INSERT INTO").replace("insert or ignore into", "INSERT INTO")
            q = q.rstrip().rstrip(";") + " ON CONFLICT DO NOTHING"
        is_insert = q.lstrip().upper().startswith("INSERT ")
        if is_insert and "RETURNING" not in q.upper() and "ON CONFLICT" not in q.upper():
            if "support_tickets" in q.lower():
                q = q.rstrip().rstrip(";") + " RETURNING ticket_id"
        if params is not None:
            self._cur.execute(q, tuple(params) if isinstance(params, (list, tuple)) else params)
        else:
            self._cur.execute(q)
        if is_insert and "RETURNING" in q.upper():
            row = self._cur.fetchone()
            if row:
                self.lastrowid = list(row.values())[0]
        return self

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    def fetchmany(self, size=None):
        return self._cur.fetchmany(size) if size else self._cur.fetchmany()

    def close(self):
        self._cur.close()

    @property
    def rowcount(self):
        return self._cur.rowcount

class _PgConnWrapper:
    def __init__(self, conn):
        self._conn = conn

    def cursor(self):
        return _PgCursorWrapper(self._conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor))

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()

def get_connection():
    db_url = _get_db_url()
    if db_url and HAS_PG:
        conn = psycopg2.connect(db_url)
        return _PgConnWrapper(conn)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


    def commit(self):
        self._conn.commit()

    def close(self):
        self._conn.close()

def get_connection():
    db_url = _get_db_url()
    if db_url and HAS_PG:
        conn = psycopg2.connect(db_url)
        return _PgConnWrapper(conn)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn
def init_db():
    db_url = _get_db_url()
    is_pg = bool(db_url and HAS_PG)
    pk_col = "SERIAL PRIMARY KEY" if is_pg else "INTEGER PRIMARY KEY AUTOINCREMENT"

    conn = get_connection()
    cur = conn.cursor()

    cur.execute(f"""
        CREATE TABLE IF NOT EXISTS users (
            user_id {pk_col},
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            recovery_pin TEXT NOT NULL DEFAULT '1234',
            account_type TEXT NOT NULL DEFAULT 'Individual',
            max_sellers INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute(f"""
        CREATE TABLE IF NOT EXISTS sellers (
            seller_id {pk_col},
            owner_user_id INTEGER NOT NULL,
            business_name TEXT NOT NULL,
            gstin TEXT NOT NULL,
            home_state TEXT NOT NULL,
            UNIQUE(owner_user_id, gstin),
            FOREIGN KEY (owner_user_id) REFERENCES users(user_id)
        )
    """)

    cur.execute(f"""
        CREATE TABLE IF NOT EXISTS unified_orders (
            order_uid {pk_col},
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

    cur.execute(f"""
        CREATE TABLE IF NOT EXISTS support_tickets (
            ticket_id {pk_col},
            user_id INTEGER,
            user_name TEXT,
            user_email TEXT,
            seller_gstin TEXT,
            issue_type TEXT,
            message TEXT NOT NULL,
            status TEXT DEFAULT 'Open',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute(f"""
        CREATE TABLE IF NOT EXISTS error_logs (
            log_id {pk_col},
            user_email TEXT,
            context TEXT,
            error_detail TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()

def init_support_tables():
    init_db()

def add_seller(owner_user_id, max_sellers, business_name, gstin, home_state):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) AS cnt FROM sellers WHERE owner_user_id = ?", (owner_user_id,))
    row = cur.fetchone()
    count = row["cnt"] if isinstance(row, dict) else row[0]
    if count >= max_sellers:
        conn.close()
        return False, f"⚠️ आपकी प्लान सीमा ({max_sellers} GSTIN) पूरी हो चुकी है!"
    try:
        cur.execute(
            "INSERT INTO sellers (owner_user_id, business_name, gstin, home_state) VALUES (?, ?, ?, ?)",
            (owner_user_id, business_name.strip(), gstin.strip().upper(), home_state.strip())
        )
        conn.commit()
        return True, "✅ नया सेलर / क्लाइंट जुड़ गया!"
    except Exception:
        return False, "⚠️ यह GSTIN पहले से जुड़ा हुआ है।"
    finally:
        conn.close()

def reset_seller_orders(seller_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM unified_orders WHERE seller_id = ?", (seller_id,))
    conn.commit()
    conn.close()

def create_support_ticket(user_id, user_name, user_email, seller_gstin, issue_type, message):
    init_db()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO support_tickets (user_id, user_name, user_email, seller_gstin, issue_type, message)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (user_id, user_name, user_email, seller_gstin, issue_type, message.strip()))
    ticket_id = cur.lastrowid
    conn.commit()
    conn.close()
    return ticket_id

def log_app_error(user_email, context, error_detail):
    try:
        init_db()
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO error_logs (user_email, context, error_detail) VALUES (?, ?, ?)",
            (user_email, context, str(error_detail)[:1000])
        )
        conn.commit()
        conn.close()
    except Exception:
        pass
