"""
Test script to verify automatic cleanup on DataStore deletion.

This script:
1. Creates a test SQLite database
2. Uploads it via the API
3. Verifies files are created
4. Deletes the datastore
5. Verifies all files are cleaned up

Run this script with Django shell:
    python manage.py shell < test_cleanup.py

Or manually in Django shell:
    exec(open('test_cleanup.py').read())
"""

import os
import sqlite3
import tempfile
from pathlib import Path
from django.core.files.uploadedfile import SimpleUploadedFile
from localdbai.ingest.models import DataStore
from localdbai.ingest.services.operations import ingest_sqlite

print("=" * 60)
print("Testing Automatic Cleanup Feature")
print("=" * 60)

# Step 1: Create a test SQLite database
print("\n[1/5] Creating test SQLite database...")
with tempfile.NamedTemporaryFile(mode='wb', suffix='.db', delete=False) as tmp:
    tmp_path = tmp.name
    
conn = sqlite3.connect(tmp_path)
cursor = conn.cursor()
cursor.execute("""
    CREATE TABLE test_users (
        id INTEGER PRIMARY KEY,
        name TEXT,
        email TEXT
    )
""")
cursor.execute("INSERT INTO test_users (name, email) VALUES ('Alice', 'alice@test.com')")
cursor.execute("INSERT INTO test_users (name, email) VALUES ('Bob', 'bob@test.com')")
conn.commit()
conn.close()

print(f"✓ Created test database: {tmp_path}")

# Step 2: Upload via ingest_sqlite
print("\n[2/5] Uploading database...")
with open(tmp_path, 'rb') as f:
    uploaded_file = SimpleUploadedFile(
        name='test_cleanup.db',
        content=f.read(),
        content_type='application/x-sqlite3'
    )

datastore = ingest_sqlite(uploaded_file)
print(f"✓ Uploaded as DataStore ID: {datastore.id}")
print(f"  Name: {datastore.name}")
print(f"  Collection: {datastore.embedding_collection}")

# Step 3: Verify files exist
print("\n[3/5] Verifying files were created...")
db_file_path = Path(datastore.db_file.path)
qdrant_base = Path("storage/qdrant")

print(f"  Database file: {db_file_path}")
print(f"  Exists: {db_file_path.exists()}")

if qdrant_base.exists():
    collections = list(qdrant_base.glob("*"))
    print(f"  Qdrant collections: {len(collections)}")
else:
    print(f"  Qdrant directory: {qdrant_base} (not found - using Docker container)")


table_count = datastore.tables.count()
operation_count = datastore.operations.count()
print(f"  TableProfile records: {table_count}")
print(f"  OperationLog records: {operation_count}")

# Step 4: Delete the datastore
print("\n[4/5] Deleting DataStore...")
print(f"  Triggering delete for ID: {datastore.id}")

# Store info before deletion
db_file_path_str = str(db_file_path)
collection_name = datastore.embedding_collection

# This should trigger the cleanup signal
datastore.delete()
print("✓ DataStore.delete() called")

# Step 5: Verify cleanup
print("\n[5/5] Verifying cleanup...")

# Check database file
db_exists = Path(db_file_path_str).exists()
print(f"  Database file exists: {db_exists}")
if not db_exists:
    print("  ✓ Database file successfully deleted")
else:
    print("  ✗ WARNING: Database file still exists!")

# Check if datastore record is gone
try:
    DataStore.objects.get(id=datastore.id)
    print("  ✗ WARNING: DataStore record still exists!")
except DataStore.DoesNotExist:
    print("  ✓ DataStore record successfully deleted")

# Cleanup temp file
try:
    os.unlink(tmp_path)
except:
    pass

print("\n" + "=" * 60)
print("Test Complete!")
print("=" * 60)
print("\nCheck the Django logs for detailed cleanup messages.")
print("Look for lines starting with:")
print("  - 'Starting cleanup for DataStore...'")
print("  - '✓ Deleted database file...'")
print("  - '✓ Deleted embedding collection...'")
print("  - 'Cleanup completed for DataStore...'")
