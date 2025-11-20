"""
Verify that the festival table was created in the target database.
"""
import sqlite3
from pathlib import Path

# Database paths
target_db = Path(r"C:\Users\admin\Documents\django_advance_concepts\localdbai\media\databases\084fc728-0fd4-430f-884c-1fbefad64641.sqlite")

print("=" * 70)
print("CHECKING TARGET DATABASE: calender_hindi (1).db")
print("=" * 70)

if not target_db.exists():
    print(f"❌ Database file not found: {target_db}")
    exit(1)

print(f"✅ Database file exists: {target_db}")
print()

# Connect and check tables
conn = sqlite3.connect(target_db)
cursor = conn.cursor()

# List all tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
tables = cursor.fetchall()

print(f"📋 Tables in database ({len(tables)} total):")
for table in tables:
    table_name = table[0]
    cursor.execute(f"SELECT COUNT(*) FROM '{table_name}'")
    count = cursor.fetchone()[0]
    print(f"  - {table_name}: {count} rows")

print()

# Check specifically for festival table
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='festival'")
festival_exists = cursor.fetchone()

if festival_exists:
    print("✅ 'festival' table EXISTS in target database!")
    
    # Get row count
    cursor.execute("SELECT COUNT(*) FROM festival")
    count = cursor.fetchone()[0]
    print(f"   Total rows: {count}")
    
    # Show sample data
    cursor.execute("SELECT * FROM festival LIMIT 3")
    rows = cursor.fetchall()
    
    if rows:
        print(f"\n📊 Sample data (first 3 rows):")
        # Get column names
        cursor.execute("PRAGMA table_info(festival)")
        columns = [col[1] for col in cursor.fetchall()]
        print(f"   Columns: {', '.join(columns)}")
        
        for i, row in enumerate(rows, 1):
            print(f"   Row {i}: {row}")
else:
    print("❌ 'festival' table NOT FOUND in target database")

conn.close()

print()
print("=" * 70)
