# LLM Schema Relationships Fix

**Date:** December 19, 2025  
**Issue:** AI/LLM cannot understand table relationships and fails to generate JOIN queries

---

## 🚨 Original Problem

When asking the AI questions that span multiple tables (e.g., "how many contacts for Shedubhar village"), the LLM responded:

> "The 'Contacts' table does not have a direct column (like 'VillageId' or 'VillageName') that links it to the 'Village' table. Therefore, I cannot determine the number of contacts..."

**Root Cause:** The LLM was not receiving foreign key relationship information in its context, making it impossible to understand how tables connect.

---

## 🔍 Investigation

### What Was Missing

| Component | Before | After |
|-----------|--------|-------|
| SQLite `fetch_table_schema` | No FK extraction | Extracts via `PRAGMA foreign_key_list` |
| SQLite `describe_database` | No FK data | Includes FK in table profiles |
| MSSQL/MySQL/PostgreSQL | No FK function | New `get_foreign_keys()` function |
| LLM Context | Only table names + columns | Now includes relationships |
| LLM Prompt | No JOIN guidance | Explicit FK relationship instructions |

---

## 🛠️ Solution Implementation

### 1. SQLite Foreign Key Extraction

**File:** `localdbai/ingest/services/sqlite_inspector.py`

```python
def fetch_table_schema(conn: sqlite3.Connection, table_name: str) -> Dict[str, Any]:
    # ... existing code ...
    
    # NEW: Extract foreign key relationships
    fk_cursor = conn.execute(f"PRAGMA foreign_key_list('{table_name}')")
    foreign_keys = []
    for fk in fk_cursor.fetchall():
        foreign_keys.append({
            "id": fk[0],
            "seq": fk[1],
            "table": fk[2],      # Referenced table
            "from": fk[3],       # Column in this table
            "to": fk[4],         # Column in referenced table
            "on_update": fk[5],
            "on_delete": fk[6],
            "match": fk[7],
        })
    
    return {
        "table": table_name,
        "schema_sql": schema_sql,
        "columns": columns,
        "indexes": indexes,
        "foreign_keys": foreign_keys,  # NEW
    }
```

### 2. Online Database Foreign Key Extraction

**File:** `localdbai/ingest/services/db_connection.py`

Added new function `get_foreign_keys()` that supports:

```python
def get_foreign_keys(config: Dict[str, Any], datastore_id: str = "") -> List[Dict[str, Any]]:
    """Get all foreign key relationships for PostgreSQL, MySQL, and MSSQL."""
    
    # PostgreSQL - uses information_schema
    # MySQL - uses KEY_COLUMN_USAGE
    # MSSQL - uses sys.foreign_keys and sys.foreign_key_columns
    
    # Returns list of:
    # {
    #     'table_name': 'Contacts',
    #     'column_name': 'VillageId',
    #     'referenced_table': 'Village',
    #     'referenced_column': 'Id',
    #     'constraint_name': 'FK_Contacts_Village'
    # }
```

**SQL Queries Used:**

#### MSSQL:
```sql
SELECT
    tp.name AS table_name,
    cp.name AS column_name,
    tr.name AS referenced_table,
    cr.name AS referenced_column,
    fk.name AS constraint_name
FROM sys.foreign_keys AS fk
INNER JOIN sys.foreign_key_columns AS fkc ON fk.object_id = fkc.constraint_object_id
INNER JOIN sys.tables AS tp ON fkc.parent_object_id = tp.object_id
INNER JOIN sys.columns AS cp ON fkc.parent_object_id = cp.object_id AND fkc.parent_column_id = cp.column_id
INNER JOIN sys.tables AS tr ON fkc.referenced_object_id = tr.object_id
INNER JOIN sys.columns AS cr ON fkc.referenced_object_id = cr.object_id AND fkc.referenced_column_id = cr.column_id
ORDER BY tp.name, cp.name
```

#### MySQL:
```sql
SELECT
    TABLE_NAME as table_name,
    COLUMN_NAME as column_name,
    REFERENCED_TABLE_NAME as referenced_table,
    REFERENCED_COLUMN_NAME as referenced_column,
    CONSTRAINT_NAME as constraint_name
FROM information_schema.KEY_COLUMN_USAGE
WHERE TABLE_SCHEMA = 'your_database'
AND REFERENCED_TABLE_NAME IS NOT NULL
```

