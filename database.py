import sqlite3

conn = sqlite3.connect('bank.db')
cursor = conn.cursor()

print("------Users---------")
cursor.execute("SELECT * FROM users;")
rows = cursor.fetchall()
for row in rows:
    print(row)

print()

print("------accounts---------")
cursor.execute("SELECT * FROM accounts;")
rows = cursor.fetchall()
for row in rows:
    print(row)

print()

print("------transactions---------")
cursor.execute("SELECT * FROM transactions;")
rows = cursor.fetchall()
for row in rows:
    print(row)


conn.close()