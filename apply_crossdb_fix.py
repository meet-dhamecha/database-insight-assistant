"""
Auto-fix script for cross-database operations
This script updates the _build_context function in operations.py
to include database paths for ATTACH DATABASE statements.
"""

import re
from pathlib import Path

def apply_fix():
    """Apply the cross-database fix to operations.py"""
    
    file_path = Path(__file__).parent / "localdbai" / "ingest" / "services" / "operations.py"
    
    print(f"📝 Reading {file_path}...")
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # The old function pattern
    old_pattern = r'''def _build_context\(
    datastore: DataStore, question: str, related_ids: Sequence\[str\]
\) -> Dict\[str, object\]:
    top_matches = embedding_manager\.similarity_search\(
        datastore\.embedding_collection, question, top_k=5
    \)
    related_metadata = \[\]
    for datastore_id in related_ids:
        try:
            related = DataStore\.objects\.get\(id=datastore_id\)
            related_metadata\.append\(\{
                "datastore": str\(related\.id\),
                "metadata": related\.metadata,
            \}\)
        except DataStore\.DoesNotExist:
            continue

    return \{
        "question": question,
        "datastore": str\(datastore\.id\),
        "metadata": datastore\.metadata,
        "top_matches": top_matches,
        "related": related_metadata,
    \}'''
    
    # The new function
    new_function = '''def _build_context(
    datastore: DataStore, question: str, related_ids: Sequence[str]
) -> Dict[str, object]:
    top_matches = embedding_manager.similarity_search(
        datastore.embedding_collection, question, top_k=5
    )
    related_metadata = []
    related_datastores = []  # For ATTACH DATABASE
    
    for datastore_id in related_ids:
        try:
            related = DataStore.objects.get(id=datastore_id)
            related_metadata.append({
                "datastore": str(related.id),
                "metadata": related.metadata,
            })
            # Add database info for ATTACH DATABASE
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
        "datastore_name": datastore.name,
        "datastore_path": datastore.db_file.path,
        "metadata": datastore.metadata,
        "top_matches": top_matches,
        "related": related_metadata,
        "related_datastores": related_datastores,  # For ATTACH DATABASE
    }'''
    
    # Try to find and replace
    if re.search(old_pattern, content, re.MULTILINE):
        print("✅ Found old _build_context function")
        new_content = re.sub(old_pattern, new_function, content, flags=re.MULTILINE)
        
        # Write back
        print(f"💾 Writing updated file...")
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(new_content)
        
        print("✅ Fix applied successfully!")
        print("\n🎉 Cross-database operations are now fully enabled!")
        print("\nYou can now:")
        print("  - Copy data between databases")
        print("  - Use ATTACH DATABASE in queries")
        print("  - Perform cross-database INSERT/UPDATE/DELETE")
        return True
    else:
        print("⚠️  Could not find the exact pattern.")
        print("The function may have already been updated or the format is different.")
        print("\nPlease apply the fix manually using FINAL_FIX_CROSS_DB.md")
        return False

if __name__ == "__main__":
    print("🔧 Applying cross-database operations fix...\n")
    success = apply_fix()
    
    if success:
        print("\n✅ Done! Restart your Django server and try your query again.")
    else:
        print("\n❌ Auto-fix failed. Please apply manually.")
