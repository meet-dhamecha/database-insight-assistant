## Add Record Limit Selector to Visualization

### Location
In file: `templates/ingest/datastore_detail.html`

After the Y-Axis selector (around line 385), add this new dropdown:

```html
                </div>
                <div class="space-y-2">
                    <label for="record-limit-select" class="text-sm font-bold text-slate-700 dark:text-slate-300">Number of Records</label>
                    <select id="record-limit-select"
                        class="w-full cursor-pointer rounded-lg border-2 border-slate-300 bg-white px-4 py-3 text-sm font-semibold text-slate-900 shadow-md transition-all hover:border-brand-400 hover:shadow-glow focus:border-brand-500 focus:outline-none focus:ring-4 focus:ring-brand-400/30 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-100 dark:hover:border-brand-500">
                        <option value="50">50 records</option>
                        <option value="100" selected>100 records</option>
                        <option value="250">250 records</option>
                        <option value="500">500 records</option>
                        <option value="1000">1000 records</option>
                        <option value="all">All records</option>
                    </select>
                </div>
```

### Update JavaScript (around line 1030)

Find the line that says:
```javascript
data: { limit: 1000 },
```

Replace it with:
```javascript
data: { limit: $('#record-limit-select').val() === 'all' ? 999999 : parseInt($('#record-limit-select').val()) },
```

This will:
1. Add a dropdown to select how many records to visualize (50, 100, 250, 500, 1000, or All)
2. Default to 100 records (good balance between performance and data visibility)
3. Use the selected limit when fetching data for the chart
4. Prevent chart clutter with large datasets
