from database import get_connection

def add_manual_order(seller_id, fp, platform, order_id, inv_date, ttype, buyer_gstin, pos, hsn, taxable, igst, cgst, sgst):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO unified_orders
            (seller_id, filing_period, platform, order_id, invoice_date, transaction_type,
             buyer_gstin, place_of_supply, hsn_code, taxable_value, igst, cgst, sgst)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            seller_id, fp, platform, order_id.strip(), str(inv_date), ttype,
            buyer_gstin.strip().upper(), pos.strip(), hsn.strip(),
            round(float(taxable), 2), round(float(igst), 2),
            round(float(cgst), 2), round(float(sgst), 2)
        ))
        conn.commit()
        return True, "✅ Adjustment entry added successfully!"
    except Exception as e:
        return False, f"Error: {e}"
    finally:
        conn.close()

def update_order_record(order_uid, pos, hsn, taxable, igst, cgst, sgst):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        UPDATE unified_orders
        SET place_of_supply = ?, hsn_code = ?, taxable_value = ?,
            igst = ?, cgst = ?, sgst = ?
        WHERE order_uid = ?
    """, (
        pos.strip(), hsn.strip(),
        round(float(taxable), 2), round(float(igst), 2),
        round(float(cgst), 2), round(float(sgst), 2),
        int(order_uid)
    ))
    conn.commit()
    conn.close()

def delete_order_record(order_uid):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM unified_orders WHERE order_uid = ?", (int(order_uid),))
    conn.commit()
    conn.close()