#### PostgreSQL:
```sql
SELECT
    tc.table_name,
    kcu.column_name,
    ccu.table_name AS referenced_table,
    ccu.column_name AS referenced_column,
    tc.constraint_name
FROM information_schema.table_constraints AS tc
JOIN information_schema.key_column_usage AS kcu ON tc.constraint_name = kcu.constraint_name
JOIN information_schema.constraint_column_usage AS ccu ON ccu.constraint_name = tc.constraint_name
WHERE tc.constraint_type = 'FOREIGN KEY'
```

### 3. Include Relationships in LLM Context

**File:** `localdbai/ingest/services/operations.py`

In `_ask_online_datastore()`:

```python
# Get foreign key relationships
from .db_connection import get_foreign_keys
foreign_keys = get_foreign_keys(config, str(datastore.id))

# Format for LLM understanding
relationships = []
for fk in foreign_keys:
    relationships.append({
        "from_table": fk['table_name'],
        "from_column": fk['column_name'],
        "to_table": fk['referenced_table'],
        "to_column": fk['referenced_column'],
        "description": f"{fk['table_name']}.{fk['column_name']} → {fk['referenced_table']}.{fk['referenced_column']}",
    })

context = {
    # ... other fields ...
    "metadata": {
        "tables": tables_data,
        "relationships": relationships,  # CRITICAL for JOINs
    },
}
```

### 4. Update LLM Prompt

**File:** `localdbai/ingest/services/llm_client.py`

Added explicit relationship instructions in `_build_prompt()`:

```python
# Build relationship instructions for the LLM
relationship_note = ""
if relationships:
    rel_descriptions = [r.get("description", "") for r in relationships]
    relationship_note = (
        "\n\nTABLE RELATIONSHIPS (CRITICAL for JOIN queries):\n"
        "The following foreign key relationships exist between tables:\n"
        + "\n".join(f"  - {desc}" for desc in rel_descriptions[:30]) + "\n"
        "IMPORTANT: When the user asks about data that spans multiple tables, "
        "use these relationships to construct proper JOIN clauses.\n"
        "For example, if user asks about 'contacts for village X', use:\n"
        "SELECT COUNT(*) FROM Contacts c JOIN Village v ON c.VillageId = v.Id WHERE v.Name = 'X'\n"
    )
```

---

## 📁 Files Modified

| File | Changes |
|------|---------|
| `sqlite_inspector.py` | Added FK extraction via `PRAGMA foreign_key_list` |
| `db_connection.py` | Added `get_foreign_keys()` function for all DB types |
| `operations.py` | Include relationships in LLM context |
| `llm_client.py` | Updated prompt with relationship instructions |

---

## 🧪 Testing

### Before Fix
```
User: "how many contacts for Shedubhar village"
AI: "The 'Contacts' table does not have a direct column that links it to the 'Village' table..."
```

### After Fix
```
User: "how many contacts for Shedubhar village"
AI: Generates SQL with proper JOIN:
    SELECT COUNT(*) as contact_count
    FROM Contacts c
    INNER JOIN Village v ON c.VillageId = v.Id
    WHERE v.Name = 'Shedubhar'
```

---

## ⚠️ Important Notes

1. **Caching:** Foreign key relationships are cached for 1 hour. If you modify the database schema, clear the cache or wait for expiry.

2. **Database Design:** For the AI to work correctly, your database should have proper foreign key constraints defined. If using ad-hoc relationships (without FK constraints), the AI won't automatically discover them.

3. **Performance:** Foreign key extraction adds minimal overhead (single query per request, cached).

4. **Limit:** Only the first 30 relationships are sent to the LLM to avoid token limits.

---

## 🎯 Expected LLM Behavior After Fix

The LLM now receives context like:

```json
{
  "metadata": {
    "tables": [
      {"table_name": "Contacts", "columns": ["Id", "Name", "VillageId", ...]},
      {"table_name": "Village", "columns": ["Id", "Name", "District", ...]}
    ],
    "relationships": [
      {
        "from_table": "Contacts",
        "from_column": "VillageId",
        "to_table": "Village",
        "to_column": "Id",
        "description": "Contacts.VillageId → Village.Id"
      }
    ]
  }
}
```

With this context, the LLM can now:
- ✅ Understand table connections
- ✅ Generate proper JOIN queries
- ✅ Answer cross-table questions accurately

---

*Documentation generated by Antigravity AI Assistant*
