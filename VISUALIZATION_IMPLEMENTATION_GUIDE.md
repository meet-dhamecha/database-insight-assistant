# Data Visualization Feature Implementation Guide

## Overview
This guide explains how to add dynamic chart visualization to the datastore_detail.html page with Bar, Line, Pie, and Scatter chart options.

## Required Changes

### 1. Add Chart.js Library (in \u003chead\u003e section, after jQuery)
```html
\u003cscript src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"\u003e\u003c/script\u003e
```

### 2. Add Visualization Section HTML (after line 298, before \u003c/main\u003e)
```html
\u003c!-- Data Visualization Section --\u003e
\u003csection id="visualization-section" class="mt-8 rounded-3xl border border-white/40 glass-effect p-8 shadow-2xl hover:shadow-glow transition-all dark:border-slate-700/50 hidden"\u003e
  \u003cdiv class="space-y-6"\u003e
    \u003c!-- Header --\u003e
    \u003cdiv class="flex items-center justify-between gap-4 border-b-2 border-slate-300/80 pb-4 dark:border-slate-700/80"\u003e
      \u003cdiv class="flex items-center gap-3"\u003e
        \u003cdiv class="flex h-10 w-10 items-center justify-center rounded-lg bg-gradient-to-br from-cyan-400 to-cyan-600 shadow-md"\u003e
          \u003csvg class="h-6 w-6 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor"\u003e
            \u003cpath stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" /\u003e
          \u003c/svg\u003e
        \u003c/div\u003e
        \u003ch3 class="text-2xl font-bold text-slate-900 dark:text-slate-100"\u003eData Visualization\u003c/h3\u003e
      \u003c/div\u003e
      \u003cbutton id="close-viz-btn" type="button" class="rounded-lg border-2 border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-600 shadow-sm transition-all hover:border-red-500 hover:bg-red-50 hover:text-red-600 dark:border-slate-700 dark:bg-slate-900/60 dark:text-slate-300"\u003e
        ✕ Close
      \u003c/button\u003e
    \u003c/div\u003e

    \u003c!-- Controls --\u003e
    \u003cdiv class="grid grid-cols-1 gap-6 lg:grid-cols-2"\u003e
      \u003c!-- Chart Type Selection --\u003e
      \u003cdiv class="space-y-3"\u003e
        \u003clabel class="text-sm font-bold text-slate-700 dark:text-slate-300"\u003eChart Type\u003c/label\u003e
        \u003cdiv class="grid grid-cols-2 gap-3"\u003e
          \u003cbutton type="button" data-chart-type="bar" class="chart-type-btn active flex items-center justify-center gap-2 rounded-lg border-2 px-4 py-3 font-semibold shadow-md transition-all"\u003e
            📊 Bar
          \u003c/button\u003e
          \u003cbutton type="button" data-chart-type="line" class="chart-type-btn flex items-center justify-center gap-2 rounded-lg border-2 px-4 py-3 font-semibold shadow-sm transition-all"\u003e
            📈 Line
          \u003c/button\u003e
          \u003cbutton type="button" data-chart-type="pie" class="chart-type-btn flex items-center justify-center gap-2 rounded-lg border-2 px-4 py-3 font-semibold shadow-sm transition-all"\u003e
            🥧 Pie
          \u003c/button\u003e
          \u003cbutton type="button" data-chart-type="scatter" class="chart-type-btn flex items-center justify-center gap-2 rounded-lg border-2 px-4 py-3 font-semibold shadow-sm transition-all"\u003e
            ⚡ Scatter
          \u003c/button\u003e
        \u003c/div\u003e
      \u003c/div\u003e

      \u003c!-- Axis Selection --\u003e
      \u003cdiv class="space-y-4"\u003e
        \u003cdiv class="space-y-2"\u003e
          \u003clabel for="x-axis-select" class="text-sm font-bold text-slate-700 dark:text-slate-300"\u003eX-Axis Column\u003c/label\u003e
          \u003cselect id="x-axis-select" class="w-full rounded-lg border-2 px-4 py-3 text-sm font-semibold"\u003e
            \u003coption value=""\u003eSelect X-Axis...\u003c/option\u003e
          \u003c/select\u003e
        \u003c/div\u003e
        \u003cdiv id="y-axis-container" class="space-y-2"\u003e
          \u003clabel for="y-axis-select" class="text-sm font-bold text-slate-700 dark:text-slate-300"\u003eY-Axis Column\u003c/label\u003e
          \u003cselect id="y-axis-select" class="w-full rounded-lg border-2 px-4 py-3 text-sm font-semibold"\u003e
            \u003coption value=""\u003eSelect Y-Axis...\u003c/option\u003e
          \u003c/select\u003e
        \u003c/div\u003e
      \u003c/div\u003e
    \u003c/div\u003e

    \u003c!-- Generate Button --\u003e
    \u003cdiv class="flex justify-center"\u003e
      \u003cbutton id="generate-chart-btn" type="button" class="inline-flex items-center gap-3 rounded-lg bg-gradient-to-r from-brand-600 to-brand-500 px-8 py-4 text-lg font-bold text-white shadow-lg transition-all hover:scale-105"\u003e
        ⚡ Generate Chart
      \u003c/button\u003e
    \u003c/div\u003e

    \u003c!-- Chart Canvas --\u003e
    \u003cdiv id="chart-container" class="hidden rounded-2xl border-2 bg-white/80 p-6 shadow-lg dark:bg-slate-900/80"\u003e
      \u003ccanvas id="data-chart"\u003e\u003c/canvas\u003e
    \u003c/div\u003e
  \u003c/div\u003e
\u003c/section\u003e
```

