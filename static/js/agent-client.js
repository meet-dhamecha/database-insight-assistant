/**
 * Multi-Agent AI System - Frontend Integration
 * 
 * This module provides JavaScript functionality for the multi-agent AI system.
 * It allows users to interact with specialized AI agents for database operations.
 */

(function() {
    'use strict';

    // =========================================================================
    // AGENT API CLIENT
    // =========================================================================
    
    class AgentClient {
        constructor() {
            this.sessionId = this.getOrCreateSessionId();
            this.baseUrl = '/api';
        }

        getOrCreateSessionId() {
            let sessionId = localStorage.getItem('agent_session_id');
            if (!sessionId) {
                sessionId = 'session_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
                localStorage.setItem('agent_session_id', sessionId);
            }
            return sessionId;
        }

        getCsrfToken() {
            const cookie = document.cookie.split('; ').find(row => row.startsWith('csrftoken='));
            return cookie ? cookie.split('=')[1] : null;
        }

        async request(url, method = 'GET', data = null) {
            const options = {
                method,
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken(),
                },
                credentials: 'same-origin',
            };

            if (data && method !== 'GET') {
                options.body = JSON.stringify(data);
            }

            const response = await fetch(url, options);
            const result = await response.json();
            
            if (!response.ok) {
                throw new Error(result.error || result.detail || 'Request failed');
            }
            
            return result;
        }

        // Main orchestrated query
        async query(datastoreId, question, agentType = 'auto') {
            return this.request(`${this.baseUrl}/datastores/${datastoreId}/agent/query/`, 'POST', {
                question,
                session_id: this.sessionId,
                agent: agentType,
            });
        }

        // Generate dashboard
        async generateDashboard(datastoreId, prompt) {
            return this.request(`${this.baseUrl}/datastores/${datastoreId}/agent/dashboard/`, 'POST', {
                prompt,
                session_id: this.sessionId,
            });
        }

        // Run analysis
        async analyze(datastoreId, query) {
            return this.request(`${this.baseUrl}/datastores/${datastoreId}/agent/analyze/`, 'POST', {
                query,
                session_id: this.sessionId,
            });
        }

        // Run monitoring
        async monitor(datastoreId, checkType = 'all') {
            return this.request(`${this.baseUrl}/datastores/${datastoreId}/agent/monitor/`, 'POST', {
                check_type: checkType,
            });
        }

        // Get agent status
        async getStatus() {
            return this.request(`${this.baseUrl}/agents/status/`, 'GET');
        }

        // Get session history
        async getSessionHistory() {
            return this.request(`${this.baseUrl}/agents/sessions/${this.sessionId}/`, 'GET');
        }

        // Clear session
        async clearSession() {
            await this.request(`${this.baseUrl}/agents/sessions/${this.sessionId}/`, 'DELETE');
            this.sessionId = this.getOrCreateSessionId();
        }

        // Start new session
        newSession() {
            localStorage.removeItem('agent_session_id');
            this.sessionId = this.getOrCreateSessionId();
            return this.sessionId;
        }
    }


    // =========================================================================
    // AGENT UI MANAGER
    // =========================================================================
    
    class AgentUIManager {
        constructor(containerId) {
            this.container = document.getElementById(containerId);
            this.client = new AgentClient();
            this.currentDatastoreId = null;
            this.conversationHistory = [];
            this.isProcessing = false;
        }

        init(datastoreId) {
            this.currentDatastoreId = datastoreId;
            this.render();
            this.attachEventListeners();
        }

        render() {
            if (!this.container) return;

            this.container.innerHTML = `
                <div class="agent-panel space-y-4">
                    <!-- Agent Type Selector -->
                    <div class="flex flex-wrap gap-2 mb-4">
                        <button type="button" data-agent="auto" class="agent-type-btn active px-4 py-2 rounded-lg text-sm font-medium transition-all">
                            🤖 Auto (Smart Routing)
                        </button>
                        <button type="button" data-agent="sql" class="agent-type-btn px-4 py-2 rounded-lg text-sm font-medium transition-all">
                            💾 SQL Agent
                        </button>
                        <button type="button" data-agent="analyst" class="agent-type-btn px-4 py-2 rounded-lg text-sm font-medium transition-all">
                            📊 Analyst
                        </button>
                        <button type="button" data-agent="reporter" class="agent-type-btn px-4 py-2 rounded-lg text-sm font-medium transition-all">
                            📈 Dashboard
                        </button>
                        <button type="button" data-agent="monitor" class="agent-type-btn px-4 py-2 rounded-lg text-sm font-medium transition-all">
                            🔔 Monitor
                        </button>
                    </div>
                    
                    <!-- Query Input -->
                    <form id="agent-query-form" class="space-y-3">
                        <div class="relative">
                            <textarea id="agent-question" rows="3" 
                                placeholder="Ask anything about your data... (e.g., 'Show top 10 customers by revenue' or 'Analyze sales trends')"
                                class="w-full rounded-xl border-2 border-slate-300 bg-white px-4 py-3 text-sm text-slate-700 shadow-sm transition-all focus:border-brand-500 focus:outline-none focus:ring-4 focus:ring-brand-400/30 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:focus:border-brand-400"></textarea>
                        </div>
                        <div class="flex items-center justify-between">
                            <div class="flex items-center gap-2">
                                <span id="agent-session-badge" class="text-xs text-slate-500 dark:text-slate-400">
                                    Session: <span id="session-id-display"></span>
                                </span>
                                <button type="button" id="new-session-btn" class="text-xs text-brand-600 hover:text-brand-500 underline">
                                    New Session
                                </button>
                            </div>
                            <button type="submit" id="agent-submit-btn"
                                class="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-brand-600 to-brand-500 px-6 py-3 text-sm font-bold text-white shadow-lg transition-all hover:from-brand-500 hover:to-brand-400 hover:shadow-glow disabled:opacity-50 disabled:cursor-not-allowed">
                                <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z"/>
                                </svg>
                                Ask AI Agent
                            </button>
                        </div>
                    </form>
                    
                    <!-- Results Area -->
                    <div id="agent-result" class="min-h-[200px]"></div>
                    
                    <!-- Conversation History -->
                    <div id="agent-history" class="hidden">
                        <h4 class="text-sm font-semibold text-slate-700 dark:text-slate-300 mb-2">Conversation History</h4>
                        <div id="history-list" class="space-y-2 max-h-60 overflow-y-auto"></div>
                    </div>
                </div>
            `;

            this.updateSessionDisplay();
            this.applyAgentButtonStyles();
        }

        applyAgentButtonStyles() {
            const buttons = this.container.querySelectorAll('.agent-type-btn');
            buttons.forEach(btn => {
                if (btn.classList.contains('active')) {
                    btn.className = 'agent-type-btn active px-4 py-2 rounded-lg text-sm font-medium transition-all border-2 border-brand-500 bg-gradient-to-r from-brand-600 to-brand-500 text-white shadow-md';
                } else {
                    btn.className = 'agent-type-btn px-4 py-2 rounded-lg text-sm font-medium transition-all border-2 border-slate-300 bg-white text-slate-700 hover:border-brand-500 hover:bg-brand-50 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-300 dark:hover:border-brand-500';
                }
            });
        }

        updateSessionDisplay() {
            const display = document.getElementById('session-id-display');
            if (display) {
                display.textContent = this.client.sessionId.substring(0, 12) + '...';
            }
        }

        attachEventListeners() {
            // Agent type buttons
            const buttons = this.container.querySelectorAll('.agent-type-btn');
            buttons.forEach(btn => {
                btn.addEventListener('click', () => {
                    buttons.forEach(b => b.classList.remove('active'));
                    btn.classList.add('active');
                    this.applyAgentButtonStyles();
                });
            });

            // Query form
            const form = document.getElementById('agent-query-form');
            if (form) {
                form.addEventListener('submit', async (e) => {
                    e.preventDefault();
                    await this.handleQuery();
                });
            }

            // New session button
            const newSessionBtn = document.getElementById('new-session-btn');
            if (newSessionBtn) {
                newSessionBtn.addEventListener('click', () => {
                    this.client.newSession();
                    this.updateSessionDisplay();
                    this.conversationHistory = [];
                    this.renderHistory();
                });
            }
        }

        async handleQuery() {
            if (this.isProcessing) return;
            if (!this.currentDatastoreId) {
                alert('Please select a datastore first.');
                return;
            }

            const questionInput = document.getElementById('agent-question');
            const question = questionInput?.value.trim();
            if (!question) {
                alert('Please enter a question.');
                return;
            }

            const activeBtn = this.container.querySelector('.agent-type-btn.active');
            const agentType = activeBtn?.dataset.agent || 'auto';

            this.isProcessing = true;
            this.showLoading(agentType);

            const startTime = Date.now();

            try {
                let result;
                
                switch (agentType) {
                    case 'monitor':
                        result = await this.client.monitor(this.currentDatastoreId);
                        break;
                    case 'reporter':
                        result = await this.client.generateDashboard(this.currentDatastoreId, question);
                        break;
                    case 'analyst':
                        result = await this.client.analyze(this.currentDatastoreId, question);
                        break;
                    default:
                        result = await this.client.query(this.currentDatastoreId, question, agentType);
                }

                result.frontend_time = Math.round((Date.now() - startTime) / 1000);
                
                this.renderResult(result, agentType);
                this.addToHistory(question, result);
                
                // Clear input on success
                if (questionInput) questionInput.value = '';

            } catch (error) {
                this.renderError(error.message);
            } finally {
                this.isProcessing = false;
            }
        }

        showLoading(agentType) {
            const resultDiv = document.getElementById('agent-result');
            if (!resultDiv) return;

            const agentLabels = {
                'auto': '🤖 Orchestrator is routing your request...',
                'sql': '💾 SQL Agent is generating query...',
                'analyst': '📊 Analyst is analyzing data...',
                'reporter': '📈 Reporter is generating dashboard...',
                'monitor': '🔔 Monitor is checking data health...',
            };

            resultDiv.innerHTML = `
                <div class="flex items-center gap-3 p-4 bg-brand-50 dark:bg-brand-900/30 rounded-xl border border-brand-200 dark:border-brand-700">
                    <svg class="h-6 w-6 animate-spin text-brand-500" fill="none" viewBox="0 0 24 24">
                        <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                        <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                    </svg>
                    <div>
                        <p class="font-medium text-brand-700 dark:text-brand-300">${agentLabels[agentType] || 'Processing...'}</p>
                        <p class="text-sm text-brand-600 dark:text-brand-400" id="agent-timer">Elapsed: 0s</p>
                    </div>
                </div>
            `;

            // Start timer
            let elapsed = 0;
            const timerInterval = setInterval(() => {
                elapsed++;
                const timerEl = document.getElementById('agent-timer');
                if (timerEl) {
                    timerEl.textContent = `Elapsed: ${elapsed}s`;
                } else {
                    clearInterval(timerInterval);
                }
            }, 1000);

            this._timerInterval = timerInterval;
        }

        renderResult(data, agentType) {
            if (this._timerInterval) {
                clearInterval(this._timerInterval);
            }

            const resultDiv = document.getElementById('agent-result');
            if (!resultDiv) return;

            const success = data.success ?? true;
            const executionTime = data.execution_time ?? data.frontend_time ?? 0;

            let html = `
                <div class="bg-white dark:bg-slate-800 rounded-xl p-4 border border-slate-200 dark:border-slate-700 shadow-lg">
                    <div class="flex items-center justify-between mb-4">
                        <div class="flex items-center gap-2">
                            <span class="text-lg">${success ? '✅' : '❌'}</span>
                            <span class="font-semibold text-slate-700 dark:text-slate-300">
                                ${data.agent || agentType.toUpperCase()} Result
                            </span>
                        </div>
                        <span class="text-xs text-slate-500 dark:text-slate-400 font-mono">
                            ${typeof executionTime === 'number' ? executionTime.toFixed(2) + 's' : executionTime}
                        </span>
                    </div>
            `;

            // Error display
            if (data.error) {
                html += `
                    <div class="bg-rose-50 dark:bg-rose-900/30 rounded-lg p-3 mb-3 border border-rose-200 dark:border-rose-700">
                        <p class="text-rose-700 dark:text-rose-300 text-sm">
                            <strong>Error:</strong> ${this.escapeHtml(data.error)}
                        </p>
                    </div>
                `;
            }

            // Result content based on agent type
            if (data.result) {
                html += this.renderAgentResult(data.result, agentType);
            }

            // Steps/reasoning
            if (data.steps && data.steps.length > 0) {
                html += `
                    <div class="mt-4 border-t border-slate-200 dark:border-slate-700 pt-4">
                        <h4 class="text-sm font-semibold text-slate-600 dark:text-slate-400 mb-2">🧠 Agent Steps</h4>
                        <div class="space-y-1">
                            ${data.steps.map((step, i) => `
                                <div class="text-xs text-slate-500 dark:text-slate-400 flex items-start gap-2">
                                    <span class="text-brand-500">${i + 1}.</span>
                                    <span>${this.escapeHtml(step.content || step)}</span>
                                </div>
                            `).join('')}
                        </div>
                    </div>
                `;
            }

            html += '</div>';
            resultDiv.innerHTML = html;
        }

        renderAgentResult(result, agentType) {
            let html = '';

            // SQL Agent results
            if (result.results && result.results.data) {
                const data = result.results.data;
                const rowCount = result.results.row_count || data.length;
                
                html += `
                    <div class="bg-slate-50 dark:bg-slate-900/50 rounded-lg p-4 mb-3">
                        <h4 class="text-sm font-semibold text-slate-700 dark:text-slate-300 mb-2">
                            📊 Query Results (${rowCount} rows)
                        </h4>
                `;

                if (data.length > 0) {
                    const columns = Object.keys(data[0]);
                    html += `
                        <div class="overflow-x-auto max-h-64 overflow-y-auto">
                            <table class="w-full text-xs">
                                <thead class="sticky top-0 bg-slate-100 dark:bg-slate-900">
                                    <tr>
                                        ${columns.map(col => `
                                            <th class="px-2 py-1 text-left font-semibold text-slate-600 dark:text-slate-300 border-b border-slate-200 dark:border-slate-700">
                                                ${this.escapeHtml(col)}
                                            </th>
                                        `).join('')}
                                    </tr>
                                </thead>
                                <tbody>
                                    ${data.slice(0, 50).map(row => `
                                        <tr class="hover:bg-slate-100 dark:hover:bg-slate-800">
                                            ${columns.map(col => `
                                                <td class="px-2 py-1 text-slate-600 dark:text-slate-300 border-b border-slate-100 dark:border-slate-700/50">
                                                    ${this.escapeHtml(String(row[col] ?? ''))}
                                                </td>
                                            `).join('')}
                                        </tr>
                                    `).join('')}
                                </tbody>
                            </table>
                        </div>
                    `;
                }
                html += '</div>';

                // Show SQL if available
                if (result.plan && result.plan.sql) {
                    const sql = Array.isArray(result.plan.sql) ? result.plan.sql[0] : result.plan.sql;
                    html += `
                        <div class="bg-slate-100 dark:bg-slate-900 rounded-lg p-3 mb-3">
                            <h4 class="text-sm font-semibold text-slate-600 dark:text-slate-400 mb-2">💻 Generated SQL</h4>
                            <pre class="text-xs text-slate-700 dark:text-slate-300 font-mono overflow-x-auto">${this.escapeHtml(sql)}</pre>
                        </div>
                    `;
                }
            }

            // Dashboard results
            if (result.dashboard || result.widgets) {
                const dashboard = result.dashboard || result;
                html += `
                    <div class="bg-purple-50 dark:bg-purple-900/30 rounded-lg p-4">
                        <h4 class="text-sm font-semibold text-purple-700 dark:text-purple-300 mb-2">
                            📈 Dashboard: ${this.escapeHtml(dashboard.title || 'Generated Dashboard')}
                        </h4>
                        <p class="text-sm text-purple-600 dark:text-purple-400 mb-3">
                            ${this.escapeHtml(dashboard.description || '')}
                        </p>
                        ${(dashboard.widgets || []).map(w => `
                            <div class="bg-white dark:bg-slate-800 rounded p-2 mb-2 text-xs">
                                <strong>${this.escapeHtml(w.title || 'Widget')}</strong> (${w.type})
                            </div>
                        `).join('')}
                    </div>
                `;
            }

            // Analysis/Insights results
            if (result.insights || result.analysis_type) {
                const insights = result.insights || {};
                html += `
                    <div class="bg-emerald-50 dark:bg-emerald-900/30 rounded-lg p-4">
                        <h4 class="text-sm font-semibold text-emerald-700 dark:text-emerald-300 mb-2">
                            📊 Analysis Insights
                        </h4>
                        ${insights.summary ? `<p class="text-sm text-emerald-600 dark:text-emerald-400 mb-3">${this.escapeHtml(insights.summary)}</p>` : ''}
                        ${(insights.insights || []).map(i => `
                            <div class="bg-white dark:bg-slate-800 rounded p-2 mb-2">
                                <strong class="text-sm">${this.escapeHtml(i.title || 'Insight')}</strong>
                                <p class="text-xs text-slate-600 dark:text-slate-400">${this.escapeHtml(i.description || '')}</p>
                            </div>
                        `).join('')}
                    </div>
                `;
            }

            // Monitoring results
            if (result.alerts !== undefined || result.monitoring_result) {
                const monitoring = result.monitoring_result || result;
                const alerts = monitoring.alerts || [];
                html += `
                    <div class="bg-amber-50 dark:bg-amber-900/30 rounded-lg p-4">
                        <h4 class="text-sm font-semibold text-amber-700 dark:text-amber-300 mb-2">
                            🔔 Monitoring Results
                        </h4>
                        ${monitoring.summary ? `<p class="text-sm text-amber-600 dark:text-amber-400 mb-3">${this.escapeHtml(monitoring.summary)}</p>` : ''}
                        ${alerts.length > 0 ? `
                            <div class="space-y-2">
                                ${alerts.map(a => `
                                    <div class="bg-white dark:bg-slate-800 rounded p-2 text-xs flex items-start gap-2">
                                        <span class="${a.severity === 'critical' ? 'text-rose-500' : a.severity === 'warning' ? 'text-amber-500' : 'text-blue-500'}">
                                            ${a.severity === 'critical' ? '🔴' : a.severity === 'warning' ? '🟡' : '🔵'}
                                        </span>
                                        <div>
                                            <strong>${this.escapeHtml(a.message || a.type)}</strong>
                                            ${a.recommendation ? `<p class="text-slate-500">${this.escapeHtml(a.recommendation)}</p>` : ''}
                                        </div>
                                    </div>
                                `).join('')}
                            </div>
                        ` : '<p class="text-sm text-emerald-600 dark:text-emerald-400">✅ No issues detected</p>'}
                    </div>
                `;
            }

            // Generic JSON display for unknown structures
            if (!html && result) {
                html = `
                    <div class="bg-slate-50 dark:bg-slate-900/50 rounded-lg p-4">
                        <pre class="text-xs text-slate-700 dark:text-slate-300 font-mono overflow-x-auto whitespace-pre-wrap">
${JSON.stringify(result, null, 2)}
                        </pre>
                    </div>
                `;
            }

            return html;
        }

        renderError(message) {
            if (this._timerInterval) {
                clearInterval(this._timerInterval);
            }

            const resultDiv = document.getElementById('agent-result');
            if (resultDiv) {
                resultDiv.innerHTML = `
                    <div class="bg-rose-50 dark:bg-rose-900/30 rounded-xl p-4 border border-rose-200 dark:border-rose-700">
                        <p class="text-rose-700 dark:text-rose-300 font-medium">❌ Error</p>
                        <p class="text-sm text-rose-600 dark:text-rose-400">${this.escapeHtml(message)}</p>
                    </div>
                `;
            }
        }

        addToHistory(question, result) {
            this.conversationHistory.push({
                question,
                result,
                timestamp: new Date().toISOString(),
            });
            this.renderHistory();
        }

        renderHistory() {
            const historyContainer = document.getElementById('agent-history');
            const historyList = document.getElementById('history-list');
            
            if (!historyContainer || !historyList) return;

            if (this.conversationHistory.length === 0) {
                historyContainer.classList.add('hidden');
                return;
            }

            historyContainer.classList.remove('hidden');
            historyList.innerHTML = this.conversationHistory.slice(-5).reverse().map((h, i) => `
                <div class="bg-slate-50 dark:bg-slate-800 rounded-lg p-2 text-xs">
                    <p class="font-medium text-slate-700 dark:text-slate-300">Q: ${this.escapeHtml(h.question.substring(0, 50))}...</p>
                    <p class="text-slate-500 dark:text-slate-400">
                        ${h.result.success ? '✅' : '❌'} ${new Date(h.timestamp).toLocaleTimeString()}
                    </p>
                </div>
            `).join('');
        }

        escapeHtml(text) {
            if (!text) return '';
            const div = document.createElement('div');
            div.textContent = text;
            return div.innerHTML;
        }
    }


    // =========================================================================
    // GLOBAL EXPORTS
    // =========================================================================
    
    window.AgentClient = AgentClient;
    window.AgentUIManager = AgentUIManager;
    
    // Auto-initialize if container exists
    document.addEventListener('DOMContentLoaded', function() {
        const agentContainer = document.getElementById('agent-query-container');
        if (agentContainer) {
            const datastoreId = agentContainer.dataset.datastoreId;
            if (datastoreId) {
                window.agentUI = new AgentUIManager('agent-query-container');
                window.agentUI.init(datastoreId);
            }
        }
    });

})();
