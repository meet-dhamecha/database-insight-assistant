/**
 * Power BI-like Dashboard Builder
 * 
 * A comprehensive dashboard building system with:
 * - AI-powered single-prompt generation
 * - Drag-and-drop widget layout
 * - Real-time data visualization
 * - Export/Import capabilities
 * - DAX measure support
 * 
 * Usage:
 *   const builder = new PowerBIDashboardBuilder('#dashboard-container', datastoreId);
 *   builder.generateFromPrompt("Create a sales dashboard showing revenue trends...");
 */

class PowerBIDashboardBuilder {
    constructor(containerSelector, datastoreId, options = {}) {
        this.container = document.querySelector(containerSelector);
        this.datastoreId = datastoreId;
        this.csrfToken = this.getCSRFToken();

        // Configuration
        this.options = {
            gridColumns: 12,
            rowHeight: 60,
            gap: 16,
            theme: 'dark',
            ...options
        };

        // State
        this.dashboard = null;
        this.widgets = [];
        this.measures = [];
        this.charts = {};
        this.isEditing = false;
        this.selectedWidget = null;

        // Initialize
        this.init();
    }

    getCSRFToken() {
        const tokenEl = document.querySelector('[name=csrfmiddlewaretoken]');
        return tokenEl ? tokenEl.value : '';
    }

    init() {
        if (!this.container) {
            console.error('Dashboard container not found');
            return;
        }

        this.createUI();
        this.bindEvents();
    }

    // =========================================================================
    // UI CREATION
    // =========================================================================

    createUI() {
        this.container.innerHTML = `
            <div class="powerbi-dashboard" data-theme="${this.options.theme}">
                <!-- Header -->
                <div class="pbi-header">
                    <div class="pbi-header-left">
                        <h2 class="pbi-title">
                            <svg class="pbi-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                                    d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"/>
                            </svg>
                            <span id="pbi-dashboard-name">Power BI Dashboard</span>
                        </h2>
                        <span id="pbi-cache-status" class="pbi-cache-badge">
                            <span class="pbi-cache-dot"></span>
                            <span class="pbi-cache-text">Checking...</span>
                        </span>
                    </div>
                    <div class="pbi-header-actions">
                        <button class="pbi-btn pbi-btn-ghost" id="pbi-refresh-btn" title="Refresh Data">
                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                                    d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/>
                            </svg>
                        </button>
                        <button class="pbi-btn pbi-btn-ghost" id="pbi-export-btn" title="Export Dashboard">
                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                                    d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12"/>
                            </svg>
                        </button>
                        <button class="pbi-btn pbi-btn-ghost" id="pbi-import-btn" title="Import Dashboard">
                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                                    d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/>
                            </svg>
                        </button>
                        <button class="pbi-btn pbi-btn-primary" id="pbi-save-btn">
                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                                    d="M8 7H5a2 2 0 00-2 2v9a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-3m-1 4l-3 3m0 0l-3-3m3 3V4"/>
                            </svg>
                            Save
                        </button>
                    </div>
                </div>
                
                <!-- AI Prompt Section -->
                <div class="pbi-prompt-section" id="pbi-prompt-section">
                    <div class="pbi-prompt-header">
                        <span class="pbi-prompt-badge">✨ AI-Powered</span>
                        <h3>Generate Dashboard from Prompt</h3>
                        <p>Describe what you want to visualize and AI will create a complete dashboard</p>
                    </div>
                    <div class="pbi-prompt-input-wrapper">
                        <textarea id="pbi-prompt-input" class="pbi-prompt-input" 
                            placeholder="Example: Create a sales dashboard showing revenue by region, monthly trends, top customers, and product performance..."
                            rows="2"></textarea>
                        <div class="pbi-prompt-actions">
                            <select id="pbi-widget-count" class="pbi-select">
                                <option value="4">4 Widgets</option>
                                <option value="6" selected>6 Widgets</option>
                                <option value="8">8 Widgets</option>
                            </select>
                            <label class="pbi-checkbox">
                                <input type="checkbox" id="pbi-import-data" checked>
                                <span>Cache Data (Faster)</span>
                            </label>
                            <button class="pbi-btn pbi-btn-primary pbi-btn-lg" id="pbi-generate-btn">
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" 
                                        d="M13 10V3L4 14h7v7l9-11h-7z"/>
                                </svg>
                                Generate Dashboard
                            </button>
                        </div>
                    </div>
                    <div class="pbi-quick-prompts">
                        <span>Quick templates:</span>
                        <button class="pbi-chip" data-prompt="Create a comprehensive overview dashboard with key metrics, trends, and distributions">
                            📊 Overview
                        </button>
                        <button class="pbi-chip" data-prompt="Show sales performance with revenue trends, top products, and customer analysis">
                            💰 Sales
                        </button>
                        <button class="pbi-chip" data-prompt="Analyze time-based trends with month-over-month and year-over-year comparisons">
                            📈 Trends
                        </button>
                        <button class="pbi-chip" data-prompt="Compare categories and show distribution across different dimensions">
                            🔄 Comparison
                        </button>
                    </div>
                </div>
                
                <!-- Loading State -->
                <div class="pbi-loading" id="pbi-loading" style="display: none;">
                    <div class="pbi-loading-spinner"></div>
                    <div class="pbi-loading-text">
                        <h3>🧠 AI is building your dashboard...</h3>
                        <p id="pbi-loading-status">Analyzing schema...</p>
                    </div>
                </div>
                
                <!-- Dashboard Grid -->
                <div class="pbi-grid" id="pbi-grid"></div>
                
                <!-- Empty State -->
                <div class="pbi-empty" id="pbi-empty" style="display: none;">
                    <svg class="pbi-empty-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" 
                            d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"/>
                    </svg>
                    <h3>No Dashboard Yet</h3>
                    <p>Enter a prompt above to generate your Power BI-like dashboard</p>
                </div>
                
                <!-- Hidden file input for import -->
                <input type="file" id="pbi-import-file" accept=".dbia" style="display: none;">
            </div>
        `;

        this.injectStyles();
    }

