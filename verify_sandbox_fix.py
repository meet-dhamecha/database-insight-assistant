
import sqlite3
import os
from pathlib import Path
from localdbai.ingest.services.sandbox import execute_statements

def test_sandbox_locking_fix():
    print("🧪 Starting Sandbox Lock Fix Verification...")
    
    # Setup paths
    base_dir = Path("temp_test_db")
    base_dir.mkdir(exist_ok=True)
    
    db1_path = base_dir / "source.db"
    db2_path = base_dir / "target.db"
    
    # Clean up old files
    if db1_path.exists(): os.remove(db1_path)
    if db2_path.exists(): os.remove(db2_path)
    
    print(f"📂 Created temp databases at {base_dir}")

    # 1. Create Source DB with data
    with sqlite3.connect(db1_path) as conn:
        conn.execute("CREATE TABLE test_table (id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO test_table (name) VALUES ('Item 1')")
        conn.execute("INSERT INTO test_table (name) VALUES ('Item 2')")
        conn.commit()
    print("✅ Source database created")

    # 2. Create Target DB (empty)
    with sqlite3.connect(db2_path) as conn:
        conn.execute("CREATE TABLE received_table (id INTEGER PRIMARY KEY, name TEXT)")
        conn.commit()
    print("✅ Target database created")

    # 3. Define Cross-Database SQL
    # This mimics what the LLM generates
    sql_statements = [
        f"ATTACH DATABASE '{db1_path}' AS source_db",
        "INSERT INTO received_table SELECT * FROM source_db.test_table",
        "DETACH DATABASE source_db"
    ]

    print("\n🔄 Attempting Cross-Database Operation via sandbox.py...")
    try:
        # Execute using our patched function
        results = execute_statements(db2_path, sql_statements)
        print("✅ execute_statements completed successfully")
        
        # 4. Verify Data Copied
        with sqlite3.connect(db2_path) as conn:
            rows = conn.execute("SELECT count(*) FROM received_table").fetchone()[0]
            print(f"📊 Rows in target table: {rows} (Expected: 2)")
            
            # 5. Verify WAL Mode
            mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
            print(f"⚙️  Journal Mode: {mode.upper()}")
            
            if rows == 2:
                print("\n🎉 SUCCESS: Cross-database copy worked!")
            else:
                print("\n❌ FAILURE: Data was not copied.")
                
            if mode.upper() == 'WAL':
                print("🎉 SUCCESS: WAL mode is active (better concurrency).")
            else:
                print("⚠️  NOTE: WAL mode not active (might be due to test connection settings).")

    except Exception as e:
        print(f"\n❌ ERROR during execution: {e}")
        import traceback
        traceback.print_exc()

    # Cleanup
    try:
        # Close connections implicitly by letting creating variables go out of scope
        # Remove files
        # Note: On Windows, might fail if still locked, but that's okay for a test script
        pass 
    except:
        pass

if __name__ == "__main__":
    test_sandbox_locking_fix()
