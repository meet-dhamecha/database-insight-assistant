"""
Simple check for festival table.
"""
import sqlite3
from pathlib import Path

target_db = Path(r"C:\Users\admin\Documents\django_advance_concepts\localdbai\media\databases\084fc728-0fd4-430f-884c-1fbefad64641.sqlite")

conn = sqlite3.connect(target_db)
cursor = conn.cursor()

# List ALL tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%festival%'")
tables = cursor.fetchall()

print("Festival-related tables:")
for table in tables:
    print(f"  - '{table[0]}'")

# Try to delete festival table
if tables:
    for table in tables:
        table_name = table[0]
        print(f"\nDeleting table: '{table_name}'")
        try:
            cursor.execute(f"DROP TABLE IF EXISTS '{table_name}'")
            conn.commit()
            print(f"✅ Successfully deleted '{table_name}'")
        except Exception as e:
            print(f"❌ Error deleting '{table_name}': {e}")
else:
    print("No festival tables found")

conn.close()