### 3. Add "Visualize Data" Button to Table Viewer Header
Add this button after the table is rendered (in renderTableRows function, in the header section):

```javascript
const vizButton = $('\u003cbutton type="button" id="show-viz-btn" class="rounded-lg bg-gradient-to-r from-cyan-600 to-cyan-500 px-4 py-2 text-sm font-bold text-white shadow-md transition-all hover:from-cyan-500 hover:to-cyan-400"\u003e📊 Visualize Data\u003c/button\u003e');
vizButton.on('click', showVisualization);
header.append(vizButton);
```

### 4. Add JavaScript Functions (before closing \u003c/script\u003e tag)

```javascript
// Visualization State
let currentChart = null;
let selectedChartType = 'bar';
let currentTableData = [];

// Show visualization section
function showVisualization() {
  const vizSection = document.getElementById('visualization-section');
  if (!vizSection) return;
  
  // Get current table data
  const profile = tableProfiles.get(tableState.activeTable);
  if (!profile || !profile.column_details) {
    alert('No table data available for visualization');
    return;
  }
  
  // Populate column selects
  const columns = profile.column_details.map(col => col.name);
  const xSelect = $('#x-axis-select');
  const ySelect = $('#y-axis-select');
  
  xSelect.empty().append('\u003coption value=""\u003eSelect X-Axis...\u003c/option\u003e');
  ySelect.empty().append('\u003coption value=""\u003eSelect Y-Axis...\u003c/option\u003e');
  
  columns.forEach(col => {
    xSelect.append(`\u003coption value="${col}"\u003e${col}\u003c/option\u003e`);
    ySelect.append(`\u003coption value="${col}"\u003e${col}\u003c/option\u003e`);
  });
  
  // Show section
  vizSection.classList.remove('hidden');
  vizSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// Chart type selection
$('.chart-type-btn').on('click', function() {
  $('.chart-type-btn').removeClass('active border-brand-500 bg-gradient-to-r from-brand-600 to-brand-500 text-white')
    .addClass('border-slate-300 bg-white text-slate-700');
  
  $(this).addClass('active border-brand-500 bg-gradient-to-r from-brand-600 to-brand-500 text-white')
    .removeClass('border-slate-300 bg-white text-slate-700');
  
  selectedChartType = $(this).data('chart-type');
  
  // Hide Y-axis for pie charts
  if (selectedChartType === 'pie') {
    $('#y-axis-container').hide();
  } else {
    $('#y-axis-container').show();
  }
});

// Close visualization
$('#close-viz-btn').on('click', function() {
  $('#visualization-section').addClass('hidden');
  if (currentChart) {
    currentChart.destroy();
    currentChart = null;
  }
  $('#chart-container').addClass('hidden');
});

// Generate chart
$('#generate-chart-btn').on('click', async function() {
  const xAxis = $('#x-axis-select').val();
  const yAxis = $('#y-axis-select').val();
  
  if (!xAxis) {
    alert('Please select X-Axis column');
    return;
  }
  
  if (selectedChartType !== 'pie' && !yAxis) {
    alert('Please select Y-Axis column');
    return;
  }
  
  // Fetch table data
  try {
    const data = await $.ajax({
      url: `/api/datastores/${tableState.datastoreId}/tables/${encodeURIComponent(tableState.activeTable)}/rows/`,
      method: 'GET',
      data: { limit: 1000 },
      dataType: 'json'
    });
    
    generateChart(data.rows, xAxis, yAxis);
  } catch (error) {
    console.error('Error fetching data:', error);
    alert('Failed to fetch data for visualization');
  }
});

// Generate chart function
function generateChart(rows, xCol, yCol) {
  if (currentChart) {
    currentChart.destroy();
  }
  
  const canvas = document.getElementById('data-chart');
  const ctx = canvas.getContext('2d');
  
  // Prepare data
  const labels = rows.map(row => String(row[xCol] || ''));
  const values = selectedChartType === 'pie' 
    ? labels.reduce((acc, label) => {
        acc[label] = (acc[label] || 0) + 1;
        return acc;
      }, {})
    : rows.map(row => parseFloat(row[yCol]) || 0);
  
  // Chart configuration
  const isDark = document.documentElement.classList.contains('dark');
  const textColor = isDark ? '#e2e8f0' : '#1e293b';
  const gridColor = isDark ? 'rgba(226, 232, 240, 0.1)' : 'rgba(30, 41, 59, 0.1)';
  
  const config = {
    type: selectedChartType,
    data: selectedChartType === 'pie' ? {
      labels: Object.keys(values),
      datasets: [{
        data: Object.values(values),
        backgroundColor: [
          'rgba(99, 102, 241, 0.8)',
          'rgba(139, 92, 246, 0.8)',
          'rgba(236, 72, 153, 0.8)',
          'rgba(251, 146, 60, 0.8)',
          'rgba(34, 197, 94, 0.8)',
          'rgba(14, 165, 233, 0.8)',
        ],
        borderColor: isDark ? '#1e293b' : '#ffffff',
        borderWidth: 2
      }]
    } : {
      labels: labels,
      datasets: [{
        label: yCol,
        data: values,
        backgroundColor: 'rgba(99, 102, 241, 0.6)',
        borderColor: 'rgba(99, 102, 241, 1)',
        borderWidth: 2,
        tension: 0.4
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      plugins: {
        legend: {
          labels: {
            color: textColor,
            font: { size: 14, weight: 'bold' }
          }
        },
        title: {
          display: true,
          text: `${tableState.activeTable} - ${selectedChartType.toUpperCase()} Chart`,
          color: textColor,
          font: { size: 18, weight: 'bold' }
        }
      },
      scales: selectedChartType !== 'pie' ? {
        x: {
          ticks: { color: textColor },
          grid: { color: gridColor }
        },
        y: {
          ticks: { color: textColor },
          grid: { color: gridColor }
        }
      } : {}
    }
  };
  
  currentChart = new Chart(ctx, config);
  $('#chart-container').removeClass('hidden');
  
  // Scroll to chart
  setTimeout(() => {
    document.getElementById('chart-container').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }, 100);
}
```

