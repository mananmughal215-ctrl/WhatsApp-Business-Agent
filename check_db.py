import sqlite3

conn = sqlite3.connect("dashboard.db")
tables = conn.execute("SELECT name, sql FROM sqlite_master WHERE type='table'").fetchall()
for name, sql in tables:
    print(sql)
    print("-" * 40)
conn.close()