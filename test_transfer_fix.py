"""
Test script to verify the transfer_steps field name fix.
This simulates what the LLM should generate and what the code expects.
"""

# What the LLM was generating (WRONG):
wrong_plan = {
    "action": "Copy table 'festival' from source to target",
    "sql": [],
    "needs_confirmation": True,
    "commentary": "Copying festival table",
    "transfer_steps": [
        {
            "source_datastore_id": "79337a4a-bf62-42c3-b96c-8de6857db166",  # ❌ Wrong field name
            "target_datastore_id": "084fc728-0fd4-430f-884c-1fbefad64641",  # ❌ Wrong field name
            "source_table": "festival",
            "target_table": "festival",
            "description": "Copy festival table"
        }
    ]
}

# What the LLM should generate (CORRECT):
correct_plan = {
    "action": "Copy table 'festival' from source to target",
    "sql": [],
    "needs_confirmation": True,
    "commentary": "Copying festival table",
    "transfer_steps": [
        {
            "source_datastore": "79337a4a-bf62-42c3-b96c-8de6857db166",  # ✅ Correct field name
            "target_datastore": "084fc728-0fd4-430f-884c-1fbefad64641",  # ✅ Correct field name
            "source_table": "festival",
            "target_table": "festival",
            "description": "Copy festival table"
        }
    ]
}

# Simulate what the code does
def test_field_extraction(plan, primary_id="084fc728-0fd4-430f-884c-1fbefad64641"):
    step = plan["transfer_steps"][0]
    
    # This is what the code does (operations.py lines 380-381)
    source_id = step.get("source_datastore") or primary_id
    target_id = step.get("target_datastore") or primary_id
    
    print(f"Plan type: {'CORRECT' if 'source_datastore' in step else 'WRONG'}")
    print(f"Source ID: {source_id}")
    print(f"Target ID: {target_id}")
    print(f"Same database? {source_id == target_id}")
    print()

print("=" * 60)
print("TESTING WRONG PLAN (old LLM output)")
print("=" * 60)
test_field_extraction(wrong_plan)

print("=" * 60)
print("TESTING CORRECT PLAN (new LLM output)")
print("=" * 60)
test_field_extraction(correct_plan)

print("=" * 60)
print("SUMMARY")
print("=" * 60)
print("The fix ensures the LLM generates 'source_datastore' and 'target_datastore'")
print("instead of 'source_datastore_id' and 'target_datastore_id'.")
print("This matches what the code expects in operations.py:380-381")