## Implementation Steps

1. Open `templates/ingest/datastore_detail.html`
2. Add Chart.js script tag in the `\u003chead\u003e` section (line ~14)
3. Add the visualization section HTML after line 298 (before `\u003c/main\u003e`)
4. Add the "Visualize Data" button in the `renderTableRows` function
5. Add all the JavaScript functions at the end of the existing `\u003cscript\u003e` section (before line 838)
6. Save the file and test

## Features

- **4 Chart Types**: Bar, Line, Pie, and Scatter
- **Dynamic Column Selection**: Choose any column from the active table for X and Y axes
- **Dark Mode Support**: Charts adapt to the current theme
- **Responsive Design**: Charts resize properly on different screen sizes
- **Smooth Animations**: Transitions and hover effects
- **Data Limit**: Fetches up to 1000 rows for visualization

## Usage

1. Select a table from the sidebar
2. Click the "📊 Visualize Data" button in the table viewer header
3. Choose a chart type (Bar, Line, Pie, or Scatter)
4. Select X-Axis column (and Y-Axis for non-pie charts)
5. Click "Generate Chart" to create the visualization
6. The chart will appear below with smooth scrolling

## Styling Notes

The visualization section uses the same design system as the rest of the page:
- Glass-effect backgrounds
- Brand color gradients (#6366f1)
- Smooth transitions and hover effects
- Consistent spacing and typography
- Full dark mode support
