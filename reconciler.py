import json
import pandas as pd

def parse_portal_json(uploaded_json_file):
    data = json.load(uploaded_json_file)
    p_taxable, p_igst, p_cgst, p_sgst = 0.0, 0.0, 0.0, 0.0

    # Sum B2B from Portal JSON
    for b2b_entry in data.get("b2b", []):
        for inv in b2b_entry.get("inv", []):
            for itm in inv.get("itms", []):
                det = itm.get("itm_det", {})
                p_taxable += float(det.get("txval", 0) or 0)
                p_igst += float(det.get("iamt", 0) or 0)
                p_cgst += float(det.get("camt", 0) or 0)
                p_sgst += float(det.get("samt", 0) or 0)

    # Sum B2CS from Portal JSON
    for b2cs_entry in data.get("b2cs", []):
        p_taxable += float(b2cs_entry.get("txval", 0) or 0)
        p_igst += float(b2cs_entry.get("iamt", 0) or 0)
        p_cgst += float(b2cs_entry.get("camt", 0) or 0)
        p_sgst += float(b2cs_entry.get("samt", 0) or 0)

    return {
        "Taxable Value": round(p_taxable, 2),
        "IGST": round(p_igst, 2),
        "CGST": round(p_cgst, 2),
        "SGST": round(p_sgst, 2),
    }

def build_reconciliation_table(our_totals, portal_totals):
    rows = []
    for key in ["Taxable Value", "IGST", "CGST", "SGST"]:
        ours = round(float(our_totals.get(key, 0.0)), 2)
        portal = round(float(portal_totals.get(key, 0.0)), 2)
        diff = round(ours - portal, 2)
        if abs(diff) <= 1.0:
            status = "✅ Matched (OK)"
        elif diff > 0:
            status = f"⚠️ Extra in File (+₹{diff:,.2f})"
        else:
            status = f"🚨 Short in File (-₹{abs(diff):,.2f})"

        rows.append({
            "Component": key,
            "Our_Prepared_File (₹)": ours,
            "GST_Portal_Value (₹)": portal,
            "Difference (₹)": diff,
            "Reconciliation_Status": status
        })

    return pd.DataFrame(rows)
