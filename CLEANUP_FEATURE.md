# Automatic Cleanup on DataStore Deletion

## Overview
When you delete a DataStore through the API or Django admin, the system now **automatically cleans up all associated resources** to prevent orphaned files and wasted disk space.

## What Gets Cleaned Up

### 1. **Physical Database File** 📁
- **Location:** `media/databases/{datastore_id}.sqlite`
- **Action:** File is permanently deleted from disk
- **Benefit:** Frees up storage space

### 2. **ChromaDB Embedding Collection** 🔍
- **Location:** `storage/chroma/{collection_name}/`
- **Action:** Entire embedding collection is removed
- **Benefit:** Prevents ChromaDB bloat and maintains index integrity

### 3. **Related Database Records** 🗄️
- **TableProfile records:** Automatically deleted (CASCADE)
- **OperationLog records:** Cleaned up (previously orphaned with SET_NULL)
- **Benefit:** Maintains database consistency

## Implementation Details

### Architecture: Django Signals
We use Django's `pre_delete` signal to trigger cleanup **before** the database record is deleted.

**File:** `localdbai/ingest/signals.py`

```python
@receiver(pre_delete, sender=DataStore)
def cleanup_datastore_files(sender, instance, **kwargs):
    # Cleanup happens automatically here
```

### Registration
The signal is registered in `apps.py`:

```python
class IngestConfig(AppConfig):
    def ready(self):
        import localdbai.ingest.signals  # Registers the signal
```

## Usage

### Via API
```bash
DELETE /api/datastores/{id}/delete/
```

**Response (Success):**
```json
{
  "message": "DataStore 'my_database' and all associated resources have been deleted.",
  "deleted_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

**Response (Error):**
```json
{
  "error": "Failed to delete datastore",
  "detail": "Permission denied: file is locked"
}
```

### Via Django Admin
Simply click "Delete" on any DataStore object. The cleanup happens automatically.

### Via Django Shell
```python
from localdbai.ingest.models import DataStore

datastore = DataStore.objects.get(id="your-id")
datastore.delete()  # Cleanup happens automatically
```

## Logging

All cleanup operations are logged for audit purposes:

```
INFO: Starting cleanup for DataStore 550e8400-e29b-41d4-a716-446655440000 (my_database)
INFO: ✓ Deleted database file: /path/to/media/databases/550e8400.sqlite
INFO: ✓ Deleted embedding collection: datastore-550e8400
INFO: ✓ Deleted 15 orphaned operation log(s)
INFO: Cleanup completed for DataStore 550e8400
```

## Error Handling

The cleanup is **fault-tolerant**:
- If file deletion fails (e.g., file already gone), it logs a warning and continues
- If ChromaDB deletion fails, it logs an error and continues
- The database record is still deleted even if cleanup partially fails
- All errors are logged with full stack traces for debugging

## Benefits

### 1. **Privacy & Compliance** 🔒
- When a user deletes a database, it's truly gone
- Meets GDPR "right to be forgotten" requirements

### 2. **Disk Space Management** 💾
- No orphaned files accumulating over time
- ChromaDB storage stays clean

### 3. **Data Integrity** ✅
- Database state matches file system state
- No confusion about what exists vs. what's accessible

### 4. **Professional UX** 🎯
- "Delete" means complete removal, as users expect
- Clear confirmation messages

## Testing the Feature

### 1. Upload a test database
```bash
curl -X POST http://localhost:8000/api/datastores/upload/ \
  -F "files=@test.db"
```

### 2. Note the returned ID
```json
{
  "datastores": [{
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "name": "test"
  }]
}
```

### 3. Verify files exist
- Check `media/databases/550e8400-e29b-41d4-a716-446655440000.sqlite`
- Check `storage/chroma/` for the collection

### 4. Delete the datastore
```bash
curl -X DELETE http://localhost:8000/api/datastores/550e8400-e29b-41d4-a716-446655440000/delete/
```

### 5. Verify cleanup
- Database file should be gone
- ChromaDB collection should be removed
- Check logs for cleanup confirmation

## Troubleshooting

### Issue: "File is locked" error
**Cause:** Database file is still open in another process
**Solution:** Ensure no active queries are running on the datastore

### Issue: ChromaDB collection not deleted
**Cause:** ChromaDB client connection issue
**Solution:** Check ChromaDB logs and ensure the service is running

### Issue: OperationLogs still exist
**Cause:** Signal didn't fire (rare)
**Solution:** Manually run cleanup or check that signals are registered

## Future Enhancements

### Soft Delete (Trash/Recycle Bin)
Add a grace period before permanent deletion:
```python
# Future feature
datastore.soft_delete()  # Marks as deleted, keeps files for 30 days
datastore.hard_delete()  # Permanent deletion with cleanup
```

### Bulk Delete Optimization
For deleting multiple datastores at once:
```python
# Future feature
DataStore.objects.filter(uploaded_at__lt=cutoff_date).delete()
# Signals fire for each one automatically
```

## Related Files

- **Signal Handler:** `localdbai/ingest/signals.py`
- **App Config:** `localdbai/ingest/apps.py`
- **Delete View:** `localdbai/ingest/api_views.py` (DataStoreDeleteView)
- **Models:** `localdbai/ingest/models.py`

## Summary

✅ **Automatic cleanup is now active!**

Every time a DataStore is deleted, the system automatically:
1. Removes the physical database file
2. Deletes the ChromaDB embedding collection
3. Cleans up orphaned operation logs
4. Logs all actions for audit trail

No manual intervention required. Just delete and forget! 🚀