    injectStyles() {
        if (document.getElementById('powerbi-styles')) return;

        const styles = document.createElement('style');
        styles.id = 'powerbi-styles';
        styles.textContent = `
            .powerbi-dashboard {
                font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
                color: #e2e8f0;
                background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 50%, #0f172a 100%);
                min-height: 100vh;
                padding: 24px;
            }
            
            /* Header */
            .pbi-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 24px;
                padding-bottom: 16px;
                border-bottom: 1px solid rgba(255,255,255,0.1);
            }
            
            .pbi-header-left {
                display: flex;
                align-items: center;
                gap: 16px;
            }
            
            .pbi-title {
                display: flex;
                align-items: center;
                gap: 12px;
                font-size: 1.5rem;
                font-weight: 700;
                margin: 0;
                background: linear-gradient(135deg, #a78bfa 0%, #ec4899 100%);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
            }
            
            .pbi-icon {
                width: 32px;
                height: 32px;
                stroke: #a78bfa;
            }
            
            .pbi-cache-badge {
                display: flex;
                align-items: center;
                gap: 6px;
                padding: 6px 12px;
                background: rgba(255,255,255,0.05);
                border-radius: 20px;
                font-size: 0.75rem;
            }
            
            .pbi-cache-dot {
                width: 8px;
                height: 8px;
                border-radius: 50%;
                background: #fbbf24;
                animation: pulse 2s infinite;
            }
            
            .pbi-cache-badge.active .pbi-cache-dot {
                background: #10b981;
            }
            
            @keyframes pulse {
                0%, 100% { opacity: 1; }
                50% { opacity: 0.5; }
            }
            
            .pbi-header-actions {
                display: flex;
                gap: 8px;
            }
            
            /* Buttons */
            .pbi-btn {
                display: inline-flex;
                align-items: center;
                gap: 8px;
                padding: 10px 16px;
                border: none;
                border-radius: 10px;
                font-size: 0.875rem;
                font-weight: 600;
                cursor: pointer;
                transition: all 0.2s ease;
            }
            
            .pbi-btn svg {
                width: 18px;
                height: 18px;
            }
            
            .pbi-btn-ghost {
                background: transparent;
                color: #94a3b8;
            }
            
            .pbi-btn-ghost:hover {
                background: rgba(255,255,255,0.1);
                color: #e2e8f0;
            }
            
            .pbi-btn-primary {
                background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
                color: white;
                box-shadow: 0 4px 15px rgba(99, 102, 241, 0.4);
            }
            
            .pbi-btn-primary:hover {
                transform: translateY(-2px);
                box-shadow: 0 6px 20px rgba(99, 102, 241, 0.5);
            }
            
            .pbi-btn-lg {
                padding: 12px 24px;
                font-size: 1rem;
            }
            
            /* Prompt Section */
            .pbi-prompt-section {
                background: rgba(255,255,255,0.03);
                border: 1px solid rgba(255,255,255,0.1);
                border-radius: 20px;
                padding: 24px;
                margin-bottom: 24px;
            }
            
            .pbi-prompt-header {
                text-align: center;
                margin-bottom: 20px;
            }
            
            .pbi-prompt-badge {
                display: inline-block;
                padding: 4px 12px;
                background: linear-gradient(135deg, rgba(168,139,250,0.2) 0%, rgba(236,72,153,0.2) 100%);
                border: 1px solid rgba(168,139,250,0.3);
                border-radius: 20px;
                font-size: 0.75rem;
                font-weight: 600;
                color: #c4b5fd;
                margin-bottom: 8px;
            }
            
            .pbi-prompt-header h3 {
                margin: 0 0 8px;
                font-size: 1.25rem;
                font-weight: 700;
            }
            
            .pbi-prompt-header p {
                margin: 0;
                color: #94a3b8;
                font-size: 0.875rem;
            }
            
            .pbi-prompt-input-wrapper {
                display: flex;
                flex-direction: column;
                gap: 12px;
            }
            
            .pbi-prompt-input {
                width: 100%;
                padding: 16px;
                background: rgba(0,0,0,0.3);
                border: 1px solid rgba(255,255,255,0.1);
                border-radius: 12px;
                color: #e2e8f0;
                font-size: 1rem;
                font-family: inherit;
                resize: none;
                transition: border-color 0.2s;
            }
            
            .pbi-prompt-input:focus {
                outline: none;
                border-color: #6366f1;
            }
            
            .pbi-prompt-input::placeholder {
                color: #64748b;
            }
            
            .pbi-prompt-actions {
                display: flex;
                align-items: center;
                justify-content: flex-end;
                gap: 16px;
            }
            
            .pbi-select {
                padding: 10px 16px;
                background: rgba(0,0,0,0.3);
                border: 1px solid rgba(255,255,255,0.1);
                border-radius: 8px;
                color: #e2e8f0;
                font-size: 0.875rem;
            }
            
            .pbi-checkbox {
                display: flex;
                align-items: center;
                gap: 8px;
                color: #94a3b8;
                font-size: 0.875rem;
                cursor: pointer;
            }
            
            .pbi-checkbox input {
                width: 18px;
                height: 18px;
                accent-color: #6366f1;
            }
            
            .pbi-quick-prompts {
                display: flex;
                align-items: center;
                gap: 12px;
                margin-top: 16px;
                padding-top: 16px;
                border-top: 1px solid rgba(255,255,255,0.05);
                color: #64748b;
                font-size: 0.875rem;
            }
            
            .pbi-chip {
                padding: 6px 14px;
                background: rgba(255,255,255,0.05);
                border: 1px solid rgba(255,255,255,0.1);
                border-radius: 20px;
                color: #94a3b8;
                font-size: 0.8rem;
                cursor: pointer;
                transition: all 0.2s;
            }
            
            .pbi-chip:hover {
                background: rgba(99, 102, 241, 0.2);
                border-color: rgba(99, 102, 241, 0.5);
                color: #c4b5fd;
            }
            
            /* Loading */
            .pbi-loading {
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                padding: 60px;
                text-align: center;
            }
            
            .pbi-loading-spinner {
                width: 60px;
                height: 60px;
                border: 4px solid rgba(99, 102, 241, 0.2);
                border-top-color: #6366f1;
                border-radius: 50%;
                animation: spin 1s linear infinite;
                margin-bottom: 24px;
            }
            
            @keyframes spin {
                to { transform: rotate(360deg); }
            }
            
            .pbi-loading-text h3 {
                margin: 0 0 8px;
                font-size: 1.25rem;
            }
            
            .pbi-loading-text p {
                margin: 0;
                color: #94a3b8;
            }
            
            /* Grid */
            .pbi-grid {
                display: grid;
                grid-template-columns: repeat(12, 1fr);
                gap: 16px;
                min-height: 400px;
            }
            
            /* Widget Card */
            .pbi-widget {
                background: rgba(255,255,255,0.03);
                backdrop-filter: blur(20px);
                border: 1px solid rgba(255,255,255,0.08);
                border-radius: 16px;
                overflow: hidden;
                transition: all 0.3s ease;
            }
            
            .pbi-widget:hover {
                border-color: rgba(99, 102, 241, 0.3);
                box-shadow: 0 8px 32px rgba(0,0,0,0.2);
                transform: translateY(-2px);
            }
            
            .pbi-widget-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                padding: 16px;
                border-bottom: 1px solid rgba(255,255,255,0.05);
            }
            
            .pbi-widget-title {
                font-weight: 600;
                font-size: 0.9rem;
                color: #e2e8f0;
            }
            
            .pbi-widget-type {
                padding: 4px 10px;
                background: rgba(99, 102, 241, 0.2);
                border-radius: 20px;
                font-size: 0.7rem;
                font-weight: 600;
                color: #a5b4fc;
                text-transform: uppercase;
            }
            
            .pbi-widget-content {
                padding: 16px;
                height: calc(100% - 60px);
            }
            
            /* KPI Card */
            .pbi-kpi {
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                height: 100%;
                text-align: center;
            }
            
            .pbi-kpi-value {
                font-size: 2.5rem;
                font-weight: 800;
                background: linear-gradient(135deg, #6366f1 0%, #a78bfa 100%);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
            }
            
            .pbi-kpi-label {
                color: #94a3b8;
                font-size: 0.875rem;
                margin-top: 8px;
            }
            
            /* Chart Canvas */
            .pbi-chart-container {
                position: relative;
                height: 100%;
                min-height: 200px;
            }
            
            .pbi-chart-container canvas {
                max-height: 100%;
            }
            
            /* Table Widget */
            .pbi-table-container {
                overflow: auto;
                max-height: 100%;
            }
            
            .pbi-table {
                width: 100%;
                border-collapse: collapse;
                font-size: 0.8rem;
            }
            
            .pbi-table th {
                text-align: left;
                padding: 10px 12px;
                background: rgba(0,0,0,0.3);
                color: #94a3b8;
                font-weight: 600;
                border-bottom: 1px solid rgba(255,255,255,0.1);
            }
            
            .pbi-table td {
                padding: 10px 12px;
                border-bottom: 1px solid rgba(255,255,255,0.05);
            }
            
            .pbi-table tr:hover td {
                background: rgba(99, 102, 241, 0.1);
            }
            
            /* Empty State */
            .pbi-empty {
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                padding: 80px;
                text-align: center;
                color: #64748b;
            }
            
            .pbi-empty-icon {
                width: 80px;
                height: 80px;
                stroke: #4b5563;
                margin-bottom: 24px;
                opacity: 0.5;
            }
            
            .pbi-empty h3 {
                margin: 0 0 8px;
                color: #94a3b8;
            }
            
            .pbi-empty p {
                margin: 0;
            }
            
            /* Error Toast */
            .pbi-toast {
                position: fixed;
                bottom: 24px;
                right: 24px;
                padding: 16px 24px;
                background: #ef4444;
                color: white;
                border-radius: 12px;
                box-shadow: 0 8px 24px rgba(0,0,0,0.3);
                z-index: 1000;
                animation: slideIn 0.3s ease;
            }
            
            @keyframes slideIn {
                from { transform: translateX(100%); opacity: 0; }
                to { transform: translateX(0); opacity: 1; }
            }
        `;
        document.head.appendChild(styles);
    }

