# Fix for Duplicate Records During Table Copy

## Problem
When copying a table from one database to another using the command:
```
"please copy festival table from the [calendar2025 1 (1)(by karan).db] database and paste into [calender_hindi (1).db]"
```

The system was **appending** records instead of **replacing** them, causing duplicates:
- Source table: 136 records
- After copy: 272 records (136 × 2)

## Root Cause
The `_copy_rows_between_datastores` function was:
1. Creating the table if it didn't exist (correct)
2. Inserting rows directly without clearing existing data (incorrect)

This meant that if the table already existed with data, the new rows were appended, creating duplicates.

## Solution Implemented

### 1. Updated `operations.py` - `_copy_rows_between_datastores` function
**File**: `localdbai/ingest/services/operations.py`

Added a `DELETE FROM` statement before inserting new rows:

```python
# IMPORTANT: Delete existing data to prevent duplicates
# When user says "copy" or "paste", they mean replace, not append
logger.info(f"Deleting existing data from '{target_table}' to prevent duplicates")
target_conn.execute(f"DELETE FROM '{target_table}'")
target_conn.commit()
```

This ensures that:
- If the table is new → DELETE does nothing, INSERT adds new rows
- If the table exists → DELETE clears old data, INSERT adds fresh rows
- Result: Exactly 136 records, not 272

### 2. Updated LLM Prompt in `llm_client.py`
**File**: `localdbai/ingest/services/llm_client.py`

Enhanced the cross-database operation example to explicitly include DELETE:

```python
"Example for copying data between databases:\n"
"1. ATTACH DATABASE '/path/to/other.db' AS other_db;\n"
"2. CREATE TABLE IF NOT EXISTS main_table AS SELECT * FROM other_db.main_table WHERE 0;\n"
"3. DELETE FROM main_table;  -- IMPORTANT: Clear existing data to avoid duplicates\n"
"4. INSERT INTO main_table SELECT * FROM other_db.main_table WHERE ...;\n"
"5. DETACH DATABASE other_db;\n"
"CRITICAL: When user says 'copy' or 'paste' a table, they mean REPLACE existing data, not append.\n"
"Always DELETE existing records before INSERT to prevent duplicates.\n"
```

This guides the LLM to generate SQL that deletes before inserting.

## Testing

To verify the fix works:

1. **First copy** (table doesn't exist):
   - Source: 136 records
   - Target after copy: 136 records ✅

2. **Second copy** (table already exists):
   - Source: 136 records
   - Target before: 136 records
   - Target after copy: 136 records ✅ (not 272)

3. **Copy with filter**:
   - Source: 136 records
   - Filter: `WHERE month = 'January'` (assume 12 records)
   - Target after copy: 12 records ✅

## Benefits

1. **Idempotent Operations**: Running the same copy command multiple times produces the same result
2. **User Expectation**: "Copy and paste" naturally means "replace", not "append"
3. **Data Integrity**: No accidental duplicates
4. **Consistent Behavior**: Both LLM-generated SQL and programmatic transfers behave the same way

## Related Fixes

This fix complements the earlier database locking fix:
- **Locking fix**: Enabled WAL mode on attached databases to prevent "database is locked" errors
- **Duplicate fix**: Added DELETE before INSERT to prevent duplicate records

Together, these ensure smooth and correct cross-database table copying operations.
