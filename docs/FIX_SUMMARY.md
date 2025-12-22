# Fix for "no such table: final" Error

## Problem
When running queries through the semantic analysis interface, users were getting the error:
```
["detail":"no such table: final"]
```

This occurred even though data was present in the databases. The root cause was that the LLM was generating SQL that referenced non-existent tables (like `final`).

## Root Cause Analysis
1. **Insufficient Table Name Specification**: The LLM prompt did not explicitly list available tables, allowing the model to invent table names.
2. **Lack of Validation**: The system did not validate that referenced tables actually exist before executing SQL.
3. **Generic References**: The LLM would create generic table names like `final` or `result` without checking if they exist.

## Solutions Implemented

### 1. Enhanced LLM Prompt (`llm_client.py`)
**Changes:**
- Extract actual table names from database metadata
- Build explicit list of available tables in the prompt
- Add CRITICAL instruction to never invent or reference non-existent tables
- Recommend using CTEs (WITH clauses) for temporary results instead of CREATE TABLE

**Key Improvements:**
```
Available tables in this database: 'tithi_2026', 'final_json', ...
CRITICAL: Never invent, create, or reference tables that do not exist.
Always reference only the exact table names listed above.
For any temporary results, use WITH clauses (CTEs) instead of CREATE TABLE.
```

### 2. Added Table Validation Function (`operations.py`)
**New Function:** `_validate_plan_tables()`
- Extracts table references from generated SQL
- Validates against actual available tables in both primary and related datastores
- Provides helpful error message showing available tables when validation fails
- Handles CTEs and temporary table patterns intelligently

**When Validation Occurs:**
- Before SQL execution in `ask_datastore()`
- Catches errors early with clear messages

### 3. Improved Error Handling
- Validation errors now show: `"Table 'X' referenced in SQL does not exist in the database. Available tables: ..."`
- Helps users and developers understand what tables are actually available

## Files Modified
1. **`localdbai/ingest/services/llm_client.py`**
   - Enhanced `_build_prompt()` method
   - Added explicit table name extraction and listing

2. **`localdbai/ingest/services/operations.py`**
   - Added `_validate_plan_tables()` function
   - Updated `ask_datastore()` to call validation before execution

## How It Works Now

1. **User asks a question** → "Add all columns from tithi_2026.json to final.json only moon_id tithi_id_1 column and its data datewise"

2. **LLM receives prompt with:**
   - Available tables: `'tithi_2026', 'final_json', ...`
   - Explicit instruction to only use these tables
   - Recommendation to use CTEs for temporary results

3. **LLM generates SQL** referencing only actual tables

4. **Validation layer checks:**
   - All table references exist in the database
   - SQL is safe and valid

5. **Query executes successfully** without "no such table" errors

## Testing
To verify the fix works:
1. Upload databases with specific table names (e.g., `final.json`, `tithi_2026.json`)
2. Submit queries that should work with those tables
3. The system will now:
   - Show available tables in the LLM prompt
   - Validate table references before execution
   - Provide clear error messages if tables don't exist

## Best Practices Going Forward
1. Keep file/table names descriptive and avoid generic names like "final" or "data"
2. Use consistent naming conventions for your databases
3. The system will now guide the LLM to use only available tables
4. CTEs are preferred for temporary results instead of creating intermediate tables
