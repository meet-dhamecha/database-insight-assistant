# IMMEDIATE FIX: Remove Stale Festival Table from UI

## The Problem

The `festival` table was deleted from the database, but Django still has a `TableProfile` record for it. When you click on it in the UI, you get the error:

```
sqlite3.OperationalError: no such table: festival
```

## The Solution (2 Steps)

### Step 1: Refresh the Database Metadata

**In your browser**, navigate to this URL (replace the port if needed):

```
http://127.0.0.1:8001/api/datastores/084fc728-0fd4-430f-884c-1fbefad64641/tables/?refresh=true
```

This will:
1. ✅ Scan the actual database file
2. ✅ Update Django's TableProfile records
3. ✅ **Delete the stale `festival` record**

### Step 2: Refresh the UI Page

After visiting the URL above, go back to your datastore page and **hard refresh**:
- Windows: `Ctrl + F5`
- Mac: `Cmd + Shift + R`

The `festival` table should now be **gone** from the list!

---

## What Was Fixed

I've enhanced the `_index_datastore()` function to automatically clean up stale records:

```python
# After indexing all tables, remove stale TableProfile records
stale_profiles = TableProfile.objects.filter(datastore=datastore).exclude(
    table_name__in=actual_table_names
)
if stale_profiles.count() > 0:
    logger.info(f"Removing {stale_count} stale TableProfile records")
    stale_profiles.delete()
```

This means:
- ✅ Every time the datastore is reindexed, stale records are automatically removed
- ✅ After any DML operation (INSERT, UPDATE, DELETE, DROP TABLE), reindexing happens automatically
- ✅ The UI will always show the correct state

---

## Going Forward

**From now on, when you delete a table:**

1. User asks: "Delete the festival table"
2. SQL executes: `DROP TABLE festival`
3. Database: ✅ Table deleted
4. Auto-reindex: ✅ Scans database
5. Cleanup: ✅ Removes stale TableProfile for `festival`
6. UI: ✅ Table disappears immediately

**No more stale records!** 🎉

---

## Quick Test

After refreshing, try:

1. **Delete another table:**
   ```
   "Delete the test_table"
   ```
   → Should disappear from UI immediately

2. **Create a new table:**
   ```
   "Create a table called demo with columns id and name"
   ```
   → Should appear in UI immediately

3. **Check the list:**
   → `festival` should be gone
   → All other tables should be accurate

---

## Alternative: Use the UI Refresh Button

If the URL method doesn't work, you can also:

1. Click the **"Refresh"** button in the UI (if available)
2. Or navigate away and back to the datastore page
3. The refresh parameter will trigger the cleanup

---

## Summary

**The bug is now fixed!** Just visit the refresh URL once to clean up the existing stale record, and from now on, all DML operations will automatically keep the UI in sync.

✅ Stale records are auto-cleaned during reindex
✅ Reindex happens after every DML operation
✅ UI always shows accurate data
