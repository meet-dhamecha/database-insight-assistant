// STEP 4: Add all these functions at the END of the <script> section (before the closing </script> tag, around line 837)

// ========== VISUALIZATION FUNCTIONS ==========

// Visualization State
let currentChart = null;
let selectedChartType = 'bar';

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

    xSelect.empty().append('<option value="">Select X-Axis...</option>');
    ySelect.empty().append('<option value="">Select Y-Axis...</option>');

    columns.forEach(col => {
        xSelect.append(`<option value="${col}">${col}</option>`);
        ySelect.append(`<option value="${col}">${col}</option>`);
    });

    // Show section
    vizSection.classList.remove('hidden');
    vizSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// Chart type selection
$(document).on('click', '.chart-type-btn', function () {
    $('.chart-type-btn').removeClass('active border-brand-500 bg-gradient-to-r from-brand-600 to-brand-500 text-white')
        .addClass('border-slate-300 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900/60 dark:text-slate-300');

    $(this).addClass('active border-brand-500 bg-gradient-to-r from-brand-600 to-brand-500 text-white')
        .removeClass('border-slate-300 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900/60 dark:text-slate-300');

    selectedChartType = $(this).data('chart-type');

    // Hide Y-axis for pie charts
    if (selectedChartType === 'pie') {
        $('#y-axis-container').hide();
    } else {
        $('#y-axis-container').show();
    }
});

// Close visualization
$(document).on('click', '#close-viz-btn', function () {
    $('#visualization-section').addClass('hidden');
    if (currentChart) {
        currentChart.destroy();
        currentChart = null;
    }
    $('#chart-container').addClass('hidden');
});

// Generate chart
$(document).on('click', '#generate-chart-btn', async function () {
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
