import smtplib
import socket
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import streamlit as st

def send_otp_email(recipient_email: str, otp_code: str) -> tuple[bool, str]:
    try:
        # Streamlit Secrets से सुरक्षित रूप से डेटा निकालें (.strip() अतिरिक्त स्पेस हटाता है)
        smtp_server = st.secrets.get("SMTP_SERVER", "://gmail.com").strip()
        smtp_port = int(st.secrets.get("SMTP_PORT", 587))
        sender_email = st.secrets.get("SENDER_EMAIL", "").strip()
        sender_password = st.secrets.get("SENDER_PASSWORD", "").strip()

        if not sender_email or not sender_password:
            return False, "SMTP credentials (SENDER_EMAIL / SENDER_PASSWORD) missing in secrets."

        # ईमेल मैसेज तैयार करें
        msg = MIMEMultipart()
        msg["From"] = sender_email
        msg["To"] = recipient_email.strip()
        msg["Subject"] = "Unified GST Pro - Your Login OTP"

        body = f"Your OTP for Unified E-Commerce GST Automation Pro is: {otp_code}\n\nThis OTP is valid for 10 minutes."
        msg.attach(MIMEText(body, "plain"))

        # सर्वर से कनेक्ट करें और ईमेल भेजें
        with smtplib.SMTP(smtp_server, smtp_port, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(sender_email, sender_password)
            server.send_message(msg)

        return True, "OTP sent successfully."

    except socket.gaierror:
        return False, f"DNS/Hostname Error: '{smtp_server}' नहीं मिल रहा है। कृपया SMTP_SERVER की स्पेलिंग जांचें।"
    except smtplib.SMTPAuthenticationError:
        return False, "Authentication Error: Gmail App Password गलत है।"
    except Exception as e:
        return False, f"Email Error: {str(e)}"
