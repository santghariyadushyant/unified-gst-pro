import hashlib
import sqlite3
import streamlit as st
from database import get_connection

def hash_password(password):
    return hashlib.sha256(password.strip().encode("utf-8")).hexdigest()

def register_user(full_name, email, password, account_type):
    max_sellers = 20 if "CA" in account_type else 1
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO users (full_name, email, password_hash, account_type, max_sellers) VALUES (?, ?, ?, ?, ?)",
            (full_name.strip(), email.strip().lower(), hash_password(password), account_type, max_sellers)
        )
        conn.commit()
        return True, "✅ अकाउंट बन गया! अब Login टैब से लॉगिन करें।"
    except sqlite3.IntegrityError:
        return False, "⚠️ यह ईमेल पहले से रजिस्टर्ड है। कृपया Login करें।"
    finally:
        conn.close()

def authenticate_user(email, password):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM users WHERE email = ? AND password_hash = ?",
        (email.strip().lower(), hash_password(password))
    )
    user = cur.fetchone()
    conn.close()
    return dict(user) if user else None

def render_auth_screen():
    st.markdown("""
        <div style="background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
                    color: white; padding: 1.5rem; border-radius: 12px; margin-bottom: 1.5rem;
                    border-left: 6px solid #38bdf8;">
            <h2 style="margin:0; color:white;">🔐 Unified E-Commerce GST Automation Pro</h2>
            <p style="margin:6px 0 0 0; color:#cbd5e1;">
                100% Private Workspace • Flipkart • Amazon • Shopify • Meesho -> GSTR-1 JSON
            </p>
        </div>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 1.4, 1])
    with col2:
        tab_login, tab_signup = st.tabs(["🔑 Login (लॉगिन करें)", "📝 New Registration (नया अकाउंट)"])

        with tab_login:
            with st.form("login_form"):
                email = st.text_input("Email Address")
                password = st.text_input("Password", type="password")
                if st.form_submit_button("🚀 Login to Dashboard", type="primary", use_container_width=True):
                    user = authenticate_user(email, password)
                    if user:
                        st.session_state["user"] = user
                        st.rerun()
                    else:
                        st.error("❌ ईमेल या पासवर्ड गलत है।")

        with tab_signup:
            with st.form("signup_form"):
                name = st.text_input("Your Full Name / Firm Name")
                reg_email = st.text_input("Email Address")
                reg_pass = st.text_input("Create Password (min 6 chars)", type="password")
                plan_choice = st.selectbox(
                    "Select Account Type (प्लान चुनें)",
                    [
                        "Individual Seller (1 GSTIN Limit - Free Beta)",
                        "CA / Tax Practitioner (Up to 20 Clients/GSTINs - Free Beta)"
                    ]
                )
                if st.form_submit_button("✅ Create Free Account", type="primary", use_container_width=True):
                    if len(name.strip()) < 2 or "@" not in reg_email or len(reg_pass) < 6:
                        st.error("कृपया सही नाम, ईमेल और कम से कम 6 अक्षरों का पासवर्ड डालें।")
                    else:
                        ok, msg = register_user(name, reg_email, reg_pass, plan_choice)
                        if ok:
                            st.success(msg)
                        else:
                            st.error(msg)
