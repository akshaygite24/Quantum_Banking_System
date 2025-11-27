#!/usr/bin/env python3
import sqlite3

# === Edit these values ===
DB_PATH = "bank.db"   # path to your SQLite file
AMOUNT  = 10000.0       # amount to add (positive)
ACCOUNT = "A001"        # e.g., "A001" to update one account; set to None to update all
# =========================

def main():
    if AMOUNT <= 0:
        raise SystemExit("AMOUNT must be positive.")

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # Select target accounts (join users to log owner names)
    if ACCOUNT:
        cur.execute("""
            SELECT a.id, a.account_no, a.balance, u.username
            FROM accounts a
            JOIN users u ON u.id = a.user_id
            WHERE a.account_no = ?
        """, (ACCOUNT,))
    else:
        cur.execute("""
            SELECT a.id, a.account_no, a.balance, u.username
            FROM accounts a
            JOIN users u ON u.id = a.user_id
            ORDER BY a.id
        """)

    rows = cur.fetchall()
    if not rows:
        print("No matching accounts found.")
        conn.close()
        return

    print(f"[Info] Updating {len(rows)} account(s) by {AMOUNT:.2f}")
    for r in rows:
        acc_id = r["id"]
        acc_no = r["account_no"]
        owner  = r["username"]
        old_bal = float(r["balance"])
        new_bal = old_bal + AMOUNT

        print(f"[Update] {acc_no} (owner: {owner}): {old_bal:.2f} -> {new_bal:.2f}")
        cur.execute("UPDATE accounts SET balance = ? WHERE id = ?", (new_bal, acc_id))

    conn.commit()
    conn.close()
    print("[Done] Balances updated.")

if __name__ == "__main__":
    main()