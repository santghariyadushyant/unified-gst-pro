import json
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

def build_official_gstr1_json(seller_row, fp, orders_df):
    gstin = seller_row["gstin"]
    home_state = seller_row["home_state"]
    home_code = get_state_code(home_state)

    df = orders_df.copy()
    df["total_tax"] = (df["igst"] + df["cgst"] + df["sgst"]).round(2)
    df["rt"] = df.apply(
        lambda r: round((abs(r["total_tax"]) / abs(r["taxable_value"])) * 100) if abs(r["taxable_value"]) > 0 else 0,
        axis=1
    )

    # 1. B2CS (Table 7 - State Code + Tax Rate bifurcation for GST Portal)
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
            if round(r["txval"], 2) == 0:
                continue
            pos = get_state_code(r["place_of_supply"])
            sply_ty = "INTRA" if pos == home_code else "INTER"
            item = {
                "sply_ty": sply_ty,
                "rt": int(r["rt"]),
                "typ": "OE",
                "pos": pos,
                "txval": round(float(r["txval"]), 2),
                "iamt": round(float(r["iamt"]), 2),
                "camt": round(float(r["camt"]), 2),
                "samt": round(float(r["samt"]), 2),
                "csamt": 0
            }
            b2cs_list.append(item)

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
                    "inum": str(r["order_id"])[:16],
                    "idt": str(r["invoice_date"]),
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

    # 3. HSN Summary (Table 12)
    hsn_list = []
    hsn_grp = df.groupby(["hsn_code", "rt"], as_index=False).agg(
        qty=("order_id", "count"),
        txval=("taxable_value", "sum"),
        iamt=("igst", "sum"),
        camt=("cgst", "sum"),
        samt=("sgst", "sum"),
    )
    for idx, r in hsn_grp.iterrows():
        if round(r["txval"], 2) == 0:
            continue
        hsn_list.append({
            "num": idx + 1,
            "hsn_sc": str(r["hsn_code"]),
            "desc": "E-Commerce Goods",
            "uqc": "NOS",
            "qty": int(r["qty"]),
            "rt": int(r["rt"]),
            "txval": round(float(r["txval"]), 2),
            "iamt": round(float(r["iamt"]), 2),
            "camt": round(float(r["camt"]), 2),
            "samt": round(float(r["samt"]), 2),
            "csamt": 0
        })

    payload = {
        "gstin": gstin,
        "fp": fp,
        "version": "GST3.1.6",
        "hash": "hash",
        "b2b": b2b_list,
        "b2cs": b2cs_list,
        "hsn": {"data": hsn_list}
    }
    return json.dumps(payload, indent=2)
