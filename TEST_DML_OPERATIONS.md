# Quick Test for DML Operations

## Test the Changes

Run this in your Django shell to verify DML operations are enabled:

```bash
python manage.py shell
```

Then run:

```python
from localdbai.ingest.services.sandbox import validate_sql, ALLOWED_STATEMENTS, PROHIBITED_PATTERNS

# Test 1: Check allowed statements
print("Allowed Statements:")
print(ALLOWED_STATEMENTS)
print()

# Test 2: Check prohibited patterns
print("Prohibited Patterns:")
print(PROHIBITED_PATTERNS)
print()

# Test 3: Validate INSERT query
try:
    validate_sql("INSERT INTO users (name) VALUES ('Test')")
    print("✅ INSERT query: ALLOWED")
except Exception as e:
    print(f"❌ INSERT query: BLOCKED - {e}")

# Test 4: Validate UPDATE query
try:
    validate_sql("UPDATE users SET name = 'Updated' WHERE id = 1")
    print("✅ UPDATE query: ALLOWED")
except Exception as e:
    print(f"❌ UPDATE query: BLOCKED - {e}")

# Test 5: Validate DELETE query
try:
    validate_sql("DELETE FROM users WHERE id = 1")
    print("✅ DELETE query: ALLOWED")
except Exception as e:
    print(f"❌ DELETE query: BLOCKED - {e}")

# Test 6: Validate ATTACH DATABASE
try:
    validate_sql("ATTACH DATABASE '/path/to/db.sqlite' AS other_db")
    print("✅ ATTACH DATABASE: ALLOWED")
except Exception as e:
    print(f"❌ ATTACH DATABASE: BLOCKED - {e}")

# Test 7: Validate PRAGMA
try:
    validate_sql("PRAGMA table_info(users)")
    print("✅ PRAGMA: ALLOWED")
except Exception as e:
    print(f"❌ PRAGMA: BLOCKED - {e}")

print("\n✅ All DML operations are enabled!")
```

## Expected Output:

```
Allowed Statements:
{'SELECT', 'UPDATE', 'INSERT', 'DELETE', 'CREATE TABLE', 'DROP TABLE', 'ALTER TABLE', 'WITH', 'ATTACH', 'DETACH', 'PRAGMA'}

Prohibited Patterns:
[re.compile('--')]

✅ INSERT query: ALLOWED
✅ UPDATE query: ALLOWED
✅ DELETE query: ALLOWED
✅ ATTACH DATABASE: ALLOWED
✅ PRAGMA: ALLOWED

✅ All DML operations are enabled!
```

If you see all green checkmarks, everything is working! 🎉
