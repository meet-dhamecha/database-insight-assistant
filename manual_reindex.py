"""
Manually trigger a reindex of the target datastore to update Django models.
"""
import os
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'localdbai.settings')
django.setup()

from localdbai.ingest.models import DataStore
from localdbai.ingest.services.operations import reindex_datastore

# Target datastore ID
target_id = "084fc728-0fd4-430f-884c-1fbefad64641"

print("=" * 70)
print("REINDEXING TARGET DATASTORE")
print("=" * 70)

try:
    datastore = DataStore.objects.get(id=target_id)
    print(f"✅ Found datastore: {datastore.name}")
    print(f"   ID: {datastore.id}")
    print(f"   File: {datastore.db_file.path}")
    
    print("\n🔄 Reindexing datastore...")
    reindex_datastore(datastore)
    
    print("✅ Reindexing complete!")
    
    # Show updated tables
    print(f"\n📋 Tables after reindex:")
    tables = datastore.tables.all()
    for table in tables:
        print(f"   - {table.table_name}: {table.row_count} rows")
    
    # Check for festival table specifically
    festival_table = datastore.tables.filter(table_name='festival').first()
    if festival_table:
        print(f"\n✅ 'festival' table found in Django models!")
        print(f"   Row count: {festival_table.row_count}")
    else:
        print(f"\n❌ 'festival' table NOT found in Django models")
    
except DataStore.DoesNotExist:
    print(f"❌ Datastore with ID {target_id} not found")
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()

print("=" * 70)
