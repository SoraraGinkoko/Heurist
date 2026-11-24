import sqlite3

c = sqlite3.connect("mathpilot.db")
cols = [r[1] for r in c.execute("PRAGMA table_info(techniques)")]
print("techniques cols:", cols)
print("m2m exists:", bool(c.execute("select 1 from sqlite_master where name='technique_knowledge_points'").fetchone()))
print("rows:", c.execute("select count(*) from techniques").fetchone()[0])
print("sample:", c.execute("select id, name, review_status, confidence from techniques").fetchall())
