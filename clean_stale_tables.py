"""
Clean up stale TableProfile records that reference non-existent tables.
This script will:
1. Check each TableProfile record
2. Verify if the table actually exists in the database
3. Delete stale records that reference non-existent tables
"""
import os
import sys
import django
import sqlite3
from pathlib import Path

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'localdbai.settings')
django.setup()

from localdbai.ingest.models import DataStore, TableProfile

def clean_stale_table_profiles():
    """Remove TableProfile records for tables that don't exist in the database."""
    
    print("=" * 80)
    print("CLEANING STALE TABLE PROFILE RECORDS")
    print("=" * 80)
    
    all_datastores = DataStore.objects.all()
    total_cleaned = 0
    
    for datastore in all_datastores:
        print(f"\n📊 Checking datastore: {datastore.name} (ID: {datastore.id})")
        
        # Get the actual tables in the database file
        db_path = Path(datastore.db_file.path)
        if not db_path.exists():
            print(f"   ⚠️  Database file not found: {db_path}")
            continue
        
        # Connect to the database and get actual table list
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        actual_tables = {row[0] for row in cursor.fetchall()}
        conn.close()
        
        print(f"   Actual tables in database: {len(actual_tables)}")
        
        # Get TableProfile records for this datastore
        table_profiles = TableProfile.objects.filter(datastore=datastore)
        print(f"   TableProfile records: {table_profiles.count()}")
        
        # Find and delete stale records
        stale_count = 0
        for profile in table_profiles:
            if profile.table_name not in actual_tables:
                print(f"   ❌ STALE: '{profile.table_name}' - deleting...")
                profile.delete()
                stale_count += 1
                total_cleaned += 1
            else:
                print(f"   ✅ OK: '{profile.table_name}'")
        
        if stale_count > 0:
            print(f"   🧹 Cleaned {stale_count} stale records from this datastore")
        else:
            print(f"   ✨ No stale records found")
    
    print()
    print("=" * 80)
    print(f"CLEANUP COMPLETE - Removed {total_cleaned} stale TableProfile records")
    print("=" * 80)
    
    return total_cleaned

if __name__ == "__main__":
    try:
        cleaned = clean_stale_table_profiles()
        print(f"\n✅ Successfully cleaned {cleaned} stale records")
        print("\n💡 Refresh your browser to see the updated table list")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
