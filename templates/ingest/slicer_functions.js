// Power BI-style Interactive Slicers and Filters
// Add this code to powerbi_dashboard.html after the widgetCharts declaration

// Global filter state
let activeFilters = {};

// Render slicers from dashboard configuration
function renderSlicers(slicers) {
    const slicersGrid = document.getElementById('slicers-grid');
    const slicersContainer = document.getElementById('slicers-container');

    if (!slicers || slicers.length === 0) {
        slicersContainer.classList.add('hidden');
        return;
    }

    slicersContainer.classList.remove('hidden');
    slicersGrid.innerHTML = '';

    slicers.forEach(slicer => {
        const slicerEl = document.createElement('div');
        slicerEl.className = 'slicer-widget';

        if (slicer.type === 'multiselect') {
            slicerEl.innerHTML = `
                <div class="p-4 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-700">
                    <label class="block text-xs font-bold text-slate-600 dark:text-slate-400 uppercase tracking-wider mb-2">
                        ${slicer.name}
                    </label>
                    <select 
                        id="${slicer.id}" 
                        data-column="${slicer.column}" 
                        data-table="${slicer.table}"
                        multiple 
                        class="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-lg text-sm focus:ring-2 focus:ring-brand-500 max-h-32 overflow-y-auto"
                    >
                        ${slicer.values.map(val => `
                            <option value="${val}" class="py-1">${val}</option>
                        `).join('')}
                    </select>
                    <p class="mt-1 text-[10px] text-slate-400">Hold Ctrl/Cmd to select multiple</p>
                </div>
            `;
        } else if (slicer.type === 'date_range') {
            slicerEl.innerHTML = `
                <div class="p-4 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-700">
                    <label class="block text-xs font-bold text-slate-600 dark:text-slate-400 uppercase tracking-wider mb-2">
                        ${slicer.name}
                    </label>
                    <div class="space-y-2">
                        <input 
                            type="date" 
                            id="${slicer.id}_start" 
                            data-column="${slicer.column}" 
                            data-table="${slicer.table}"
                            data-type="start"
                            class="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-lg text-sm focus:ring-2 focus:ring-brand-500"
                            placeholder="From"
                        />
                        <input 
                            type="date" 
                            id="${slicer.id}_end" 
                            data-column="${slicer.column}" 
                            data-table="${slicer.table}"
                            data-type="end"
                            class="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-lg text-sm focus:ring-2 focus:ring-brand-500"
                            placeholder="To"
                        />
                    </div>
                </div>
            `;
        }

        slicersGrid.appendChild(slicerEl);
    });

    // Attach event listeners
    slicers.forEach(slicer => {
        if (slicer.type === 'multiselect') {
            const selectEl = document.getElementById(slicer.id);
            selectEl.addEventListener('change', () => applySlicerFilters());
        } else if (slicer.type === 'date_range') {
            const startEl = document.getElementById(`${slicer.id}_start`);
            const endEl = document.getElementById(`${slicer.id}_end`);
            startEl.addEventListener('change', () => applySlicerFilters());
            endEl.addEventListener('change', () => applySlicerFilters());
        }
    });
}

// Apply slicer filters to all widgets
function applySlicerFilters() {
    activeFilters = {};

    // Collect all filter values from slicers
    const slicersGrid = document.getElementById('slicers-grid');
    const selects = slicersGrid.querySelectorAll('select[multiple]');
    const dateInputs = slicersGrid.querySelectorAll('input[type="date"]');

    // Multiselect filters
    selects.forEach(select => {
        const column = select.dataset.column;
        const table = select.dataset.table;
        const selectedValues = Array.from(select.selectedOptions).map(opt => opt.value);

        if (selectedValues.length > 0) {
            const filterKey = `${table}.${column}`;
            activeFilters[filterKey] = {
                type: 'multiselect',
                column,
                table,
                values: selectedValues
            };
        }
    });

    // Date range filters
    const dateGroups = {};
    dateInputs.forEach(input => {
        const column = input.dataset.column;
        const table = input.dataset.table;
        const type = input.dataset.type; // 'start' or 'end'
        const filterKey = `${table}.${column}`;

        if (!dateGroups[filterKey]) {
            dateGroups[filterKey] = { column, table, start: null, end: null };
        }

        if (type === 'start' && input.value) {
            dateGroups[filterKey].start = input.value;
        } else if (type === 'end' && input.value) {
            dateGroups[filterKey].end = input.value;
        }
    });

    // Add date filters
    Object.keys(dateGroups).forEach(key => {
        const dateFilter = dateGroups[key];
        if (dateFilter.start || dateFilter.end) {
            activeFilters[key] = {
                type: 'date_range',
                column: dateFilter.column,
                table: dateFilter.table,
                start: dateFilter.start,
                end: dateFilter.end
            };
        }
    });

    // Refresh all widgets with filters
    refreshDashboardWithFilters();
}

