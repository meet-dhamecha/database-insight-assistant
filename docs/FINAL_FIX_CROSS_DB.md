# 🔧 Final Fix for Cross-Database Operations

## The Issue
The AI is generating SQL like `target_db.main_table` but the database isn't attached with that alias.

## The Root Cause
The AI doesn't know the actual file paths of the related databases, so it can't generate correct ATTACH DATABASE statements.

## ✅ The Solution

You need to update the `_build_context` function in `operations.py` to include database paths.

### Step-by-Step Fix:

**File:** `localdbai/ingest/services/operations.py`

**Find this function (around line 273):**

```python
def _build_context(
    datastore: DataStore, question: str, related_ids: Sequence[str]
) -> Dict[str, object]:
    top_matches = embedding_manager.similarity_search(
        datastore.embedding_collection, question, top_k=5
    )
    related_metadata = []
    for datastore_id in related_ids:
        try:
            related = DataStore.objects.get(id=datastore_id)
            related_metadata.append({
                "datastore": str(related.id),
                "metadata": related.metadata,
            })
        except DataStore.DoesNotExist:
            continue

    return {
        "question": question,
        "datastore": str(datastore.id),
        "metadata": datastore.metadata,
        "top_matches": top_matches,
        "related": related_metadata,
    }
```

**Replace with this:**

```python
def _build_context(
    datastore: DataStore, question: str, related_ids: Sequence[str]
) -> Dict[str, object]:
    top_matches = embedding_manager.similarity_search(
        datastore.embedding_collection, question, top_k=5
    )
    related_metadata = []
    related_datastores = []  # NEW: For ATTACH DATABASE
    
    for datastore_id in related_ids:
        try:
            related = DataStore.objects.get(id=datastore_id)
            related_metadata.append({
                "datastore": str(related.id),
                "metadata": related.metadata,
            })
            # NEW: Add database info for ATTACH DATABASE
            related_datastores.append({
                "id": str(related.id),
                "name": related.name,
                "db_path": related.db_file.path,
                "tables": [t.get("table_name") for t in related.metadata.get("tables", [])],
            })
        except DataStore.DoesNotExist:
            continue

    return {
        "question": question,
        "datastore": str(datastore.id),
        "datastore_name": datastore.name,  # NEW
        "datastore_path": datastore.db_file.path,  # NEW
        "metadata": datastore.metadata,
        "top_matches": top_matches,
        "related": related_metadata,
        "related_datastores": related_datastores,  # NEW: For ATTACH DATABASE
    }
```

### What This Does:

1. **Adds `related_datastores`** - A list with database paths and table names
2. **Adds `datastore_name` and `datastore_path`** - Primary database info
3. **Includes table names** - So AI knows what tables are in each database

### After This Fix:

The AI will receive context like:

```json
{
  "datastore_name": "add_records_virath",
  "datastore_path": "/media/databases/abc123.sqlite",
  "related_datastores": [
    {
      "id": "xyz789",
      "name": "add_records (1)",
      "db_path": "/media/databases/xyz789.sqlite",
      "tables": ["main_table", "other_table"]
    }
  ]
}
```

And it will generate correct SQL:

```sql
ATTACH DATABASE '/media/databases/xyz789.sqlite' AS source_db;
INSERT INTO main_table SELECT * FROM source_db.main_table WHERE ...;
DETACH DATABASE source_db;
```

## 🎯 Quick Copy-Paste

Just copy the entire replacement function above and paste it into your `operations.py` file, replacing the existing `_build_context` function.

Save the file and try your query again! 🚀
