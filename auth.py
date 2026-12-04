# NOTE FOR COMMERCIAL LAUNCH:
# To switch OTP sender from Gmail to your custom domain email (e.g., support@yourdomain.in),
# DO NOT edit this code—simply update SMTP_EMAIL, SMTP_PASSWORD & SMTP_HOST in Streamlit Secrets!

import hashlib
import random
import smtplib
import sqlite3
from email.message import EmailMessage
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

def send_otp_email(to_email, otp_code):
    try:
        sender = st.secrets["SMTP_EMAIL"]
        app_pass = st.secrets["SMTP_PASSWORD"]
        msg = EmailMessage()
        msg["Subject"] = f"{otp_code} is your Unified GST Pro Password Reset OTP"
        msg["From"] = f"Unified GST Pro Support <{sender}>"
        msg["To"] = to_email
        msg.set_content(f"नमस्ते,\n\nआपका पासवर्ड रीसेट OTP है: {otp_code}\nयह कोड केवल इस सत्र के लिए मान्य है।\n\n- Unified GST Pro Support")
        with smtplib.SMTP_SSL("://gmail.com", 465) as smtp:
            smtp.login(sender, app_pass)
            smtp.send_message(msg)
        return True, "✅ 6-अंकों का OTP आपके ईमेल पर भेज दिया गया है (Spam फोल्डर भी देखें)।"
    except Exception as e:
        return False, f"⚠️ ईमेल भेजने में समस्या: {e}"

def register_user(full_name, email, password, account_type):
    max_sellers = 20 if "CA" in account_type else 1
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO users (full_name, email, password_hash, recovery_pin, account_type, max_sellers) VALUES (?, ?, ?, '0000', ?, ?)",
            (full_name.strip(), email.strip().lower(), hash_password(password), account_type, max_sellers)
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

def update_password_by_email(email, new_password):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE users SET password_hash = ? WHERE email = ?", (hash_password(new_password), email.strip().lower()))
    conn.commit()
    conn.close()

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
        tab_login, tab_signup = st.tabs(["🔑 Login (लॉगिन)", "📝 New Registration (नया अकाउंट)"])

        with tab_login:
            email = st.text_input("Email Address", key="login_email")
            password = st.text_input("Password", type="password", key="login_pass")

            b_col1, b_col2 = st.columns([1.3, 1])
            with b_col1:
                if st.button("🚀 Login", type="primary", use_container_width=True):
                    user = authenticate_user(email, password)
                    if user:
                        st.session_state["user"] = user
                        st.query_params["auth"] = make_session_token(user["user_id"], user["password_hash"])
                        st.rerun()
                    else:
                        st.error("❌ ईमेल या पासवर्ड गलत है।")
            with b_col2:
                if st.button("🔄 Forgot Password?", use_container_width=True):
                    st.session_state["show_forgot"] = not st.session_state.get("show_forgot", False)

            if st.session_state.get("show_forgot", False):
                st.divider()
                st.caption("🔐 Reset Password via 6-Digit Email OTP")
                f_email = st.text_input("Registered Email Address", value=email, key="otp_email_input")
                if st.button("📩 Send 6-Digit OTP", use_container_width=True):
                    conn = get_connection()
                    cur = conn.cursor()
                    cur.execute("SELECT user_id FROM users WHERE email = ?", (f_email.strip().lower(),))
                    exists = cur.fetchone()
                    conn.close()
                    if not exists:
                        st.error("❌ यह ईमेल रजिस्टर्ड नहीं है।")
                    else:
                        otp = str(random.randint(100000, 999999))
                        ok, msg = send_otp_email(f_email.strip(), otp)
                        if ok:
                            st.session_state["reset_otp"] = otp
                            st.session_state["reset_email"] = f_email.strip().lower()
                            st.success(msg)
                        else:
                            st.error(msg)

                if st.session_state.get("reset_otp"):
                    user_otp = st.text_input("Enter 6-Digit OTP", max_chars=6, key="otp_code_box")
                    new_p = st.text_input("New Password (min 6 chars)", type="password", key="otp_new_pass")
                    if st.button("✅ Verify OTP & Update Password", type="primary", use_container_width=True):
                        if user_otp.strip() != st.session_state["reset_otp"]:
                            st.error("❌ गलत OTP! ईमेल में आया कोड डालें।")
                        elif len(new_p) < 6:
                            st.error("नया पासवर्ड कम से कम 6 अक्षरों का होना चाहिए।")
                        else:
                            update_password_by_email(st.session_state["reset_email"], new_p)
                            st.session_state["reset_otp"] = None
                            st.session_state["show_forgot"] = False
                            st.success("✅ पासवर्ड अपडेट हो गया! अब ऊपर से Login करें।")

        with tab_signup:
            with st.form("signup_form"):
                name = st.text_input("Your Full Name / Firm Name")
                reg_email = st.text_input("Email Address")
                reg_pass = st.text_input("Create Password (min 6 chars)", type="password")
                plan_choice = st.selectbox(
                    "Select Account Type",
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
