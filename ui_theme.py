import streamlit as st

def apply_custom_css():
    st.markdown("""
        <style>
        /* Main container padding */
        .block-container {
            padding-top: 3.2rem;
            padding-bottom: 2rem;
        }
        /* Hide default Streamlit deploy menu */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}

        /* Seller Identity Header Card */
        .seller-banner {
            background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
            color: #ffffff;
            padding: 1.4rem 1.8rem;
            border-radius: 14px;
            margin-bottom: 1.4rem;
            box-shadow: 0 8px 20px rgba(15, 23, 42, 0.15);
            border-left: 6px solid #38bdf8;
        }
        .seller-banner h2 {
            margin: 0 0 0.5rem 0;
            font-size: 1.65rem;
            font-weight: 700;
            color: #ffffff;
            letter-spacing: 0.3px;
        }
        .badge-row {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin-top: 8px;
        }
        .info-badge {
            background: rgba(255, 255, 255, 0.14);
            border: 1px solid rgba(255, 255, 255, 0.25);
            padding: 5px 14px;
            border-radius: 20px;
            font-size: 0.9rem;
            font-weight: 500;
            color: #f8fafc;
        }
        .gst-highlight {
            background: #0284c7;
            border-color: #38bdf8;
            font-weight: 700;
            letter-spacing: 0.8px;
        }
        /* Metric Cards Styling */
        div[data-testid="stMetric"] {
            background-color: #ffffff;
            border: 1px solid #e2e8f0;
            border-top: 4px solid #1e3a8a;
            padding: 14px 16px;
            border-radius: 10px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.04);
        }
        </style>
    """, unsafe_allow_html=True)

def render_seller_banner(seller_row, filing_period_label):
    biz_name = seller_row["business_name"]
    gstin = seller_row["gstin"]
    state = seller_row["home_state"]
    state_code = gstin[:2] if len(gstin) >= 2 else "--"

    st.markdown(f"""
        <div class="seller-banner">
            <div style="font-size: 0.8rem; text-transform: uppercase; letter-spacing: 1.2px; color: #93c5fd; margin-bottom: 4px;">
                Active Taxpayer Profile • GSTR-1 Compliance Workspace
            </div>
            <h2>🏢 {biz_name}</h2>
            <div class="badge-row">
                <span class="info-badge gst-highlight">GSTIN: {gstin}</span>
                <span class="info-badge">📍 Home State: {state} (Code: {state_code})</span>
                <span class="info-badge">📅 Return Period: {filing_period_label}</span>
                <span class="info-badge">✅ Status: Active Regular Taxpayer</span>
            </div>
        </div>
    """, unsafe_allow_html=True)
