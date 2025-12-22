# How to Use the Fixed System

## What Was Fixed
The error `["detail":"no such table: final"]` has been resolved with the following improvements:

1. **LLM now knows your exact table names** - The AI gets a list of available tables in your database
2. **SQL validation before execution** - The system checks that all tables exist before running queries
3. **Better error messages** - If a table is referenced that doesn't exist, you'll see helpful information

## How to Use

### Step 1: Upload Your Database Files
You can upload:
- SQLite files (.sqlite, .db)
- CSV files (.csv)
- JSON files (.json)
- XML files (.xml)
- SQL script files (.sql)

All files are automatically converted to SQLite format.

### Step 2: Ask Questions About Your Data
Example questions that now work better:
- "Add all columns from tithi_2026.json to final.json"
- "Count records by month from the data"
- "Show me the top 10 records"
- "Merge tables and filter by date"

### Step 3: What Happens Behind the Scenes
1. Your question is sent to the AI with:
   - Exact list of available tables (e.g., 'tithi_2026', 'final_json')
   - Column names and types
   - Sample data from each table
   - Instructions to only use existing tables

2. The AI generates safe SQL that only references real tables

3. The system validates the SQL before execution:
   - Checks all table names exist
   - Provides helpful errors if they don't
   - Shows you available tables if something is wrong

4. Query executes and returns results

## Troubleshooting

### Error: "Table 'X' referenced in SQL does not exist"
**Solution:** The table name you're referring to doesn't exist. Check:
- Your uploaded database file names
- Click "View data" to see actual table names in your databases

### Best Practices to Avoid Errors

1. **Use clear, descriptive file names when uploading**
   - ✅ Good: `sales_2024.csv`, `customer_data.xlsx`
   - ❌ Bad: `final.csv`, `data.csv`, `result.xlsx`

2. **Reference table names exactly as shown**
   - Table names are the file name without extension
   - Special characters in filenames become underscores in table names
   - Example: `my-file.csv` becomes table `my_file`

3. **When asking questions, be specific about table names**
   - "Merge data from tithi_2026 and final_json"
   - "Count rows in customer_data"

4. **Check available tables**
   - Click "View data" on any database to see table names
   - The error message shows available tables if something goes wrong

## Example Queries That Work

If you have uploaded:
- `final.json` (contains: moon_id, tithi_id_1, date)
- `tithi_2026.json` (contains: moon_id, data, datewise)

You can ask:
- "Show me moon_id and tithi_id_1 from final with their datewise values"
- "Add the datewise column from tithi_2026 to final"
- "Count unique moon_id values in each table"

## Technical Details

### What Changed in the Code

**File: `localdbai/ingest/services/llm_client.py`**
- The LLM prompt now extracts and lists available table names
- Explicit instruction: "Never invent, create, or reference tables that do not exist"
- Recommendation to use CTEs (WITH clauses) for temporary results

**File: `localdbai/ingest/services/operations.py`**
- Added `_validate_plan_tables()` function
- Validates all table references in generated SQL before execution
- Provides detailed error messages with available table names

### How Validation Works

The system:
1. Reads your database files to get actual table names
2. Passes this to the AI in the prompt
3. AI generates SQL using only those table names
4. System scans the SQL for table references
5. Validates each reference exists
6. Shows helpful error if validation fails

## Still Having Issues?

If you still encounter errors:
1. Check the error message carefully - it shows available tables
2. Use the exact table name shown in "View data"
3. Avoid creating new tables with CREATE TABLE - use CTEs (WITH) instead
4. Try a simpler question first to test the system

For complex operations, the system can now properly handle them with the validation layer in place!