// Refresh dashboard with active filters
async function refreshDashboardWithFilters() {
    if (!currentDashboard) return;

    const widgets = currentDashboard.widgets || [];

    for (const widget of widgets) {
        if (widget.type === 'stat_card' || widget.type === 'table' ||
            ['bar', 'line', 'area', 'pie', 'doughnut', 'scatter', 'radar', 'polarArea'].includes(widget.type)) {

            // Modify SQL with filters
            const filteredSQL = applyFiltersToSQL(widget.sql, widget.table);

            try {
                const response = await fetch(`/api/datastores/${selectedDatastoreId}/execute/`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCsrfToken() },
                    body: JSON.stringify({ sql: filteredSQL })
                });

                const data = await response.json();

                if (data.success && data.rows) {
                    // Re-render widget with filtered data
                    if (widget.type === 'stat_card') {
                        renderKPI(widget.id, widget, data.rows);
                    } else if (widget.type === 'table') {
                        renderTableData(widget.id, data.rows);
                    } else {
                        renderChartData(`${widget.id}-canvas`, widget.id, data.rows, widget);
                    }
                }
            } catch (error) {
                console.error('Error refreshing widget with filters:', error);
            }
        }
    }
}

// Apply filters to SQL query
function applyFiltersToSQL(originalSQL, widgetTable) {
    if (Object.keys(activeFilters).length === 0) {
        return originalSQL;
    }

    let sql = originalSQL;
    const whereClauses = [];

    Object.values(activeFilters).forEach(filter => {
        // Only apply filter if it's for the same table
        if (filter.table === widgetTable) {
            if (filter.type === 'multiselect') {
                const quotedValues = filter.values.map(v => `'${v.replace(/'/g, "''")}'`).join(', ');
                whereClauses.push(`${filter.column} IN (${quotedValues})`);
            } else if (filter.type === 'date_range') {
                if (filter.start) {
                    whereClauses.push(`${filter.column} >= '${filter.start}'`);
                }
                if (filter.end) {
                    whereClauses.push(`${filter.column} <= '${filter.end}'`);
                }
            }
        }
    });

    if (whereClauses.length > 0) {
        // Check if SQL already has WHERE clause
        const hasWhere = /WHERE/i.test(sql);

        if (hasWhere) {
            // Add to existing WHERE with AND
            sql = sql.replace(/WHERE/i, `WHERE ${whereClauses.join(' AND ')} AND `);
        } else {
            // Find where to insert WHERE clause (before GROUP BY, ORDER BY, or LIMIT)
            const insertPoint = sql.search(/(GROUP BY|ORDER BY|LIMIT)/i);
            if (insertPoint > -1) {
                sql = sql.slice(0, insertPoint) + ` WHERE ${whereClauses.join(' AND ')} ` + sql.slice(insertPoint);
            } else {
                sql += ` WHERE ${whereClauses.join(' AND ')}`;
            }
        }
    }

    return sql;
}

// Clear all filters
function clearAllFilters() {
    const slicersGrid = document.getElementById('slicers-grid');
    const selects = slicersGrid.querySelectorAll('select[multiple]');
    const dateInputs = slicersGrid.querySelectorAll('input[type="date"]');

    selects.forEach(select => {
        select.selectedIndex = -1;
    });

    dateInputs.forEach(input => {
        input.value = '';
    });

    activeFilters = {};
    refreshDashboardWithFilters();
}

// Initialize clear filters button
document.getElementById('clear-filters-btn')?.addEventListener('click', clearAllFilters);
