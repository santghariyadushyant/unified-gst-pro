import streamlit as st
import pandas as pd
import json
from database import init_db, get_connection, add_seller, reset_seller_orders, create_support_ticket, log_app_error
from auth import render_auth_screen, restore_persistent_session, send_support_alert_email
from ui_theme import apply_custom_css, render_seller_banner
from i18n import render_lang_selector
from gstr1_exporter import build_official_gstr1_json
from reconciler import parse_portal_json, build_reconciliation_table
from corrections import add_manual_order, update_order_record, delete_order_record

st.set_page_config(page_title="Unified GST Automation Pro", page_icon="📊", layout="wide")
apply_custom_css()
init_db()

current_user = restore_persistent_session()
if not current_user:
    render_auth_screen()
    st.stop()

t = render_lang_selector(location="sidebar")
user_id = int(current_user["user_id"])
max_sellers = int(current_user["max_sellers"])

INDIAN_STATES = [
    "Uttar Pradesh", "Maharashtra", "Delhi", "Karnataka", "Tamil Nadu",
    "Gujarat", "Rajasthan", "West Bengal", "Haryana", "Madhya Pradesh",
    "Bihar", "Punjab", "Telangana", "Andhra Pradesh", "Kerala", "Odisha",
    "Goa", "Jharkhand", "Other"
]

FILING_PERIODS = {
    "102026": "October 2026 (102026)",
    "112026": "November 2026 (112026)",
    "122026": "December 2026 (122026)",
    "012027": "January 2027 (012027)"
}

st.sidebar.markdown(f"### 👋 {current_user['full_name']}")
st.sidebar.caption(f"Plan: **{current_user['account_type'].split('(')[0].strip()}**")
if st.sidebar.button(t["logout_btn"], use_container_width=True):
    st.session_state["user"] = None
    st.query_params.clear()
    st.rerun()

st.sidebar.divider()
st.sidebar.header(t["sec1_head"])

conn = get_connection()
sellers_df = pd.read_sql_query("SELECT * FROM sellers WHERE owner_user_id = ?", conn, params=(user_id,))
conn.close()

st.sidebar.caption(f"GSTIN Quota Used: **{len(sellers_df)} / {max_sellers}**")

with st.sidebar.expander(t["add_seller"], expanded=sellers_df.empty):
    with st.form("add_seller_form", clear_on_submit=True):
        new_biz = st.text_input("Legal / Trade Business Name")
        new_gstin = st.text_input("15-Digit GSTIN", max_chars=15)
        new_state = st.selectbox("Principal Place of Business (State)", INDIAN_STATES)
        submitted = st.form_submit_button("Save Taxpayer", use_container_width=True)
        if submitted:
            if len(new_biz.strip()) < 2 or len(new_gstin.strip()) != 15:
                st.error("Please enter a valid Business Name and 15-digit GSTIN.")
            else:
                ok, msg = add_seller(user_id, max_sellers, new_biz, new_gstin, new_state)
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

if sellers_df.empty:
    st.warning(t["empty_seller"])
    st.stop()

# रिफ्रेश-प्रूफ़ Seller Selection (URL Query Params के साथ)
seller_options = {
    f"{row['business_name']} ({row['gstin']})": row
    for _, row in sellers_df.iterrows()
}
option_labels = list(seller_options.keys())
saved_seller_id = st.query_params.get("seller", "")
default_seller_idx = 0
for idx, lbl in enumerate(option_labels):
    if str(seller_options[lbl]["seller_id"]) == str(saved_seller_id):
        default_seller_idx = idx
        break

selected_label = st.sidebar.selectbox("Select Active Seller", option_labels, index=default_seller_idx)
selected_seller = seller_options[selected_label]
seller_id = int(selected_seller["seller_id"])
home_state = selected_seller["home_state"]
st.query_params["seller"] = str(seller_id)

# रिफ्रेश-प्रूफ़ Filing Period Selection
fp_keys = list(FILING_PERIODS.keys())
saved_fp = st.query_params.get("fp", "")
default_fp_idx = fp_keys.index(saved_fp) if saved_fp in fp_keys else 0

selected_fp = st.sidebar.selectbox(
    "Select Filing Period (Month)",
    options=fp_keys,
    index=default_fp_idx,
    format_func=lambda x: FILING_PERIODS[x]
)
st.query_params["fp"] = selected_fp

