"""
Comprehensive diagnostic script to check the festival table issue.
"""
import sqlite3
from pathlib import Path

# Database path
target_db = Path(r"C:\Users\admin\Documents\django_advance_concepts\localdbai\media\databases\084fc728-0fd4-430f-884c-1fbefad64641.sqlite")

print("=" * 80)
print("COMPREHENSIVE DATABASE DIAGNOSTIC")
print("=" * 80)

if not target_db.exists():
    print(f"❌ Database file not found: {target_db}")
    exit(1)

print(f"✅ Database file exists: {target_db}")
print()

# Connect and check tables
conn = sqlite3.connect(target_db)
cursor = conn.cursor()

# List ALL tables with their exact names
print("📋 ALL TABLES IN DATABASE:")
print("-" * 80)
cursor.execute("SELECT name, sql FROM sqlite_master WHERE type='table' ORDER BY name")
tables = cursor.fetchall()

festival_tables = []
for table_name, create_sql in tables:
    cursor.execute(f"SELECT COUNT(*) FROM '{table_name}'")
    count = cursor.fetchone()[0]
    
    # Check if this is a festival-related table
    if 'festival' in table_name.lower():
        festival_tables.append((table_name, count, create_sql))
        print(f"🎯 {table_name}: {count} rows *** FESTIVAL TABLE ***")
    else:
        print(f"   {table_name}: {count} rows")

print()
print("=" * 80)
print("FESTIVAL-RELATED TABLES ANALYSIS")
print("=" * 80)

if not festival_tables:
    print("❌ NO festival-related tables found!")
else:
    for table_name, count, create_sql in festival_tables:
        print(f"\n📊 Table: {table_name}")
        print(f"   Rows: {count}")
        print(f"   Schema:")
        print(f"   {create_sql}")
        
        # Get column info
        cursor.execute(f"PRAGMA table_info('{table_name}')")
        columns = cursor.fetchall()
        print(f"\n   Columns:")
        for col in columns:
            print(f"      - {col[1]} ({col[2]})")
        
        # Show sample data
        cursor.execute(f"SELECT * FROM '{table_name}' LIMIT 2")
        rows = cursor.fetchall()
        if rows:
            print(f"\n   Sample data (first 2 rows):")
            for i, row in enumerate(rows, 1):
                print(f"      Row {i}: {row}")

print()
print("=" * 80)
print("CHECKING FOR EXACT TABLE NAME MATCHES")
print("=" * 80)

# Check for exact matches
test_names = ['festival', 'Festival', 'FESTIVAL', 'festival1', 'festival ']
for test_name in test_names:
    cursor.execute(f"SELECT name FROM sqlite_master WHERE type='table' AND name=?", (test_name,))
    result = cursor.fetchone()
    if result:
        print(f"✅ Found exact match: '{test_name}'")
    else:
        print(f"❌ No match for: '{test_name}'")

conn.close()

print()
print("=" * 80)
print("DIAGNOSIS COMPLETE")
print("=" * 80)
