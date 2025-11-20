"""
Trigger a manual reindex of the calender_hindi database to clean up stale records.
This will make an API call to refresh the tables.
"""
import requests

# The datastore ID for calender_hindi (1).db
datastore_id = "084fc728-0fd4-430f-884c-1fbefad64641"

# API endpoint (adjust port if needed)
url = f"http://127.0.0.1:8001/api/datastores/{datastore_id}/tables/?refresh=true"

print("=" * 80)
print("TRIGGERING MANUAL REINDEX VIA API")
print("=" * 80)
print(f"\nDatastore ID: {datastore_id}")
print(f"URL: {url}")
print("\nMaking API request...")

try:
    response = requests.get(url)
    
    if response.status_code == 200:
        print("✅ SUCCESS!")
        data = response.json()
        
        print(f"\nTables in database ({len(data)} total):")
        for table in data:
            table_name = table.get('table_name', 'unknown')
            row_count = table.get('row_count', 0)
            print(f"  - {table_name}: {row_count} rows")
        
        # Check if festival is still there
        festival_exists = any(t.get('table_name') == 'festival' for t in data)
        
        print()
        if festival_exists:
            print("❌ 'festival' table still appears in the list")
        else:
            print("✅ 'festival' table has been removed from the list!")
    else:
        print(f"❌ Request failed with status code: {response.status_code}")
        print(f"Response: {response.text}")
        
except requests.exceptions.ConnectionError:
    print("❌ Could not connect to the server")
    print("   Make sure the Django server is running on port 8001")
except Exception as e:
    print(f"❌ Error: {e}")

print()
print("=" * 80)
print("DONE - Refresh your browser to see the updated table list")
print("=" * 80)