st.sidebar.header("2. Upload Marketplace Reports")
fk_file = st.sidebar.file_uploader("Flipkart Sales (.xlsx / .csv)", type=["xlsx", "xls", "csv"])
amz_file = st.sidebar.file_uploader("Amazon MTR (.csv / .xlsx)", type=["csv", "xlsx"])
shp_file = st.sidebar.file_uploader("Shopify Orders (.csv)", type=["csv"])
msh_file = st.sidebar.file_uploader("Meesho GST (.csv / .xlsx)", type=["csv", "xlsx"])

def read_uploaded_table(uploaded_file, preferred_sheet=None):
    name = uploaded_file.name.lower()
    if name.endswith(".csv"):
        return pd.read_csv(uploaded_file).fillna("")
    xl = pd.ExcelFile(uploaded_file)
    sheet_to_use = xl.sheet_names[0]
    if preferred_sheet:
        for s in xl.sheet_names:
            if preferred_sheet.lower() in s.lower():
                sheet_to_use = s
                break
    return xl.parse(sheet_to_use).fillna("")

def clean_str(val):
    s = str(val).strip()
    return "" if s.upper() in ["NA", "NAN", "NONE", "NULL"] else s

def get_col(row, candidates, default=""):
    for c in candidates:
        if c in row:
            val = clean_str(row[c])
            if val != "":
                return val
    return default

def to_float(val):
    try:
        s = clean_str(val)
        return float(s) if s != "" else 0.0
    except ValueError:
        return 0.0