    // =========================================================================
    // EVENT BINDING
    // =========================================================================

    bindEvents() {
        // Generate button
        document.getElementById('pbi-generate-btn')?.addEventListener('click', () => {
            const prompt = document.getElementById('pbi-prompt-input')?.value;
            if (prompt) {
                this.generateFromPrompt(prompt);
            }
        });

        // Quick prompts
        document.querySelectorAll('.pbi-chip[data-prompt]').forEach(chip => {
            chip.addEventListener('click', () => {
                const prompt = chip.dataset.prompt;
                document.getElementById('pbi-prompt-input').value = prompt;
                this.generateFromPrompt(prompt);
            });
        });

        // Refresh
        document.getElementById('pbi-refresh-btn')?.addEventListener('click', () => {
            this.refreshData();
        });

        // Export
        document.getElementById('pbi-export-btn')?.addEventListener('click', () => {
            this.exportDashboard();
        });

        // Import
        document.getElementById('pbi-import-btn')?.addEventListener('click', () => {
            document.getElementById('pbi-import-file')?.click();
        });

        document.getElementById('pbi-import-file')?.addEventListener('change', (e) => {
            const file = e.target.files[0];
            if (file) {
                this.importDashboard(file);
            }
        });

        // Save
        document.getElementById('pbi-save-btn')?.addEventListener('click', () => {
            this.saveDashboard();
        });

        // Check cache status on load
        this.checkCacheStatus();
    }

