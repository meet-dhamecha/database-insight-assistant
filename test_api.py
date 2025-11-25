import requests
import json

# Test the API endpoint
url = "http://127.0.0.1:8000/api/datastores/7f9c6153-94e3-4f18-86ed-7734ae576b59/tables/"

try:
    response = requests.get(url)
    data = response.json()
    
    print(f"✅ API Response received")
    print(f"📊 Number of tables: {len(data)}")
    
    if data:
        first_table = data[0]
        print(f"\n🔍 First table: {first_table.get('table_name')}")
        print(f"   - Has 'quality_score': {'quality_score' in first_table}")
        print(f"   - Has 'quality_report': {'quality_report' in first_table}")
        
        if 'quality_score' in first_table:
            print(f"   - Quality Score: {first_table['quality_score']}")
        else:
            print("   ❌ quality_score field is MISSING from API response!")
            
        if 'quality_report' in first_table:
            print(f"   - Quality Report keys: {list(first_table['quality_report'].keys())}")
        else:
            print("   ❌ quality_report field is MISSING from API response!")
            
        print(f"\n📋 All fields in response: {list(first_table.keys())}")
    else:
        print("❌ No tables returned")
        
except Exception as e:
    print(f"❌ Error: {e}")
