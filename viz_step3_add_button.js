// STEP 3: Add this code in the renderTableRows function, after line 593 where header.append(summary) is called
// Add this to create the "Visualize Data" button

const vizButton = $('<button type="button" id="show-viz-btn" class="rounded-lg bg-gradient-to-r from-cyan-600 to-cyan-500 px-4 py-2 text-sm font-bold text-white shadow-md transition-all hover:from-cyan-500 hover:to-cyan-400 hover:shadow-glow">📊 Visualize Data</button>');
vizButton.on('click', showVisualization);
header.append(vizButton);
