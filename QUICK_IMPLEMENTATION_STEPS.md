# Quick Implementation Steps for Data Visualization

Follow these 4 simple steps to add the visualization feature:

## Step 1: Add Chart.js Library
**File:** `templates/ingest/datastore_detail.html`
**Location:** Line 14 (after the jQuery script tag)
**Action:** Copy the content from `viz_step1_chartjs_cdn.html` and paste it after line 14

## Step 2: Add HTML Visualization Section
**File:** `templates/ingest/datastore_detail.html`
**Location:** Line 299 (after `</section>` and before `</main>`)
**Action:** Copy the entire content from `viz_step2_html_section.html` and paste it at line 299

## Step 3: Add "Visualize Data" Button
**File:** `templates/ingest/datastore_detail.html`
**Location:** Inside the `renderTableRows` function, around line 593 (after `header.append(summary);`)
**Action:** Copy the content from `viz_step3_add_button.js` and paste it after the line that says `header.append(summary);`

## Step 4: Add JavaScript Functions
**File:** `templates/ingest/datastore_detail.html`
**Location:** End of the `<script>` section, around line 837 (before `</script>`)
**Action:** Copy the entire content from `viz_step4_javascript_functions.js` and paste it before the closing `</script>` tag

## Verification
After completing all 4 steps:
1. Save the file
2. Refresh your browser
3. Select a table from the sidebar
4. You should see a "📊 Visualize Data" button in the table header
5. Click it to open the visualization section
6. Select chart type, X and Y axes, then click "Generate Chart"

## Files Created
- `viz_step1_chartjs_cdn.html` - Chart.js CDN link
- `viz_step2_html_section.html` - Complete HTML section
- `viz_step3_add_button.js` - Button code
- `viz_step4_javascript_functions.js` - All JavaScript functions

## Need Help?
Refer to `VISUALIZATION_IMPLEMENTATION_GUIDE.md` for detailed explanations and troubleshooting.
