import hashlib
import random
import smtplib
import sqlite3
import time
from email.message import EmailMessage
import streamlit as st
import streamlit.components.v1 as components
from database import get_connection
from i18n import render_lang_selector

# 30 मिनट (1800 सेकंड) का निष्क्रियता (Idle) और टोकन समय
IDLE_TIMEOUT_SECONDS = 30 * 60
TOKEN_VERSION = "v3"

def hash_password(password):
    return hashlib.sha256(password.strip().encode("utf-8")).hexdigest()

def make_session_token(user_id, password_hash, issued_at=None):
    if issued_at is None:
        issued_at = int(time.time())
    raw = f"{TOKEN_VERSION}:{user_id}:{issued_at}:{password_hash[:16]}"
    sig = hashlib.sha256(raw.encode()).hexdigest()[:16]
    return f"{user_id}_{issued_at}_{sig}"

def get_user_from_token(token):
    if not token or token.count("_") != 2:
        return None
    try:
        parts = token.split("_")
        uid = int(parts[0])
        issued_at = int(parts[1])
        if (time.time() - issued_at) > IDLE_TIMEOUT_SECONDS:
            return None
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE user_id = ?", (uid,))
        row = cur.fetchone()
        conn.close()
        if row and make_session_token(row["user_id"], row["password_hash"], issued_at) == token:
            return dict(row)
    except Exception:
        pass
    return None

def restore_persistent_session():
    now = time.time()
    if st.session_state.get("user"):
        last_active = st.session_state.get("last_active", now)
        if (now - last_active) > IDLE_TIMEOUT_SECONDS:
            st.session_state["user"] = None
            st.session_state.pop("last_active", None)
            st.query_params.clear()
            st.warning("⏳ 30 मिनट तक निष्क्रिय रहने के कारण सुरक्षा हेतु आपको लॉगआउट कर दिया गया है। कृपया पुनः लॉगिन करें।")
            return None
        st.session_state["last_active"] = now
        return st.session_state["user"]

    token = st.query_params.get("auth", "")
    user = get_user_from_token(token)
    if user:
        st.session_state["user"] = user
        st.session_state["last_active"] = now
    elif token:
        st.query_params.clear()
    return user

