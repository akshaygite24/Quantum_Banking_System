import sqlite3

conn = sqlite3.connect('bank.db')
cursor = conn.cursor()

# Example: Execute a query
cursor.execute("SELECT * FROM users;")
rows = cursor.fetchall()
for row in rows:
    print(row)

conn.close()