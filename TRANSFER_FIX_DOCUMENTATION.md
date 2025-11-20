# Cross-Database Transfer Fix

## Problem Summary

When copying tables between databases, the operation was failing with **0 rows transferred** and both source and target pointing to the same database.

### Root Cause

**Field Name Mismatch** between LLM output and code expectations:

| Component | Field Names Used |
|-----------|-----------------|
| **LLM Output** (old) | `source_datastore_id`, `target_datastore_id` ❌ |
| **Code Expects** | `source_datastore`, `target_datastore` ✅ |

### What Was Happening

In `operations.py` lines 380-381:
```python
source_id = step.get("source_datastore") or str(primary.id)
target_id = step.get("target_datastore") or str(primary.id)
```

When the LLM generated `source_datastore_id` and `target_datastore_id`:
- `step.get("source_datastore")` returned `None` → defaulted to `primary.id`
- `step.get("target_datastore")` returned `None` → defaulted to `primary.id`
- **Result**: Both source and target were the same database!

### Example of the Bug

**User Request:**
```
Copy 'festival' table from 'calendar2025 1 (1)(by karan).db' to 'calender_hindi (1).db'
```

**LLM Generated (WRONG):**
```json
{
  "transfer_steps": [{
    "source_datastore_id": "79337a4a-bf62-42c3-b96c-8de6857db166",
    "target_datastore_id": "084fc728-0fd4-430f-884c-1fbefad64641",
    ...
  }]
}
```

**Result Returned:**
```json
{
  "transfers": [{
    "source": "084fc728-0fd4-430f-884c-1fbefad64641",  // ❌ Same!
    "target": "084fc728-0fd4-430f-884c-1fbefad64641",  // ❌ Same!
    "rows_transferred": 0
  }]
}
```

## Solution

### Changes Made

#### 1. Updated LLM Prompt (`llm_client.py`)

Added explicit field name specification:

```python
"Each transfer_step must have these EXACT field names:\n"
"  - source_datastore: UUID of source database (use datastore IDs from metadata)\n"
"  - target_datastore: UUID of target database (use datastore IDs from metadata)\n"
"  - source_table: name of source table\n"
"  - target_table: name of target table\n"
"  - filter_sql: optional WHERE clause filter (without 'WHERE' keyword)\n"
"  - description: human-readable description of the transfer\n"
```

#### 2. Added Debug Logging (`operations.py`)

Added logging to help troubleshoot future issues:

```python
logger.info(
    f"Transfer step: source_id={source_id}, target_id={target_id}, "
    f"source_table={source_table}, target_table={target_table}, "
    f"primary_id={primary.id}, step_keys={list(step.keys())}"
)
```

### Expected Behavior After Fix

**LLM Should Generate (CORRECT):**
```json
{
  "transfer_steps": [{
    "source_datastore": "79337a4a-bf62-42c3-b96c-8de6857db166",
    "target_datastore": "084fc728-0fd4-430f-884c-1fbefad64641",
    "source_table": "festival",
    "target_table": "festival",
    "description": "Copy festival table"
  }]
}
```

**Result Should Be:**
```json
{
  "transfers": [{
    "source": "79337a4a-bf62-42c3-b96c-8de6857db166",  // ✅ Correct source
    "target": "084fc728-0fd4-430f-884c-1fbefad64641",  // ✅ Correct target
    "rows_transferred": <actual_count>
  }]
}
```

## Testing

Run the test script to verify:
```bash
python test_transfer_fix.py
```

## Next Steps

1. **Test the fix** by making a new cross-database copy request
2. **Monitor logs** to ensure the correct field names are being used
3. **Verify** that rows are actually transferred between databases

## Files Modified

- `localdbai/ingest/services/llm_client.py` - Updated prompt with explicit field names
- `localdbai/ingest/services/operations.py` - Added debug logging
- `test_transfer_fix.py` - Test script to demonstrate the fix