def send_otp_email(to_email, otp_code):
    try:
        sender = st.secrets["SMTP_EMAIL"].strip()
        app_pass = st.secrets["SMTP_PASSWORD"].strip()
        msg = EmailMessage()
        msg["Subject"] = f"{otp_code} is your Unified GST Pro Password Reset OTP"
        msg["From"] = f"Unified GST Pro Support <{sender}>"
        msg["To"] = to_email
        msg.set_content(f"Hello,\n\nYour password reset OTP is: {otp_code}\nThis code is valid for this session only.\n\n- Unified GST Pro Support")
        with smtplib.SMTP_SSL("https://gmail.com", 465) as smtp:
            smtp.login(sender, app_pass)
            smtp.send_message(msg)
        return True, "✅ 6-digit OTP sent to your email (please also check Spam folder)."
    except Exception as e:
        return False, f"⚠️ Email error: {e}"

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
        return True, "✅ Account created! Please log in from the Login tab."
    except sqlite3.IntegrityError:
        return False, "⚠️ This email is already registered."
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
    t = render_lang_selector(location="main")
    st.markdown(f"""
        <div style="background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
                    color: white; padding: 1.5rem; border-radius: 12px; margin-bottom: 1.5rem;
                    border-left: 6px solid #38bdf8;">
            <h2 style="margin:0; color:white;">🔐 Unified E-Commerce GST Automation Pro</h2>
            <p style="margin:6px 0 0 0; color:#cbd5e1;">{t['banner_sub']}</p>
        </div>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 1.4, 1])
    with col2:
        tab_login, tab_signup = st.tabs([t["login_tab"], t["signup_tab"]])

        with tab_login:
            email = st.text_input(t["email_lbl"], key="login_email")
            password = st.text_input(t["pass_lbl"], type="password", key="login_pass")

            b_col1, b_col2 = st.columns([1.3, 1])
            with b_col1:
                if st.button(t["login_btn"], type="primary", use_container_width=True):
                    user = authenticate_user(email, password)
                    if user:
                        st.session_state["user"] = user
                        st.query_params["auth"] = make_session_token(user["user_id"], user["password_hash"])
                        st.rerun()
                    else:
                        st.error("❌ Invalid email or password.")
            with b_col2:
                if st.button(t["forgot_btn"], use_container_width=True):
                    st.session_state["show_forgot"] = not st.session_state.get("show_forgot", False)
                    if st.session_state["show_forgot"]:
                        st.session_state["scroll_trigger"] = random.randint(1, 999999)

            if st.session_state.get("show_forgot", False):
                st.divider()
                st.caption(t["otp_head"])
                f_email = st.text_input(t["email_lbl"], value=email, key="otp_email_input")

                trigger_id = st.session_state.get("scroll_trigger", 0)
                email_label_safe = t["email_lbl"].replace('"', '\\"')
                components.html(
                    f"""
                    <!-- trigger-{trigger_id} -->
                    <script>
                        (function() {{
                            let attempts = 0;
                            const timer = setInterval(function() {{
                                attempts++;
                                const doc = window.parent.document;
                                const allEmailInputs = doc.querySelectorAll('input[aria-label="{email_label_safe}"]');
                                if (allEmailInputs.length >= 2) {{
                                    // दूसरा वाला ईमेल बॉक्स Forgot Password सेक्शन का है (पहला Login का, तीसरा Signup का)
                                    const target = allEmailInputs[1];
                                    target.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
                                    target.focus();
                                    target.select();
                                    clearInterval(timer);
                                }}
                                if (attempts > 15) {{
                                    clearInterval(timer);
                                }}
                            }}, 100);
                        }})();
                    </script>
                    """,
                    height=0,
                )

                if st.button(t["send_otp"], use_container_width=True):
                    conn = get_connection()
                    cur = conn.cursor()
                    cur.execute("SELECT user_id FROM users WHERE email = ?", (f_email.strip().lower(),))
                    exists = cur.fetchone()
                    conn.close()
                    if not exists:
                        st.error("❌ This email is not registered.")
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
                    user_otp = st.text_input(t["enter_otp"], max_chars=6, key="otp_code_box")
                    new_p = st.text_input(t["new_pass"], type="password", key="otp_new_pass")
                    if st.button(t["verify_otp"], type="primary", use_container_width=True):
                        if user_otp.strip() != st.session_state["reset_otp"]:
                            st.error("❌ Incorrect OTP!")
                        elif len(new_p) < 6:
                            st.error("Password must be at least 6 characters.")
                        else:
                            update_password_by_email(st.session_state["reset_email"], new_p)
                            st.session_state["reset_otp"] = None
                            st.session_state["show_forgot"] = False
                            st.success("✅ Password updated! Please login above.")

        with tab_signup:
            with st.form("signup_form"):
                name = st.text_input(t["name_lbl"])
                reg_email = st.text_input(t["email_lbl"])
                reg_pass = st.text_input(t["create_pass"], type="password")
                plan_choice = st.selectbox(
                    t["plan_lbl"],
                    [
                        "Individual Seller (1 GSTIN Limit - Free Beta)",
                        "CA / Tax Practitioner (Up to 20 Clients/GSTINs - Free Beta)"
                    ]
                )
                if st.form_submit_button(t["create_acc"], type="primary", use_container_width=True):
                    if len(name.strip()) < 2 or "@" not in reg_email or len(reg_pass) < 6:
                        st.error("Please enter valid name, email, and 6+ char password.")
                    else:
                        ok, msg = register_user(name, reg_email, reg_pass, plan_choice)
                        if ok:
                            st.success(msg)
                        else:
                            st.error(msg)
def send_support_alert_email(ticket_id, user_name, user_email, seller_gstin, issue_type, message):
    try:
        admin_email = st.secrets["SMTP_EMAIL"].strip()
        app_pass = st.secrets["SMTP_PASSWORD"].strip()
        msg = EmailMessage()
        msg["Subject"] = f"[GST Pro Support #{ticket_id}] {issue_type} - {user_name}"
        msg["From"] = f"Unified GST Pro Alerts <{admin_email}>"
        msg["To"] = admin_email
        msg["Reply-To"] = user_email
        body = (
            f"New Support Ticket Received!\n\n"
            f"Ticket ID: #{ticket_id}\n"
            f"User: {user_name} ({user_email})\n"
            f"Active GSTIN: {seller_gstin}\n"
            f"Category: {issue_type}\n\n"
            f"Message:\n{message}\n"
        )
        msg.set_content(body)
        smtp_host = "smtp." + "gmail.com"
        with smtplib.SMTP_SSL(smtp_host, 465) as smtp:
            smtp.login(admin_email, app_pass)
            smtp.send_message(msg)
        return True, "Alert sent"
    except Exception as e:
        return False, str(e)
