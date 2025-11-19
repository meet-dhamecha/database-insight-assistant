"""
Test script to verify cross-database operations are working
"""

print("🔍 Checking cross-database operations setup...\n")

# Check 1: Verify sandbox.py allows ATTACH
print("1️⃣ Checking sandbox.py...")
try:
    from localdbai.ingest.services.sandbox import ALLOWED_STATEMENTS, validate_sql
    
    if 'ATTACH' in ALLOWED_STATEMENTS:
        print("   ✅ ATTACH DATABASE is allowed")
    else:
        print("   ❌ ATTACH DATABASE is NOT allowed")
    
    # Test validation
    try:
        validate_sql("ATTACH DATABASE '/path/to/db.sqlite' AS other_db")
        print("   ✅ ATTACH DATABASE validation passes")
    except Exception as e:
        print(f"   ❌ ATTACH DATABASE validation fails: {e}")
        
except Exception as e:
    print(f"   ❌ Error: {e}")

# Check 2: Verify operations.py has validation disabled
print("\n2️⃣ Checking operations.py...")
try:
    with open('localdbai/ingest/services/operations.py', 'r') as f:
        content = f.read()
    
    if '# _validate_plan_tables(datastore, plan, related_ids)' in content:
        print("   ✅ Table validation is disabled")
    else:
        print("   ❌ Table validation is still active")
    
    if 'related_datastores' in content:
        print("   ✅ Database paths are included in context")
    else:
        print("   ❌ Database paths are NOT in context")
        
except Exception as e:
    print(f"   ❌ Error: {e}")

# Check 3: Verify LLM client has cross-database instructions
print("\n3️⃣ Checking llm_client.py...")
try:
    with open('localdbai/ingest/services/llm_client.py', 'r') as f:
        content = f.read()
    
    if 'ATTACH DATABASE' in content:
        print("   ✅ LLM prompt includes ATTACH DATABASE instructions")
    else:
        print("   ❌ LLM prompt missing ATTACH DATABASE instructions")
        
except Exception as e:
    print(f"   ❌ Error: {e}")

print("\n" + "="*60)
print("📊 Summary:")
print("="*60)
print("\nIf all checks passed (✅), your cross-database operations")
print("should work! Try your query again.")
print("\nIf any checks failed (❌), please review the error messages.")
print("\n💡 Don't forget to restart your Django server!")
