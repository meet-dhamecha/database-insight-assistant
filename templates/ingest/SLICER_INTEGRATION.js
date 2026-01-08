/**
 * INTEGRATION INSTRUCTIONS FOR SLICERS AND SMART CHART GENERATION
 * 
 * Add this code to powerbi_dashboard.html in the <script> section
 * Place it after the currentDashboard variable declaration
 */

// ========== GLOBAL VARIABLES FOR FILTERS ==========
let activeFilters = {};

// ========== SLICER RENDERING FUNCTIONS ==========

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
                <div class="p-4 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-700 shadow-sm hover:shadow-md transition">
                    <label class="block text-xs font-bold text-slate-600 dark:text-slate-400 uppercase tracking-wider mb-3">
                        ${slicer.name}
                    </label>
                    <select 
                        id="${slicer.id}" 
                        data-column="${slicer.column}" 
                        data-table="${slicer.table}"
                        multiple 
                        class="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-lg text-sm focus:ring-2 focus:ring-brand-500 max-h-40 overflow-y-auto"
                        style="min-height: 120px;"
                    >
                        ${slicer.values.map(val => `
                            <option value="${escapeHtml(val)}" class="py-1.5 px-2 hover:bg-brand-100">${escapeHtml(val)}</option>
                        `).join('')}
                    </select>
                    <p class="mt-2 text-[10px] text-slate-400 italic">Ctrl/Cmd + Click for multiple</p>
                </div>
            `;
        } else if (slicer.type === 'date_range') {
            slicerEl.innerHTML = `
                <div class="p-4 bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-700 shadow-sm hover:shadow-md transition">
                    <label class="block text-xs font-bold text-slate-600 dark:text-slate-400 uppercase tracking-wider mb-3">
                        ${slicer.name}
                    </label>
                    <div class="space-y-2">
                        <div>
                            <label class="text-[10px] text-slate-400 uppercase mb-1 block">From</label>
                            <input 
                                type="date" 
                                id="${slicer.id}_start" 
                                data-column="${slicer.column}" 
                                data-table="${slicer.table}"
                                data-type="start"
                                class="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-lg text-sm focus:ring-2 focus:ring-brand-500"
                            />
                        </div>
                        <div>
                            <label class="text-[10px] text-slate-400 uppercase mb-1 block">To</label>
                            <input 
                                type="date" 
                                id="${slicer.id}_end" 
                                data-column="${slicer.column}" 
                                data-table="${slicer.table}"
                                data-type="end"
                                class="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-lg text-sm focus:ring-2 focus:ring-brand-500"
                            />
                        </div>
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
            if (selectEl) {
                selectEl.addEventListener('change', () => applySlicerFilters());
            }
        } else if (slicer.type === 'date_range') {
            const startEl = document.getElementById(`${slicer.id}_start`);
            const endEl = document.getElementById(`${slicer.id}_end`);
            if (startEl) startEl.addEventListener('change', () => applySlicerFilters());
            if (endEl) endEl.addEventListener('change', () => applySlicerFilters());
        }
    });
}

function escapeHtml(text) {
    const map = {
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#039;'
    };
    return text.replace(/[&<>"']/g, m => map[m]);
}

function applySlicerFilters() {
    activeFilters = {};

    const slicersGrid = document.getElementById('slicers-grid');
    if (!slicersGrid) return;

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
        const type = input.dataset.type;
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

    // Refresh widgets with filters
    refreshDashboardWithFilters();
}

async function refreshDashboardWithFilters() {
    if (!currentDashboard) return;

    const widgets = currentDashboard.widgets || [];

    for (const widget of widgets) {
        if (widget.sql) {
            const filteredSQL = applyFiltersToSQL(widget.sql, widget.table);

            try {
                const response = await fetch(`/api/datastores/${selectedDatastoreId}/execute/`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': getCsrfToken()
                    },
                    body: JSON.stringify({ sql: filteredSQL })
                });

                const data = await response.json();

                if (data.success && data.rows) {
                    if (widget.type === 'stat_card') {
                        const valueEl = document.getElementById(`${widget.id}-value`);
                        if (valueEl && data.rows.length > 0) {
                            const value = data.rows[0].value || data.rows[0][Object.keys(data.rows[0])[0]];
                            valueEl.textContent = formatNumber(value);
                        }
                    } else if (widget.type === 'table') {
                        renderTableData(`${widget.id}-container`, data.rows);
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

function applyFiltersToSQL(originalSQL, widgetTable) {
    if (Object.keys(activeFilters).length === 0) {
        return originalSQL;
    }

    let sql = originalSQL;
    const whereClauses = [];

    Object.values(activeFilters).forEach(filter => {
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
        const hasWhere = /WHERE/i.test(sql);

        if (hasWhere) {
            sql = sql.replace(/WHERE/i, `WHERE ${whereClauses.join(' AND ')} AND `);
        } else {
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

function clearAllFilters() {
    const slicersGrid = document.getElementById('slicers-grid');
    if (!slicersGrid) return;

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
setTimeout(() => {
    const clearBtn = document.getElementById('clear-filters-btn');
    if (clearBtn) {
        clearBtn.addEventListener('click', clearAllFilters);
    }
}, 1000);


// ========== ADD THIS TO YOUR renderDashboard FUNCTION ==========
/*
FIND THIS in renderDashboard function:
    const grid = document.getElementById('widgets-grid');
    grid.innerHTML = '';

ADD AFTER IT:
    // Render slicers if available
    if (dashboard.slicers && dashboard.slicers.length > 0) {
        renderSlicers(dashboard.slicers);
    }
*/
