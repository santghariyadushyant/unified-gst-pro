import streamlit as st

TEXTS = {
    "English": {
        "banner_sub": "100% Private Workspace • Flipkart • Amazon • Shopify • Meesho -> GSTR-1 JSON",
        "login_tab": "🔑 Login",
        "signup_tab": "📝 New Registration",
        "email_lbl": "Email Address",
        "pass_lbl": "Password",
        "login_btn": "🚀 Login",
        "forgot_btn": "🔄 Forgot Password?",
        "otp_head": "🔐 Reset Password via 6-Digit Email OTP",
        "send_otp": "📩 Send 6-Digit OTP",
        "enter_otp": "Enter 6-Digit OTP",
        "new_pass": "New Password (min 6 chars)",
        "verify_otp": "✅ Verify OTP & Update Password",
        "name_lbl": "Your Full Name / Firm Name",
        "create_pass": "Create Password (min 6 chars)",
        "plan_lbl": "Select Account Type",
        "create_acc": "✅ Create Free Account",
        "logout_btn": "🚪 Logout",
        "sec1_head": "1. Taxpayer & Period",
        "add_seller": "➕ Add New Seller / Client",
        "empty_seller": "👈 To get started, add your firm name and 15-digit GSTIN under **'➕ Add New Seller / Client'** on the left.",
        "sec2_head": "2. Upload Marketplace Reports",
        "process_btn": "🚀 Process & Merge Uploads",
        "no_file_warn": "Please select at least one file to upload.",
        "sec3_head": "3. Workspace Controls",
        "reset_btn": "🗑️ Clear Seller Orders (Reset)",
        "empty_orders": "No records found for this seller and period. Upload marketplace reports from the left sidebar.",
        "rec_mode_lbl": "Choose Reconciliation Method:",
        "rec_manual": "✍️ Enter Portal Summary Amounts Manually",
        "rec_json": "📂 Upload Existing GST Portal JSON File",
        "rec_match": "🎉 Perfect Match! Your prepared file matches the GST Portal figures 100%.",
        "rec_mismatch": "⚠️ Mismatch Detected! Please review the difference column above."
    },
    "हिंदी": {
        "banner_sub": "100% सुरक्षित निजी वर्कस्पेस • Flipkart • Amazon • Shopify • Meesho -> GSTR-1 JSON",
        "login_tab": "🔑 लॉगिन (Login)",
        "signup_tab": "📝 नया रजिस्ट्रेशन (Sign Up)",
        "email_lbl": "ईमेल पता (Email Address)",
        "pass_lbl": "पासवर्ड (Password)",
        "login_btn": "🚀 लॉगिन करें",
        "forgot_btn": "🔄 पासवर्ड भूल गए?",
        "otp_head": "🔐 6-अंकों के ईमेल OTP से पासवर्ड रीसेट करें",
        "send_otp": "📩 6-अंकों का OTP भेजें",
        "enter_otp": "ईमेल पर आया 6-अंकों का OTP डालें",
        "new_pass": "नया पासवर्ड (कम से कम 6 अक्षर)",
        "verify_otp": "✅ OTP सत्यापित करें और पासवर्ड बदलें",
        "name_lbl": "आपका पूरा नाम / फर्म का नाम",
        "create_pass": "पासवर्ड बनाएं (कम से कम 6 अक्षर)",
        "plan_lbl": "अकाउंट प्रकार चुनें",
        "create_acc": "✅ मुफ़्त अकाउंट बनाएं",
        "logout_btn": "🚪 लॉगआउट",
        "sec1_head": "1. करदाता और महीना (Taxpayer & Period)",
        "add_seller": "➕ नया सेलर / क्लाइंट जोड़ें",
        "empty_seller": "👈 शुरू करने के लिए बाईं तरफ **'➕ नया सेलर / क्लाइंट जोड़ें'** में अपनी फर्म का नाम और 15-अंकों का GSTIN जोड़ें।",
        "sec2_head": "2. मार्केटप्लेस रिपोर्ट अपलोड करें",
        "process_btn": "🚀 फाइलें प्रोसेस और मर्ज करें",
        "no_file_warn": "कृपया अपलोड करने के लिए कम से कम एक फाइल चुनें।",
        "sec3_head": "3. वर्कस्पेस कंट्रोल",
        "reset_btn": "🗑️ सेलर डेटा साफ़ करें (Reset)",
        "empty_orders": "इस सेलर और महीने के लिए अभी कोई डेटा नहीं है। बाईं तरफ से रिपोर्ट अपलोड करें।",
        "rec_mode_lbl": "मिलान का तरीका चुनें:",
        "rec_manual": "✍️ पोर्टल के आंकड़े मैन्युअल रूप से डालें",
        "rec_json": "📂 सरकारी GST पोर्टल JSON अपलोड करें",
        "rec_match": "🎉 100% सटीक मिलान! आपकी फाइल और GST पोर्टल के आंकड़े पूरी तरह मेल खाते हैं।",
        "rec_mismatch": "⚠️ अंतर (Mismatch) पाया गया! कृपया ऊपर तालिका में अंतर की जांच करें।"
    }
}

def render_lang_selector(location="main"):
    if "lang" not in st.session_state:
        st.session_state["lang"] = "English"
    if location == "sidebar":
        choice = st.sidebar.radio("🌐 Language / भाषा", ["English", "हिंदी"], index=0 if st.session_state["lang"] == "English" else 1, horizontal=True)
    else:
        _, rcol = st.columns([4, 1])
        with rcol:
            choice = st.radio("🌐 Language", ["English", "हिंदी"], index=0 if st.session_state["lang"] == "English" else 1, horizontal=True, label_visibility="collapsed")
    st.session_state["lang"] = choice
    return TEXTS[choice]