    // =========================================================================
    // CORE FUNCTIONALITY
    // =========================================================================

    async generateFromPrompt(prompt) {
        if (!prompt.trim()) {
            this.showToast('Please enter a prompt');
            return;
        }

        const widgetCount = parseInt(document.getElementById('pbi-widget-count')?.value || '6');
        const importData = document.getElementById('pbi-import-data')?.checked || false;

        this.showLoading('Generating your dashboard...');

        try {
            const response = await fetch(`/api/datastores/${this.datastoreId}/powerbi/generate/`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.csrfToken
                },
                body: JSON.stringify({
                    prompt,
                    widget_count: widgetCount,
                    import_data: importData,
                    save: false
                })
            });

            const data = await response.json();

            if (data.error) {
                throw new Error(data.error);
            }

            this.dashboard = data.dashboard;
            this.renderDashboard(data.dashboard);

            // Update cache status
            if (data.cache_status) {
                this.updateCacheStatus(data.cache_status);
            }

            this.hideLoading();

        } catch (error) {
            this.hideLoading();
            this.showToast(`Generation failed: ${error.message}`);
            console.error('Dashboard generation error:', error);
        }
    }

    renderDashboard(dashboard) {
        const grid = document.getElementById('pbi-grid');
        const empty = document.getElementById('pbi-empty');

        if (!dashboard || !dashboard.widgets || dashboard.widgets.length === 0) {
            grid.style.display = 'none';
            empty.style.display = 'flex';
            return;
        }

        grid.style.display = 'grid';
        empty.style.display = 'none';

        // Update title
        document.getElementById('pbi-dashboard-name').textContent = dashboard.name || 'Dashboard';

        // Clear existing
        grid.innerHTML = '';
        this.charts = {};

        // Render widgets
        dashboard.widgets.forEach((widget, index) => {
            this.renderWidget(grid, widget, index);
        });
    }

    renderWidget(container, widget, index) {
        const widgetEl = document.createElement('div');
        widgetEl.className = 'pbi-widget';
        widgetEl.style.gridColumn = `span ${widget.w || 6}`;
        widgetEl.style.gridRow = `span ${Math.ceil((widget.h || 4) / 2)}`;
        widgetEl.dataset.widgetId = widget.id || `widget-${index}`;

        const widgetId = `widget-${index}`;
        const canvasId = `chart-${index}`;

        let contentHtml = '';

        if (widget.type === 'stat_card' || widget.type === 'kpi') {
            contentHtml = `
                <div class="pbi-kpi">
                    <div class="pbi-kpi-value" id="${widgetId}-value">Loading...</div>
                    <div class="pbi-kpi-label">${widget.y_column || 'Value'}</div>
                </div>
            `;
        } else if (widget.type === 'table') {
            contentHtml = `
                <div class="pbi-table-container" id="${widgetId}-table">
                    <div class="pbi-loading-spinner" style="margin: 20px auto; width: 30px; height: 30px;"></div>
                </div>
            `;
        } else {
            contentHtml = `
                <div class="pbi-chart-container">
                    <canvas id="${canvasId}"></canvas>
                </div>
            `;
        }

        widgetEl.innerHTML = `
            <div class="pbi-widget-header">
                <span class="pbi-widget-title">${widget.title}</span>
                <span class="pbi-widget-type">${widget.type}</span>
            </div>
            <div class="pbi-widget-content">
                ${contentHtml}
            </div>
        `;

        container.appendChild(widgetEl);

        // Load data and render
        this.loadWidgetData(widget, widgetId, canvasId);
    }

    async loadWidgetData(widget, widgetId, canvasId) {
        if (!widget.sql) return;

        try {
            const response = await fetch(`/api/datastores/${this.datastoreId}/execute/`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.csrfToken
                },
                body: JSON.stringify({
                    sql: widget.sql,
                    limit: 100
                })
            });

            const data = await response.json();

            if (data.error) {
                console.error(`Widget ${widgetId} error:`, data.error);
                return;
            }

            const rows = data.rows || [];

            if (widget.type === 'stat_card' || widget.type === 'kpi') {
                this.renderKPI(widgetId, rows, widget);
            } else if (widget.type === 'table') {
                this.renderTable(widgetId, rows, widget);
            } else {
                this.renderChart(canvasId, rows, widget);
            }

        } catch (error) {
            console.error(`Widget ${widgetId} fetch error:`, error);
        }
    }

    renderKPI(widgetId, rows, widget) {
        const valueEl = document.getElementById(`${widgetId}-value`);
        if (!valueEl) return;

        let value = 0;
        if (rows.length > 0) {
            const firstRow = rows[0];
            const keys = Object.keys(firstRow);
            value = firstRow[keys[0]] || firstRow[widget.y_column] || 0;
        }

        // Format number
        const formatted = this.formatNumber(value);
        valueEl.textContent = formatted;
    }

    renderTable(widgetId, rows, widget) {
        const container = document.getElementById(`${widgetId}-table`);
        if (!container || rows.length === 0) return;

        const columns = Object.keys(rows[0]);

        container.innerHTML = `
            <table class="pbi-table">
                <thead>
                    <tr>
                        ${columns.map(col => `<th>${col}</th>`).join('')}
                    </tr>
                </thead>
                <tbody>
                    ${rows.slice(0, 20).map(row => `
                        <tr>
                            ${columns.map(col => {
            const val = row[col];
            const isNum = typeof val === 'number';
            return `<td style="${isNum ? 'text-align: right;' : ''}">${isNum ? this.formatNumber(val) : val}</td>`;
        }).join('')}
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    }

    renderChart(canvasId, rows, widget) {
        const canvas = document.getElementById(canvasId);
        if (!canvas || rows.length === 0) return;

        const ctx = canvas.getContext('2d');

        const xKey = widget.x_column || Object.keys(rows[0])[0];
        const yKey = widget.y_column || Object.keys(rows[0])[1];

        const labels = rows.map(r => r[xKey]);
        const values = rows.map(r => parseFloat(r[yKey]) || 0);

        // Color palette
        const colors = [
            'rgba(99, 102, 241, 0.8)',
            'rgba(168, 85, 247, 0.8)',
            'rgba(236, 72, 153, 0.8)',
            'rgba(34, 197, 94, 0.8)',
            'rgba(234, 179, 8, 0.8)',
            'rgba(239, 68, 68, 0.8)'
        ];

        const chartType = this.mapChartType(widget.type);
        const isPie = ['pie', 'doughnut'].includes(chartType);

        if (this.charts[canvasId]) {
            this.charts[canvasId].destroy();
        }

        this.charts[canvasId] = new Chart(ctx, {
            type: chartType,
            data: {
                labels: labels,
                datasets: [{
                    label: yKey,
                    data: values,
                    backgroundColor: isPie ? colors : colors[0],
                    borderColor: isPie ? '#1e293b' : colors[0].replace('0.8', '1'),
                    borderWidth: isPie ? 2 : 3,
                    borderRadius: isPie ? 0 : 6,
                    tension: 0.4,
                    fill: widget.type === 'area'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: isPie,
                        position: 'bottom',
                        labels: {
                            color: '#94a3b8',
                            usePointStyle: true,
                            font: { size: 11 }
                        }
                    }
                },
                scales: isPie ? {} : {
                    x: {
                        grid: { color: 'rgba(255,255,255,0.05)' },
                        ticks: { color: '#64748b', font: { size: 10 } }
                    },
                    y: {
                        grid: { color: 'rgba(255,255,255,0.05)' },
                        ticks: { color: '#64748b', font: { size: 10 } },
                        beginAtZero: true
                    }
                }
            }
        });
    }

    mapChartType(type) {
        const map = {
            'bar': 'bar',
            'line': 'line',
            'pie': 'pie',
            'doughnut': 'doughnut',
            'area': 'line',
            'scatter': 'scatter'
        };
        return map[type.toLowerCase()] || 'bar';
    }

    formatNumber(n) {
        if (typeof n !== 'number') n = parseFloat(n);
        if (isNaN(n)) return n;
        if (Math.abs(n) >= 1000000) return (n / 1000000).toFixed(1) + 'M';
        if (Math.abs(n) >= 1000) return (n / 1000).toFixed(1) + 'K';
        return n.toLocaleString(undefined, { maximumFractionDigits: 2 });
    }

    // =========================================================================
    // CACHE MANAGEMENT
    // =========================================================================

    async checkCacheStatus() {
        try {
            const response = await fetch(`/api/datastores/${this.datastoreId}/powerbi/cache/`);
            const data = await response.json();
            this.updateCacheStatus(data);
        } catch (error) {
            console.error('Cache status check failed:', error);
        }
    }

    updateCacheStatus(status) {
        const badge = document.getElementById('pbi-cache-status');
        const text = badge?.querySelector('.pbi-cache-text');

        if (!badge || !text) return;

        if (status.total_cached_tables > 0) {
            badge.classList.add('active');
            text.textContent = `Import Mode: ${status.total_rows?.toLocaleString() || 0} rows cached`;
        } else {
            badge.classList.remove('active');
            text.textContent = 'Direct Query Mode';
        }
    }

    // =========================================================================
    // EXPORT / IMPORT
    // =========================================================================

    async exportDashboard() {
        if (!this.dashboard) {
            this.showToast('No dashboard to export');
            return;
        }

        // For now, export as JSON (actual .dbia export needs saved dashboard ID)
        const blob = new Blob([JSON.stringify(this.dashboard, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${this.dashboard.name || 'dashboard'}.json`;
        a.click();
        URL.revokeObjectURL(url);
    }

    async importDashboard(file) {
        try {
            const formData = new FormData();
            formData.append('file', file);

            const response = await fetch(`/api/datastores/${this.datastoreId}/powerbi/import/`, {
                method: 'POST',
                headers: {
                    'X-CSRFToken': this.csrfToken
                },
                body: formData
            });

            const data = await response.json();

            if (data.error) {
                throw new Error(data.error);
            }

            this.showToast(`Dashboard "${data.name}" imported successfully!`, 'success');

            // Optionally reload
            window.location.reload();

        } catch (error) {
            this.showToast(`Import failed: ${error.message}`);
        }
    }

    async saveDashboard() {
        if (!this.dashboard) {
            this.showToast('No dashboard to save');
            return;
        }

        try {
            const response = await fetch(`/api/datastores/${this.datastoreId}/dashboards/`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.csrfToken
                },
                body: JSON.stringify({
                    name: this.dashboard.name,
                    description: this.dashboard.description,
                    layout_config: this.dashboard
                })
            });

            const data = await response.json();

            if (data.error) {
                throw new Error(data.error);
            }

            this.showToast('Dashboard saved successfully!', 'success');

        } catch (error) {
            this.showToast(`Save failed: ${error.message}`);
        }
    }

    async refreshData() {
        if (!this.dashboard) return;

        // Reload all widget data
        this.renderDashboard(this.dashboard);
    }

    // =========================================================================
    // UI HELPERS
    // =========================================================================

    showLoading(message) {
        const loading = document.getElementById('pbi-loading');
        const status = document.getElementById('pbi-loading-status');
        const grid = document.getElementById('pbi-grid');
        const empty = document.getElementById('pbi-empty');

        if (loading) loading.style.display = 'flex';
        if (status) status.textContent = message;
        if (grid) grid.style.display = 'none';
        if (empty) empty.style.display = 'none';
    }

    hideLoading() {
        const loading = document.getElementById('pbi-loading');
        if (loading) loading.style.display = 'none';
    }

    showToast(message, type = 'error') {
        const toast = document.createElement('div');
        toast.className = 'pbi-toast';
        toast.style.background = type === 'success' ? '#10b981' : '#ef4444';
        toast.textContent = message;
        document.body.appendChild(toast);

        setTimeout(() => {
            toast.remove();
        }, 4000);
    }
}

// Export for use
window.PowerBIDashboardBuilder = PowerBIDashboardBuilder;