def insert_orders(rows):
    conn = get_connection()
    cur = conn.cursor()
    inserted, skipped = 0, 0
    for r in rows:
        cur.execute("""
            INSERT OR IGNORE INTO unified_orders
            (seller_id, filing_period, platform, order_id, invoice_date, transaction_type,
             buyer_gstin, place_of_supply, hsn_code, taxable_value, igst, cgst, sgst)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            seller_id, selected_fp, r["platform"], r["order_id"], r["invoice_date"],
            r["transaction_type"], r["buyer_gstin"], r["place_of_supply"],
            r["hsn_code"], r["taxable_value"], r["igst"], r["cgst"], r["sgst"]
        ))
        if cur.rowcount == 1:
            inserted += 1
        else:
            skipped += 1
    conn.commit()
    conn.close()
    return inserted, skipped
if st.sidebar.button("🚀 Process & Merge Uploads", type="primary", use_container_width=True):
     total_ins, total_skip = 0, 0
    
     if fk_file is not None:
        df = read_uploaded_table(fk_file, preferred_sheet="Sales Report")
        rows = []
        for idx, row in df.iterrows():
            event = get_col(row, ["Event Sub Type", "Event Type"], "Sale")
            inv_id = get_col(row, ["Buyer Invoice ID"])
            raw_oid = get_col(row, ["Order Item ID", "Order ID"], f"FK-{idx}")
            unique_oid = f"{raw_oid}_{inv_id}" if inv_id else raw_oid

            tax_val = to_float(get_col(row, ["Taxable Value (Final Invoice Amount -Taxes)", "Taxable Value"], 0))
            igst_val = to_float(get_col(row, ["IGST Amount"], 0))
            cgst_val = to_float(get_col(row, ["CGST Amount"], 0))
            sgst_val = to_float(get_col(row, ["SGST Amount (Or UTGST as applicable)", "SGST Amount"], 0))

            if "return" in event.lower() and tax_val > 0:
                tax_val, igst_val, cgst_val, sgst_val = -tax_val, -igst_val, -cgst_val, -sgst_val
            if "cancel" in event.lower() and inv_id == "":
                continue

            hsn_raw = get_col(row, ["HSN Code", "HSN"], "6109")
            if hsn_raw.endswith(".0"):
                hsn_raw = hsn_raw[:-2]

            rows.append({
                "platform": "Flipkart",
                "order_id": unique_oid,
                "invoice_date": get_col(row, ["Buyer Invoice Date", "Invoice Date", "Order Date"])[:10],
                "transaction_type": event,
                "buyer_gstin": get_col(row, ["Business GST Number", "Customer GSTIN", "Buyer GSTIN"]),
                "place_of_supply": get_col(row, ["Customer's Delivery State", "Delivery State"]),
                "hsn_code": hsn_raw,
                "taxable_value": round(tax_val, 2),
                "igst": round(igst_val, 2),
                "cgst": round(cgst_val, 2),
                "sgst": round(sgst_val, 2),
            })
        ins, skip = insert_orders(rows)
        total_ins += ins
        total_skip += skip
     if amz_file is not None:
        df = read_uploaded_table(amz_file)
        rows = []
        for _, row in df.iterrows():
            ttype = get_col(row, ["Transaction Type"], "Shipment")
            if "cancel" in ttype.lower():
                continue
            tax_val = to_float(get_col(row, ["Tax Exclusive Gross", "Taxable Value"], 0))
            igst_val = to_float(get_col(row, ["Igst Amount", "IGST Amount"], 0))
            cgst_val = to_float(get_col(row, ["Cgst Amount", "CGST Amount"], 0))
            sgst_val = to_float(get_col(row, ["Sgst Amount", "SGST Amount"], 0))
            if "refund" in ttype.lower() and tax_val > 0:
                tax_val, igst_val, cgst_val, sgst_val = -tax_val, -igst_val, -cgst_val, -sgst_val
            rows.append({
                "platform": "Amazon",
                "order_id": get_col(row, ["Order Id", "Order ID"]),
                "invoice_date": get_col(row, ["Invoice Date"])[:10],
                "transaction_type": ttype,
                "buyer_gstin": get_col(row, ["Customer Bill To GSTID", "Buyer GSTIN"]),
                "place_of_supply": get_col(row, ["Ship To State"]),
                "hsn_code": get_col(row, ["Hsn/sac", "HSN Code", "HSN"], "8517"),
                "taxable_value": round(tax_val, 2),
                "igst": round(igst_val, 2),
                "cgst": round(cgst_val, 2),
                "sgst": round(sgst_val, 2),
            })
        ins, skip = insert_orders(rows)
        total_ins += ins
        total_skip += skip
     if shp_file is not None:
        df = read_uploaded_table(shp_file)
        rows = []
        for _, row in df.iterrows():
            status = get_col(row, ["Financial Status"], "paid").lower()
            if "void" in status:
                continue
            mult = -1 if "refund" in status else 1
            state = get_col(row, ["Shipping Province Name", "Shipping Province"])
            sub = mult * to_float(get_col(row, ["Subtotal"], 0))
            tax = mult * to_float(get_col(row, ["Taxes"], 0))
            igst, cgst, sgst = (0.0, round(tax / 2, 2), round(tax / 2, 2)) if state.lower() == home_state.lower() else (round(tax, 2), 0.0, 0.0)
            rows.append({
                "platform": "Shopify",
                "order_id": get_col(row, ["Name", "Order ID"]),
                "invoice_date": get_col(row, ["Created at"])[:10],
                "transaction_type": status.capitalize(),
                "buyer_gstin": "",
                "place_of_supply": state,
                "hsn_code": get_col(row, ["HSN Code", "HSN"], "6204"),
                "taxable_value": round(sub, 2),
                "igst": igst,
                "cgst": cgst,
                "sgst": sgst,
            })
        ins, skip = insert_orders(rows)
        total_ins += ins
        total_skip += skip
     if msh_file is not None:
        df = read_uploaded_table(msh_file)
        rows = []
        for _, row in df.iterrows():
            status = get_col(row, ["Order Status", "Type"], "Delivered")
            if "cancel" in status.lower():
                continue
            tax_val = to_float(get_col(row, ["Taxable Value", "Total Taxable Sale Value"], 0))
            igst_val = to_float(get_col(row, ["IGST Amount", "IGST"], 0))
            cgst_val = to_float(get_col(row, ["CGST Amount", "CGST"], 0))
            sgst_val = to_float(get_col(row, ["SGST Amount", "SGST"], 0))
            if "return" in status.lower() and tax_val > 0:
                tax_val, igst_val, cgst_val, sgst_val = -tax_val, -igst_val, -cgst_val, -sgst_val
            rows.append({
                "platform": "Meesho",
                "order_id": get_col(row, ["Sub Order No", "Order ID"]),
                "invoice_date": get_col(row, ["Order Date", "Invoice Date"])[:10],
                "transaction_type": status,
                "buyer_gstin": "",
                "place_of_supply": get_col(row, ["Customer State", "End Customer State New"]),
                "hsn_code": get_col(row, ["HSN Code", "HSN"], "5407"),
                "taxable_value": round(tax_val, 2),
                "igst": round(igst_val, 2),
                "cgst": round(cgst_val, 2),
                "sgst": round(sgst_val, 2),
            })
        ins, skip = insert_orders(rows)
        total_ins += ins
        total_skip += skip

     if any([fk_file, amz_file, shp_file, msh_file]):
        st.sidebar.success(f"✅ Added: {total_ins} | Skipped: {total_skip}")
        st.rerun()
     else:
        st.sidebar.warning("कृपया कम से कम एक फाइल चुनें।")
st.sidebar.divider()
st.sidebar.header("3. Workspace Controls")
if st.sidebar.button("🗑️ Clear All Orders (Reset)", use_container_width=True):
    reset_seller_orders(seller_id)
    st.sidebar.warning("All orders cleared!")
    st.rerun()
# नया यूज़र टेस्टिंग के लिए Sample CSV
sample_csv_data = (
    "Order Id,Invoice Date,Transaction Type,Customer Bill To GSTID,Ship To State,Hsn/sac,Tax Exclusive Gross,Igst Amount,Cgst Amount,Sgst Amount\n"
    "AMZ-1001,2026-10-12,Shipment,,Maharashtra,6109,1000.00,180.00,0.00,0.00\n"
    "AMZ-1002,2026-10-15,Shipment,09AABCU9603R1ZM,Uttar Pradesh,6109,2000.00,0.00,180.00,180.00\n"
)
st.sidebar.download_button(
    label="📄 Download Sample Test File (.csv)",
    data=sample_csv_data.encode("utf-8"),
    file_name="Sample_Amazon_GST_Test.csv",
    mime="text/csv",
    use_container_width=True
)
st.sidebar.divider()
st.sidebar.header("4. Help & Support")
with st.sidebar.expander("💬 Report Issue / Feedback"):
    with st.form("support_ticket_form", clear_on_submit=True):
        s_cat = st.selectbox(
            "Issue Category",
            ["GST Portal Upload Error", "Marketplace Report (Flipkart/Amazon/Meesho)", "Calculation / Mismatch", "Feature Request / Other"]
        )
        s_msg = st.text_area("Describe your issue or feedback", height=90)
        if st.form_submit_button("📩 Send to Support Team", use_container_width=True):
            if len(s_msg.strip()) < 5:
                st.error("कृपया अपनी समस्या का थोड़ा विवरण लिखें।")
            else:
                tid = create_support_ticket(
                    user_id, current_user["full_name"], current_user["email"],
                    selected_seller["gstin"], s_cat, s_msg
                )
                send_support_alert_email(
                    tid, current_user["full_name"], current_user["email"],
                    selected_seller["gstin"], s_cat, s_msg
                )
                st.success(f"✅ Ticket #{tid} submitted! हमारी टीम को ईमेल भेज दिया गया है।")

# WhatsApp Support Button (91XXXXXXXXXX में अपना नंबर डालें)
wa_number = "919519361552"
wa_text = f"Hello%20Unified%20GST%20Pro%20Support%2C%20I%20need%20help%20for%20GSTIN%20{selected_seller['gstin']}."
st.sidebar.link_button("📲 Chat on WhatsApp Support", f"https://wa.me{wa_number}?text={wa_text}", use_container_width=True)

# --- Main Workspace: Seller Identity Banner ---
from gstr1_exporter import build_official_gstr1_json

render_seller_banner(selected_seller, FILING_PERIODS[selected_fp])

conn = get_connection()
orders_df = pd.read_sql_query(
    "SELECT * FROM unified_orders WHERE seller_id = ? AND filing_period = ?",
    conn, params=(seller_id, selected_fp)
)
conn.close()

if orders_df.empty:
    st.info(f"**{selected_seller['business_name']}** ({selected_seller['gstin']}) के लिए **{FILING_PERIODS[selected_fp]}** का डेटा अभी खाली है। बाईं तरफ से रिपोर्ट अपलोड करें।")
else:
    orders_df["total_tax"] = (orders_df["igst"] + orders_df["cgst"] + orders_df["sgst"]).round(2)

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Net Transactions", f"{len(orders_df)}")
    c2.metric("Taxable Value", f"₹{orders_df['taxable_value'].sum():,.2f}")
    c3.metric("Total Tax", f"₹{orders_df['total_tax'].sum():,.2f}")
    c4.metric("Total IGST", f"₹{orders_df['igst'].sum():,.2f}")
    c5.metric("Total CGST", f"₹{orders_df['cgst'].sum():,.2f}")
    c6.metric("Total SGST", f"₹{orders_df['sgst'].sum():,.2f}")

    st.divider()
    st.subheader("1. Platform-Wise Unified Summary")
    plat_summary = orders_df.groupby("platform", as_index=False).agg(
        Transactions=("order_id", "count"),
        Taxable_Value=("taxable_value", "sum"),
        IGST=("igst", "sum"),
        CGST=("cgst", "sum"),
        SGST=("sgst", "sum"),
    )
    st.dataframe(plat_summary, use_container_width=True, hide_index=True)

    b2b_df = orders_df[orders_df["buyer_gstin"] != ""]
    b2c_df = orders_df[orders_df["buyer_gstin"] == ""]

    col_left, col_right = st.columns([1, 1.2])
    with col_left:
        st.subheader(f"2. B2B Invoices ({len(b2b_df)})")
        st.dataframe(
            b2b_df[["platform", "order_id", "buyer_gstin", "place_of_supply", "taxable_value", "igst", "cgst", "sgst"]],
            use_container_width=True, hide_index=True
        )

    with col_right:
        b2c_state = b2c_df.groupby("place_of_supply", as_index=False).agg(
            Records=("order_id", "count"),
            Taxable_Value=("taxable_value", "sum"),
            IGST=("igst", "sum"),
            CGST=("cgst", "sum"),
            SGST=("sgst", "sum"),
        )
        b2c_state = b2c_state[b2c_state["Taxable_Value"].round(2) != 0]
        st.subheader(f"3. B2C State-Wise Summary ({len(b2c_state)} States)")
        st.dataframe(b2c_state, use_container_width=True, hide_index=True)

    hsn_summary = orders_df.groupby("hsn_code", as_index=False).agg(
        Total_Records=("order_id", "count"),
        Taxable_Value=("taxable_value", "sum"),
        IGST=("igst", "sum"),
        CGST=("cgst", "sum"),
        SGST=("sgst", "sum"),
    )
    hsn_summary["Total_Tax"] = (hsn_summary["IGST"] + hsn_summary["CGST"] + hsn_summary["SGST"]).round(2)
    hsn_summary = hsn_summary[hsn_summary["Taxable_Value"].round(2) != 0]
    st.subheader(f"4. HSN-Wise Summary ({len(hsn_summary)} HSN Codes)")
    st.dataframe(hsn_summary, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("5. Export GSTR-1 Portal JSON & CA Audit Sheet")
    inc_t14 = st.checkbox("Include Table 14 (Section 52 E-Commerce TCS Summary - Optional)", value=False)
    custom_etins = {}
    if inc_t14:
        st.caption("अपने TCS सर्टिफिकेट या GST पोर्टल के अनुसार ई-कॉमर्स ऑपरेटर का 15-अंकों का TCS GSTIN जांचें/डालें:")
        tc1, tc2, tc3 = st.columns(3)
        custom_etins["flipkart"] = tc1.text_input("Flipkart TCS GSTIN", value="", max_chars=15, key="etin_fk")
        custom_etins["amazon"] = tc2.text_input("Amazon TCS GSTIN", value="", max_chars=15, key="etin_amz")
        custom_etins["meesho"] = tc3.text_input("Meesho TCS GSTIN", value="", max_chars=15, key="etin_msh")

    d1, d2 = st.columns(2)
    official_json = build_official_gstr1_json(
        selected_seller, selected_fp, orders_df,
        include_supeco=inc_t14, custom_etins=custom_etins
    )


    d1.download_button(
        label=f"📥 Download Official GSTR1_{selected_seller['gstin']}_{selected_fp}.json",
        data=official_json,
        file_name=f"GSTR1_{selected_seller['gstin']}_{selected_fp}.json",
        mime="application/json",
        type="primary",
        use_container_width=True
    )
    d2.download_button(
        label=f"📥 Download Complete CA Audit Sheet ({selected_fp}).csv",
        data=orders_df.to_csv(index=False).encode("utf-8"),
        file_name=f"Unified_GST_Audit_{selected_seller['gstin']}_{selected_fp}.csv",
        mime="text/csv",
        use_container_width=True
    )
    # --- 6. GST Portal vs Prepared File Reconciliation ---
    from reconciler import parse_portal_json, build_reconciliation_table

    st.divider()
    st.subheader("6. 🔍 GST Portal vs Prepared File Reconciliation (Mismatch Check)")
    st.caption("रिटर्न फाइल करने से पहले सरकारी GST पोर्टल पर दिख रहे अमाउंट और आपकी तैयार फाइल के बीच का अंतर (Difference) जांचें:")

    rec_mode = st.radio(
        "मिलान का तरीका चुनें (Choose Reconciliation Method):",
        ["✍️ Enter Portal Summary Amounts Manually", "📂 Upload Existing GST Portal JSON File"],
        horizontal=True
    )

    our_totals = {
        "Taxable Value": round(float(orders_df["taxable_value"].sum()), 2),
        "IGST": round(float(orders_df["igst"].sum()), 2),
        "CGST": round(float(orders_df["cgst"].sum()), 2),
        "SGST": round(float(orders_df["sgst"].sum()), 2),
    }

    portal_totals = None

    if rec_mode == "✍️ Enter Portal Summary Amounts Manually":
        rc1, rc2, rc3, rc4 = st.columns(4)
        p_tx = rc1.number_input("Portal Taxable Value (₹)", value=our_totals["Taxable Value"], step=10.0)
        p_ig = rc2.number_input("Portal IGST (₹)", value=our_totals["IGST"], step=1.0)
        p_cg = rc3.number_input("Portal CGST (₹)", value=our_totals["CGST"], step=1.0)
        p_sg = rc4.number_input("Portal SGST (₹)", value=our_totals["SGST"], step=1.0)
        portal_totals = {"Taxable Value": p_tx, "IGST": p_ig, "CGST": p_cg, "SGST": p_sg}
    else:
        portal_json_file = st.file_uploader("सरकारी GST पोर्टल से डाउनलोड की गई JSON फाइल अपलोड करें", type=["json"], key="portal_rec_json")
        if portal_json_file is not None:
            try:
                portal_totals = parse_portal_json(portal_json_file)
            except Exception as e:
                st.error(f"JSON पढ़ने में त्रुटि: {e}")

    if portal_totals is not None:
        rec_df = build_reconciliation_table(our_totals, portal_totals)
        st.dataframe(rec_df, use_container_width=True, hide_index=True)

        total_diff = abs(rec_df["Difference (₹)"]).sum()
        if total_diff <= 1.0:
            st.success("🎉 Perfect Match! आपकी तैयार फाइल और सरकारी GST पोर्टल के आंकड़े 100% मेल खाते हैं। आप सुरक्षित रूप से GSTR-1 फाइल कर सकते हैं।")
        else:
            st.error("⚠️ Mismatch Detected! ऊपर तालिका में लाल/पीले अंतर (Difference) की जांच करें—संभवतः कोई Return या Credit Note छूटा हुआ है।")
    # --- 7. User Correction & Manual Adjustment Engine ---
    from corrections import add_manual_order, update_order_record, delete_order_record

    st.divider()
    st.subheader("7. 🛠️ User Correction & Manual Adjustment (Fix Mismatches)")
    st.caption("यदि ऊपर मिलान (Reconciliation) में कोई अंतर दिखे, तो यहाँ से किसी रिकॉर्ड को सुधारें, हटाएं या नई एडजस्टमेंट एंट्री जोड़ें:")

    corr_col1, corr_col2 = st.columns(2)

    with corr_col1:
        with st.expander("➕ Add Missing Invoice / Credit Note Adjustment"):
            with st.form("manual_adj_form", clear_on_submit=True):
                m_plat = st.selectbox("Platform / Source", ["Flipkart", "Amazon", "Shopify", "Meesho", "Manual/Direct"])
                m_oid = st.text_input("Order / Invoice ID", value="ADJ-001")
                m_type = st.selectbox("Entry Type", ["Sale", "Return / Credit Note"])
                m_gstin = st.text_input("Buyer GSTIN (Leave empty for B2C)", max_chars=15)
                m_pos = st.selectbox("Place of Supply (State)", INDIAN_STATES)
                m_hsn = st.text_input("HSN Code", value="4707")
                m_taxable = st.number_input("Taxable Value (Use minus - for Return)", value=0.0, step=10.0)
                mc1, mc2, mc3 = st.columns(3)
                m_igst = mc1.number_input("IGST (₹)", value=0.0, step=1.0)
                m_cgst = mc2.number_input("CGST (₹)", value=0.0, step=1.0)
                m_sgst = mc3.number_input("SGST (₹)", value=0.0, step=1.0)
                if st.form_submit_button("💾 Save Adjustment Entry", use_container_width=True):
                    ok, msg = add_manual_order(
                        seller_id, selected_fp, m_plat, m_oid, "2026-10-31",
                        m_type, m_gstin, m_pos, m_hsn, m_taxable, m_igst, m_cgst, m_sgst
                    )
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

    with corr_col2:
        with st.expander("✏️ Edit or Delete Existing Transaction"):
            order_choices = {
                f"#{r['order_uid']} | {r['platform']} | {r['order_id']} (₹{r['taxable_value']})": r
                for _, r in orders_df.iterrows()
            }
            sel_ord_key = st.selectbox("Select Record to Correct", list(order_choices.keys()))
            sel_ord = order_choices[sel_ord_key]

            with st.form("edit_order_form"):
                e_pos = st.text_input("Place of Supply", value=str(sel_ord["place_of_supply"]))
                e_hsn = st.text_input("HSN Code", value=str(sel_ord["hsn_code"]))
                e_tax = st.number_input("Taxable Value (₹)", value=float(sel_ord["taxable_value"]), step=10.0)
                ec1, ec2, ec3 = st.columns(3)
                e_ig = ec1.number_input("IGST (₹)", value=float(sel_ord["igst"]), step=1.0)
                e_cg = ec2.number_input("CGST (₹)", value=float(sel_ord["cgst"]), step=1.0)
                e_sg = ec3.number_input("SGST (₹)", value=float(sel_ord["sgst"]), step=1.0)

                b_upd, b_del = st.columns(2)
                if b_upd.form_submit_button("✅ Update Record", use_container_width=True):
                    update_order_record(sel_ord["order_uid"], e_pos, e_hsn, e_tax, e_ig, e_cg, e_sg)
                    st.success("Record updated!")
                    st.rerun()
                if b_del.form_submit_button("🗑️ Delete Record", use_container_width=True):
                    delete_order_record(sel_ord["order_uid"])
                    st.warning("Record deleted!")
                    st.rerun()
# --- 8. Super Admin Control Center & Database Backup (केवल Admin Email पर दिखेगा) ---
admin_secret_email = st.secrets.get("SMTP_EMAIL", "").strip().lower()
if admin_secret_email and current_user["email"].strip().lower() == admin_secret_email:
    st.divider()
    with st.expander("👑 Super Admin Panel (Users, Support Tickets & DB Backup)", expanded=False):
        try:
            with open("gst_unified.db", "rb") as db_file:
                st.download_button(
                    label="💾 Download Full Database Backup (gst_unified.db)",
                    data=db_file.read(),
                    file_name=f"gst_unified_backup_{selected_fp}.db",
                    mime="application/octet-stream",
                    type="primary"
                )
        except Exception as e:
            st.warning(f"Backup file unavailable: {e}")

        adm_conn = get_connection()
        try:
            users_list_df = pd.read_sql_query(
                "SELECT user_id, full_name, email, account_type, max_sellers, created_at FROM users ORDER BY user_id DESC",
                adm_conn
            )
            if not users_list_df.empty and "created_at" in users_list_df.columns:
                users_list_df["created_at"] = (
                    pd.to_datetime(users_list_df["created_at"], utc=True, errors="coerce")
                    .dt.tz_convert("Asia/Kolkata")
                    .dt.strftime("%d-%b-%Y %I:%M %p IST")
                )
            st.subheader(f"Registered Users ({len(users_list_df)})")
            st.dataframe(users_list_df, use_container_width=True, hide_index=True)

            tickets_df = pd.read_sql_query(
                "SELECT * FROM support_tickets ORDER BY ticket_id DESC",
                adm_conn
            )
            if not tickets_df.empty and "created_at" in tickets_df.columns:
                tickets_df["created_at"] = (
                    pd.to_datetime(tickets_df["created_at"], utc=True, errors="coerce")
                    .dt.tz_convert("Asia/Kolkata")
                    .dt.strftime("%d-%b-%Y %I:%M %p IST")
                )
            st.subheader(f"Support Tickets ({len(tickets_df)})")
            st.dataframe(tickets_df, use_container_width=True, hide_index=True)
        except Exception:
            st.info("Support tickets table will appear once the first ticket is submitted.")
        finally:
            adm_conn.close()
