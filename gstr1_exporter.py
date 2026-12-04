import json
import re
import pandas as pd

STATE_CODES = {
    "Jammu & Kashmir": "01", "Himachal Pradesh": "02", "Punjab": "03",
    "Chandigarh": "04", "Uttarakhand": "05", "Haryana": "06",
    "Delhi": "07", "Rajasthan": "08", "Uttar Pradesh": "09",
    "Bihar": "10", "Sikkim": "11", "Arunachal Pradesh": "12",
    "Nagaland": "13", "Manipur": "14", "Mizoram": "15",
    "Tripura": "16", "Meghalaya": "17", "Assam": "18",
    "West Bengal": "19", "Jharkhand": "20", "Odisha": "21",
    "Chhattisgarh": "22", "Madhya Pradesh": "23", "Gujarat": "24",
    "Dadra & Nagar Haveli and Daman & Diu": "26", "Maharashtra": "27",
    "Karnataka": "29", "Goa": "30", "Lakshadweep": "31",
    "Kerala": "32", "Tamil Nadu": "33", "Puducherry": "34",
    "Andaman & Nicobar Islands": "35", "Telangana": "36",
    "Andhra Pradesh": "37", "Ladakh": "38"
}

def get_state_code(state_name):
    s = str(state_name).strip().title()
    return STATE_CODES.get(s, "09")

def format_gst_date(date_val):
    try:
        dt = pd.to_datetime(str(date_val), dayfirst=True, errors="coerce")
        if pd.notna(dt):
            return dt.strftime("%d-%m-%Y")
    except Exception:
        pass
    return str(date_val).strip()

def sanitize_inv_num(inv_val):
    cleaned = re.sub(r"[^A-Za-z0-9/-]", "", str(inv_val).strip())
    return cleaned[:16] if cleaned else "INV001"

def _build_hsn_records(sub_df):
    records = []
    if sub_df.empty:
        return records
    hsn_grp = sub_df.groupby(["hsn_code", "rt"], as_index=False).agg(
        qty=("order_id", "count"),
        txval=("taxable_value", "sum"),
        iamt=("igst", "sum"),
        camt=("cgst", "sum"),
        samt=("sgst", "sum"),
    )
    idx_counter = 1
    for _, r in hsn_grp.iterrows():
        txval = round(float(r["txval"]), 2)
        if txval == 0:
            continue
        hsn_clean = re.sub(r"\D", "", str(r["hsn_code"])) or "9999"
        records.append({
            "num": idx_counter,
            "hsn_sc": hsn_clean,
            "desc": "E-Commerce Goods",
            "uqc": "NOS",
            "qty": int(r["qty"]),
            "rt": int(r["rt"]),
            "txval": txval,
            "iamt": round(float(r["iamt"]), 2),
            "camt": round(float(r["camt"]), 2),
            "samt": round(float(r["samt"]), 2),
            "csamt": 0
        })
        idx_counter += 1
    return records
def build_official_gstr1_json(seller_row, fp, orders_df):
    gstin = str(seller_row["gstin"]).strip().upper()
    home_state = seller_row["home_state"]
    home_code = get_state_code(home_state)
    fp_clean = re.sub(r"\D", "", str(fp)).zfill(6)

    df = orders_df.copy()
    df["buyer_gstin"] = df["buyer_gstin"].fillna("").astype(str).str.strip().str.upper()
    df["total_tax"] = (df["igst"] + df["cgst"] + df["sgst"]).round(2)
    df["rt"] = df.apply(
        lambda r: round((abs(r["total_tax"]) / abs(r["taxable_value"])) * 100) if abs(r["taxable_value"]) > 0 else 0,
        axis=1
    )

    # 1. B2CS (Table 7)
    b2c_df = df[df["buyer_gstin"] == ""]
    b2cs_list = []
    if not b2c_df.empty:
        grp = b2c_df.groupby(["place_of_supply", "rt"], as_index=False).agg(
            txval=("taxable_value", "sum"),
            iamt=("igst", "sum"),
            camt=("cgst", "sum"),
            samt=("sgst", "sum"),
        )
        for _, r in grp.iterrows():
            txval = round(float(r["txval"]), 2)
            if txval == 0:
                continue
            pos = get_state_code(r["place_of_supply"])
            sply_ty = "INTRA" if pos == home_code else "INTER"
            b2cs_list.append({
                "sply_ty": sply_ty,
                "rt": int(r["rt"]),
                "typ": "OE",
                "pos": pos,
                "txval": txval,
                "iamt": round(float(r["iamt"]), 2),
                "camt": round(float(r["camt"]), 2),
                "samt": round(float(r["samt"]), 2),
                "csamt": 0
            })

    # 2. B2B (Table 4)
    b2b_df = df[df["buyer_gstin"] != ""]
    b2b_list = []
    if not b2b_df.empty:
        for ctin, cgrp in b2b_df.groupby("buyer_gstin"):
            invs = []
            for _, r in cgrp.iterrows():
                pos = get_state_code(r["place_of_supply"])
                val = round(float(r["taxable_value"] + r["total_tax"]), 2)
                invs.append({
                    "inum": sanitize_inv_num(r["order_id"]),
                    "idt": format_gst_date(r["invoice_date"]),
                    "val": val,
                    "pos": pos,
                    "rchrg": "N",
                    "inv_typ": "R",
                    "itms": [{
                        "num": 1,
                        "itm_det": {
                            "txval": round(float(r["taxable_value"]), 2),
                            "rt": int(r["rt"]),
                            "iamt": round(float(r["igst"]), 2),
                            "camt": round(float(r["cgst"]), 2),
                            "samt": round(float(r["sgst"]), 2),
                            "csamt": 0
                        }
                    }]
                })
            b2b_list.append({"ctin": ctin, "inv": invs})

    # 3. HSN Summary (Table 12A: hsn_b2b & Table 12B: hsn_b2c)
    hsn_b2b_list = _build_hsn_records(b2b_df)
    hsn_b2c_list = _build_hsn_records(b2c_df)

    payload = {
        "gstin": gstin,
        "fp": fp_clean,
        "version": "GST3.2.4",
        "hash": "hash"
    }

    if b2b_list:
        payload["b2b"] = b2b_list
    if b2cs_list:
        payload["b2cs"] = b2cs_list

    hsn_block = {}
    if hsn_b2b_list:
        hsn_block["hsn_b2b"] = hsn_b2b_list
    if hsn_b2c_list:
        hsn_block["hsn_b2c"] = hsn_b2c_list
    if hsn_block:
        payload["hsn"] = hsn_block

    return json.dumps(payload, indent=2)
