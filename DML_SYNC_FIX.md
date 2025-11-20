# DML Operations Not Reflecting in UI - FIXED

## Problem Statement

**User reported:** "Every time we perform the DML operation but when i see the result by entering in the database its not any change as per the user expectation"

### Symptoms
1. User executes DML operations (INSERT, UPDATE, DELETE, DROP TABLE, CREATE TABLE)
2. Operation appears to succeed (no errors)
3. **But the UI still shows the old state**
4. Database file actually HAS the changes, but UI doesn't reflect them

### Example
- User tries to DELETE the `festival` table
- Operation returns success
- UI still shows the `festival` table exists
- Clicking on the table shows error: "no such table: festival1" (Django metadata is stale)

## Root Cause

### The Flow Was:
1. ✅ User asks question → LLM generates SQL plan
2. ✅ SQL is executed via `execute_statements()` 
3. ✅ Changes are committed to SQLite database file
4. ❌ **Django's `TableProfile` models are NOT updated**
5. ❌ **UI continues to show old metadata**

### The Missing Step

In `operations.py`, the `ask_datastore()` function:
- Executed the SQL plan
- Saved results to `OperationLog`
- **BUT DID NOT REINDEX** the datastore

This meant:
- Physical database file was updated ✅
- Django's ORM models were stale ❌
- UI showed outdated information ❌

## The Fix

### Added Automatic Reindexing

In `operations.py` line ~194, added:

```python
results = _execute_plan(datastore, plan, related_ids)

# CRITICAL: Reindex the datastore after executing SQL to keep Django models in sync
# This ensures the UI reflects any schema or data changes
sql_statements = plan.get("sql")
if sql_statements:
    logger.info(f"Reindexing datastore {datastore.id} after SQL execution to sync Django models")
    _index_datastore(datastore, Path(datastore.db_file.path))
```

### What This Does

1. **After SQL execution**, checks if any SQL statements were run
2. **Calls `_index_datastore()`** which:
   - Scans the actual SQLite database file
   - Gets current table list and schemas
   - Updates/creates `TableProfile` records in Django
   - Updates row counts
   - Refreshes embeddings
3. **Django models now match reality**
4. **UI shows correct state**

## Impact

### Before Fix ❌
```
User: "Delete festival table"
→ SQL: DROP TABLE festival
→ Database: ✅ Table deleted
→ Django: ❌ Still has TableProfile for festival
→ UI: ❌ Shows festival table (stale)
→ User clicks festival: ❌ Error "no such table"
```

### After Fix ✅
```
User: "Delete festival table"
→ SQL: DROP TABLE festival
→ Database: ✅ Table deleted
→ Reindex: ✅ Django models updated
→ UI: ✅ Festival table removed from list
→ User: ✅ Sees correct state immediately
```

## Testing

### Test Case 1: DROP TABLE
```
1. Ask: "Delete the festival table"
2. Verify: Table disappears from UI immediately
3. Verify: Database file doesn't have the table
```

### Test Case 2: CREATE TABLE
```
1. Ask: "Create a new table called test_table with columns id and name"
2. Verify: New table appears in UI immediately
3. Verify: Can click on table and see schema
```

### Test Case 3: INSERT/UPDATE
```
1. Ask: "Insert 10 new rows into table X"
2. Verify: Row count updates in UI immediately
3. Verify: Can see new rows when browsing table
```

### Test Case 4: Cross-Database Copy
```
1. Ask: "Copy table X from DB A to DB B"
2. Verify: Table appears in DB B immediately
3. Verify: Row count is correct
```

## Files Modified

1. **`operations.py`** - Added auto-reindexing after SQL execution
2. **`operations.py`** - Added auto-reindexing after transfer operations (already done)

## Related Fixes

This fix works together with the previous fix for cross-database transfers:
- Transfer operations also trigger reindexing (line ~409)
- Both SQL execution and transfers now keep Django in sync

## Performance Note

Reindexing does add a small overhead (scanning the database), but:
- Only happens when SQL is actually executed
- Ensures data consistency
- Prevents user confusion
- Worth the trade-off for correctness

## Going Forward

**All DML operations will now immediately reflect in the UI:**
- ✅ INSERT → row counts update
- ✅ UPDATE → data refreshes
- ✅ DELETE → row counts update
- ✅ DROP TABLE → table disappears from UI
- ✅ CREATE TABLE → table appears in UI
- ✅ ALTER TABLE → schema updates
- ✅ Cross-database copy → tables appear immediately
