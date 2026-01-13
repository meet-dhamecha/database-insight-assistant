import django
django.setup()

from localdbai.ingest.models import DataStore
from localdbai.ingest.services.db_connection import parse_connection_string, execute_query

ds = DataStore.objects.filter(name__icontains='Nirghosh').first()
if not ds:
    print("DataStore not found!")
    exit(1)

config = parse_connection_string(ds.connection_string)

# Test actual row count with COUNT(*)
queries = [
    ('Grids', 'SELECT COUNT(*) as cnt FROM "Grids"'),
    ('Grievance', 'SELECT COUNT(*) as cnt FROM "Grievance"'),
    ('GrievanceComments', 'SELECT COUNT(*) as cnt FROM "GrievanceComments"'),
]

print("Actual row counts (using COUNT(*)):")
for table_name, sql in queries:
    try:
        result = execute_query(config, sql)
        rows = result.get('rows', [])
        if rows:
            print(f"  {table_name}: {rows[0].get('cnt', 0)} rows")
        else:
            print(f"  {table_name}: No result")
    except Exception as e:
        print(f"  {table_name}: Error - {e}")

# Check pg_stat_user_tables
print("\nPostgreSQL statistics (pg_stat_user_tables):")
result = execute_query(config, "SELECT relname, n_live_tup FROM pg_stat_user_tables ORDER BY relname LIMIT 10")
for row in result.get('rows', []):
    print(f"  {row['relname']}: {row['n_live_tup']} live tuples")
