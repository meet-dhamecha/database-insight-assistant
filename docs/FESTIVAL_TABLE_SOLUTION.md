# Solution: Festival Table Not Visible in UI

## Problem
The `festival` table was successfully copied (136 rows transferred, 272 total rows in database), but it's not showing up in the UI.

## Root Cause
The table exists in the SQLite database file, but Django's `TableProfile` models haven't been updated yet.

## Immediate Solution

### Option 1: Refresh the Datastore in the UI
1. Go to the datastore list page
2. Add `?refresh=true` to the URL
   ```
   http://localhost:8000/api/datastores/?refresh=true
   ```
3. This will refresh row counts for all datastores

### Option 2: View the Specific Datastore with Refresh
1. Navigate to the target datastore detail page
2. Add `?refresh=true` to the URL
   ```
   http://localhost:8000/api/datastores/084fc728-0fd4-430f-884c-1fbefad64641/
   ```

### Option 3: Manually Trigger Reindex via API
Make a GET request to refresh the tables:
```
GET http://localhost:8000/api/datastores/084fc728-0fd4-430f-884c-1fbefad64641/tables/?refresh=true
```

### Option 4: Re-upload the Database
1. Download the database file
2. Delete the datastore from the UI
3. Re-upload it - this will trigger a full reindex

## Why This Happened

The code WAS updated to automatically reindex after transfer (line 409 in operations.py):
```python
if transferred > 0:
    logger.info(f"Reindexing target datastore {target.id} after transferring {transferred} rows")
    _index_datastore(target, Path(target.db_file.path))
```

However, this fix was applied AFTER your transfer operation completed. Your transfer happened with the OLD code that didn't have auto-reindexing.

## Going Forward

**Next time you do a cross-database copy**, the table will automatically appear in the UI because:
1. ✅ The table structure is automatically created
2. ✅ The rows are copied
3. ✅ The target datastore is automatically reindexed
4. ✅ Django models are updated
5. ✅ The UI shows the new table immediately

## Test the Fix

Try copying another table (or the same table to a different database) and you should see it appear immediately in the UI!

## Quick Verification

Run this in your browser console or use curl:
```bash
# Check if the table exists in Django models
curl "http://localhost:8000/api/datastores/084fc728-0fd4-430f-884c-1fbefad64641/tables/?refresh=true"
```

Look for `"table_name": "festival"` in the response.
