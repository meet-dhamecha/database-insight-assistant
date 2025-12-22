# Data Health Feature - Testing Guide

## Test File Created
📁 **Location**: `c:\Users\admin\Documents\django_advance_concepts\localdbai\test_data_quality.csv`

## Data Quality Issues in Test File:
1. **Missing Values**:
   - 5 missing emails (33.3% of email column)
   - 3 missing ages (20% of age column)
   - 2 missing salaries (13.3% of salary column)
   - Total: 10 missing cells

2. **Duplicate Records**:
   - 1 duplicate row (rows 1 and 6 are identical)
   - 6.7% duplicate rate

3. **Expected Quality Score**: ~70-75/100
   - Penalties for missing data
   - Penalty for duplicates

## How to Test:

### Step 1: Upload the Test File
1. Open your browser and go to: http://127.0.0.1:8000/
2. Click the "📁 Upload Database" button
3. Select the file: `test_data_quality.csv`
4. Wait for the upload and indexing to complete

### Step 2: View the Datastore
1. Click on the newly uploaded datastore card
2. You should see the table listed in the sidebar

### Step 3: Access Data Health Report
1. Click on the table name in the sidebar to load the data
2. Look for the **"🏥 Data Health"** button (next to "📊 Visualize Data")
3. Click the "🏥 Data Health" button

### Step 4: Review the Health Report
You should see:

#### **Quality Score Gauge**
- A circular progress indicator showing the score (expected: 70-75)
- Color coding:
  - 🟡 Yellow (since score is between 70-89)
  - Text: "Good, but needs attention"

#### **Identified Issues List**
- "Overall 16.67% missing data"
- "Column 'email' has 33.33% missing values"
- "Column 'age' has 20.0% missing values"
- "Column 'salary' has 13.33% missing values"
- "6.67% duplicate rows detected"

#### **Missing Values Chart**
- Bar chart showing percentage of missing data per column
- Highest bar for 'email' (~33%)
- Medium bar for 'age' (~20%)
- Smaller bar for 'salary' (~13%)

## Expected Behavior:
✅ The score should animate from 0 to the final score
✅ Issues should be listed with specific percentages
✅ The chart should visualize missing data clearly
✅ Close button should hide the health section

## Troubleshooting:
- If the button doesn't appear, make sure the table is selected
- If no data shows, check the browser console for errors (F12)
- If quality_report is empty, the indexing might not have completed

## Next Steps After Testing:
- Try uploading a clean dataset to see a high score (90+)
- Ask the AI: "Which tables have the best data quality?"
- Use quality scores to prioritize data cleaning efforts
