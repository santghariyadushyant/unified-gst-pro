import hashlib
import sqlite3
import streamlit as st
from database import get_connection

def hash_password(password):
    return hashlib.sha256(password.strip().encode("utf-8")).hexdigest()

def make_session_token(user_id, password_hash):
    raw = f"{user_id}:{password_hash[:16]}"
    return f"{user_id}_{hashlib.sha256(raw.encode()).hexdigest()[:16]}"

def get_user_from_token(token):
    if not token or "_" not in token:
        return None
    try:
        uid = int(token.split("_")[0])
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE user_id = ?", (uid,))
        row = cur.fetchone()
        conn.close()
        if row and make_session_token(row["user_id"], row["password_hash"]) == token:
            return dict(row)
    except Exception:
        pass
    return None

def restore_persistent_session():
    if st.session_state.get("user"):
        return st.session_state["user"]
    token = st.query_params.get("auth", "")
    user = get_user_from_token(token)
    if user:
        st.session_state["user"] = user
    return user

def register_user(full_name, email, password, recovery_pin, account_type):
    max_sellers = 20 if "CA" in account_type else 1
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO users (full_name, email, password_hash, recovery_pin, account_type, max_sellers) VALUES (?, ?, ?, ?, ?, ?)",
            (full_name.strip(), email.strip().lower(), hash_password(password), recovery_pin.strip(), account_type, max_sellers)
        )
        conn.commit()
        return True, "✅ अकाउंट बन गया! अब Login टैब से लॉगिन करें।"
    except sqlite3.IntegrityError:
        return False, "⚠️ यह ईमेल पहले से रजिस्टर्ड है।"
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

def reset_user_password(email, recovery_pin, new_password):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT user_id FROM users WHERE email = ? AND recovery_pin = ?",
        (email.strip().lower(), recovery_pin.strip())
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        return False, "❌ ईमेल या 4-अंकों का Recovery PIN मेल नहीं खाया।"
    cur.execute(
        "UPDATE users SET password_hash = ? WHERE user_id = ?",
        (hash_password(new_password), row["user_id"])
    )
    conn.commit()
    conn.close()
    return True, "✅ पासवर्ड सफलतापूर्वक बदल गया! अब नए पासवर्ड से Login करें।"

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

    col1, col2, col3 = st.columns([1, 1.5, 1])
    with col2:
        tab_login, tab_signup, tab_forgot = st.tabs([
            "🔑 Login",
            "📝 New Registration",
            "🔄 Forgot Password"
        ])

        with tab_login:
            with st.form("login_form"):
                email = st.text_input("Email Address")
                password = st.text_input("Password", type="password")
                if st.form_submit_button("🚀 Login to Dashboard", type="primary", use_container_width=True):
                    user = authenticate_user(email, password)
                    if user:
                        st.session_state["user"] = user
                        st.query_params["auth"] = make_session_token(user["user_id"], user["password_hash"])
                        st.rerun()
                    else:
                        st.error("❌ ईमेल या पासवर्ड गलत है।")

        with tab_signup:
            with st.form("signup_form"):
                name = st.text_input("Your Full Name / Firm Name")
                reg_email = st.text_input("Email Address")
                reg_pass = st.text_input("Create Password (min 6 chars)", type="password")
                reg_pin = st.text_input("4-Digit Recovery PIN (पासवर्ड रीसेट के लिए)", max_chars=4, placeholder="e.g. 4589")
                plan_choice = st.selectbox(
                    "Select Account Type",
                    [
                        "Individual Seller (1 GSTIN Limit - Free Beta)",
                        "CA / Tax Practitioner (Up to 20 Clients/GSTINs - Free Beta)"
                    ]
                )
                if st.form_submit_button("✅ Create Free Account", type="primary", use_container_width=True):
                    if len(name.strip()) < 2 or "@" not in reg_email or len(reg_pass) < 6 or len(reg_pin.strip()) != 4 or not reg_pin.isdigit():
                        st.error("कृपया सही नाम, ईमेल, 6+ अक्षरों का पासवर्ड और 4-अंकों का नंबर PIN डालें।")
                    else:
                        ok, msg = register_user(name, reg_email, reg_pass, reg_pin, plan_choice)
                        if ok:
                            st.success(msg)
                        else:
                            st.error(msg)

        with tab_forgot:
            with st.form("forgot_form"):
                f_email = st.text_input("Registered Email Address")
                f_pin = st.text_input("Your 4-Digit Recovery PIN", max_chars=4)
                f_new_pass = st.text_input("New Password (min 6 chars)", type="password")
                if st.form_submit_button("🔑 Reset Password", use_container_width=True):
                    if len(f_new_pass) < 6:
                        st.error("नया पासवर्ड कम से कम 6 अक्षरों का होना चाहिए।")
                    else:
                        ok, msg = reset_user_password(f_email, f_pin, f_new_pass)
                        if ok:
                            st.success(msg)
                        else:
                            st.error(msg)
