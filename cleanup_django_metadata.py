"""
Check what Django's TableProfile models think is in the database.
Run with: python manage.py shell
"""
from localdbai.ingest.models import DataStore, TableProfile

target_id = "084fc728-0fd4-430f-884c-1fbefad64641"

try:
    datastore = DataStore.objects.get(id=target_id)
    print(f"Datastore: {datastore.name}")
    print(f"ID: {datastore.id}")
    print()
    
    # Get all tables Django thinks exist
    tables = TableProfile.objects.filter(datastore=datastore).order_by('table_name')
    
    print(f"Django TableProfile records ({tables.count()} total):")
    for table in tables:
        print(f"  - {table.table_name}: {table.row_count} rows")
    
    # Check for festival specifically
    festival_tables = TableProfile.objects.filter(datastore=datastore, table_name__icontains='festival')
    
    if festival_tables.exists():
        print(f"\nFestival-related tables in Django:")
        for table in festival_tables:
            print(f"  - ID: {table.id}")
            print(f"    Name: {table.table_name}")
            print(f"    Rows: {table.row_count}")
            print(f"    Created: {table.created_at}")
            print()
            
            # Delete these stale records
            print(f"Deleting stale TableProfile record for '{table.table_name}'...")
            table.delete()
            print("✅ Deleted")
    else:
        print("\nNo festival tables in Django")
        
except DataStore.DoesNotExist:
    print(f"Datastore {target_id} not found")
