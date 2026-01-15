/**
 * Data Modeling Enhanced - Phase 2: Visual Overhaul
 * 
 * This module provides advanced visual features for the data modeling canvas:
 * - Layout algorithms (Star, Snowflake, Force-directed, Circular, Grid)
 * - Enhanced relationship lines with Bezier curves
 * - Crow's foot cardinality markers
 * - Interactive zoom & pan with minimap
 * - Context menus
 * - Path highlighting
 * - Export capabilities (PNG/SVG)
 * 
 * @version 2.0.0
 * @author Database Insight AI
 */

// ============================================================================
// LAYOUT ENGINE - Provides multiple layout algorithms
// ============================================================================
class LayoutEngine {
    constructor(options = {}) {
        this.nodeWidth = options.nodeWidth || 180;
        this.nodeHeight = options.nodeHeight || 200;
        this.padding = options.padding || 50;
        this.animations = options.animations !== false;
        this.animationDuration = options.animationDuration || 500;
    }

    /**
     * Apply a layout to the given nodes
     * @param {string} layoutType - Layout algorithm name
     * @param {Array} nodes - Array of node objects
     * @param {Array} edges - Array of edge objects
     * @param {Object} canvasDimensions - { width, height }
     * @returns {Array} Updated nodes with new positions
     */
    applyLayout(layoutType, nodes, edges, canvasDimensions) {
        const layoutFn = this[`_layout${layoutType.charAt(0).toUpperCase() + layoutType.slice(1)}`];
        if (!layoutFn) {
            console.warn(`Unknown layout type: ${layoutType}`);
            return nodes;
        }
        return layoutFn.call(this, nodes, edges, canvasDimensions);
    }

    /**
     * Star Schema Layout - Fact tables in center, dimensions around
     */
    _layoutStar(nodes, edges, { width, height }) {
        const centerX = width / 2;
        const centerY = height / 2;
        
        // Classify nodes
        const factNodes = nodes.filter(n => this._isFactTable(n));
        const dimNodes = nodes.filter(n => !this._isFactTable(n));
        
        // Position fact tables in center
        factNodes.forEach((node, i) => {
            node.x = centerX - this.nodeWidth / 2 + (i * 30);
            node.y = centerY - this.nodeHeight / 2 + (i * 30);
        });
        
        // Position dimensions in a circle
        const radius = Math.max(300, dimNodes.length * 40);
        const startAngle = -Math.PI / 2;
        
        dimNodes.forEach((node, i) => {
            const angle = startAngle + (2 * Math.PI * i / dimNodes.length);
            node.x = centerX + radius * Math.cos(angle) - this.nodeWidth / 2;
            node.y = centerY + radius * Math.sin(angle) - this.nodeHeight / 2;
        });
        
        return nodes;
    }

    /**
     * Snowflake Layout - Hierarchical with multiple dimension levels
     */
    _layoutSnowflake(nodes, edges, { width, height }) {
        const centerX = width / 2;
        const centerY = height / 2;
        
        // Build adjacency map
        const adjacency = this._buildAdjacencyMap(edges);
        
        // Classify nodes into layers
        const factNodes = nodes.filter(n => this._isFactTable(n));
        const directDims = [];
        const indirectDims = [];
        
        nodes.forEach(node => {
            if (this._isFactTable(node)) return;
            
            // Check if directly connected to a fact table
            const isDirectlyConnected = factNodes.some(fact => 
                adjacency[node.id]?.includes(fact.id) || adjacency[fact.id]?.includes(node.id)
            );
            
            if (isDirectlyConnected) {
                directDims.push(node);
            } else {
                indirectDims.push(node);
            }
        });
        
        // Position facts in center
        factNodes.forEach((node, i) => {
            node.x = centerX - this.nodeWidth / 2 + (i * 30);
            node.y = centerY - this.nodeHeight / 2 + (i * 30);
        });
        
        // Inner ring - direct dimensions
        const innerRadius = 300;
        directDims.forEach((node, i) => {
            const angle = -Math.PI / 2 + (2 * Math.PI * i / directDims.length);
            node.x = centerX + innerRadius * Math.cos(angle) - this.nodeWidth / 2;
            node.y = centerY + innerRadius * Math.sin(angle) - this.nodeHeight / 2;
        });
        
        // Outer ring - indirect dimensions
        const outerRadius = 500;
        indirectDims.forEach((node, i) => {
            const angle = -Math.PI / 2 + (2 * Math.PI * i / indirectDims.length) + Math.PI / (indirectDims.length || 1);
            node.x = centerX + outerRadius * Math.cos(angle) - this.nodeWidth / 2;
            node.y = centerY + outerRadius * Math.sin(angle) - this.nodeHeight / 2;
        });
        
        return nodes;
    }

    /**
     * Horizontal Flow Layout - Left to right data flow
     */
    _layoutHorizontal(nodes, edges, { width, height }) {
        const adjacency = this._buildAdjacencyMap(edges);
        const levels = this._assignLevels(nodes, edges, adjacency);
        
        const levelCounts = {};
        levels.forEach(l => levelCounts[l] = (levelCounts[l] || 0) + 1);
        
        const maxLevel = Math.max(...levels, 0);
        const levelWidth = (width - this.padding * 2) / (maxLevel + 1);
        
        // Track position within each level
        const levelPositions = {};
        
        nodes.forEach((node, i) => {
            const level = levels[i];
            levelPositions[level] = levelPositions[level] || 0;
            
            const nodesInLevel = levelCounts[level];
            const levelHeight = height / (nodesInLevel + 1);
            
            node.x = this.padding + level * levelWidth;
            node.y = levelHeight * (levelPositions[level] + 1) - this.nodeHeight / 2;
            
            levelPositions[level]++;
        });
        
        return nodes;
    }

    /**
     * Circular Layout - All nodes in a circle
     */
    _layoutCircular(nodes, edges, { width, height }) {
        const centerX = width / 2;
        const centerY = height / 2;
        const radius = Math.min(width, height) * 0.35;
        
        nodes.forEach((node, i) => {
            const angle = (2 * Math.PI * i / nodes.length) - Math.PI / 2;
            node.x = centerX + radius * Math.cos(angle) - this.nodeWidth / 2;
            node.y = centerY + radius * Math.sin(angle) - this.nodeHeight / 2;
        });
        
        return nodes;
    }

    /**
     * Grid Layout - Organized rows and columns
     */
    _layoutGrid(nodes, edges, { width, height }) {
        const cols = Math.ceil(Math.sqrt(nodes.length));
        const gapX = (width - this.padding * 2) / cols;
        const gapY = this.nodeHeight + 60;
        
        nodes.forEach((node, i) => {
            const col = i % cols;
            const row = Math.floor(i / cols);
            node.x = this.padding + col * gapX;
            node.y = this.padding + row * gapY;
        });
        
        return nodes;
    }

    /**
     * Force-Directed Layout - Physics-based simulation
     */
    _layoutForceDirected(nodes, edges, { width, height }) {
        // Create simulation
        const simulation = d3.forceSimulation(nodes)
            .force('link', d3.forceLink(edges).id(d => d.id).distance(200))
            .force('charge', d3.forceManyBody().strength(-500))
            .force('center', d3.forceCenter(width / 2, height / 2))
            .force('collision', d3.forceCollide().radius(this.nodeWidth / 2 + 20))
            .stop();
        
        // Run simulation synchronously
        for (let i = 0; i < 300; i++) simulation.tick();
        
        // Ensure nodes stay within bounds
        nodes.forEach(node => {
            node.x = Math.max(this.padding, Math.min(width - this.nodeWidth - this.padding, node.x));
            node.y = Math.max(this.padding, Math.min(height - this.nodeHeight - this.padding, node.y));
        });
        
        return nodes;
    }

    // Helper methods
    _isFactTable(node) {
        const name = (node.name || '').toLowerCase();
        const type = (node.tableType || node.classification || '').toLowerCase();
        return type === 'fact' || name.includes('fact') || 
               name.startsWith('f_') || name.startsWith('fact_');
    }

    _buildAdjacencyMap(edges) {
        const adj = {};
        edges.forEach(edge => {
            const source = edge.source?.id || edge.source || edge.from_table;
            const target = edge.target?.id || edge.target || edge.to_table;
            adj[source] = adj[source] || [];
            adj[target] = adj[target] || [];
            adj[source].push(target);
            adj[target].push(source);
        });
        return adj;
    }

    _assignLevels(nodes, edges, adjacency) {
        const levels = new Array(nodes.length).fill(0);
        const nodeMap = {};
        nodes.forEach((n, i) => nodeMap[n.id] = i);
        
        // Find root nodes (fact tables or nodes with no incoming edges)
        const incomingCounts = {};
        edges.forEach(e => {
            const target = e.target?.id || e.target || e.to_table;
            incomingCounts[target] = (incomingCounts[target] || 0) + 1;
        });
        
        const roots = nodes.filter(n => !incomingCounts[n.id] || this._isFactTable(n));
        
        // BFS to assign levels
        const visited = new Set();
        const queue = roots.map(n => ({ node: n, level: 0 }));
        
        while (queue.length > 0) {
            const { node, level } = queue.shift();
            if (visited.has(node.id)) continue;
            visited.add(node.id);
            
            const idx = nodeMap[node.id];
            if (idx !== undefined) levels[idx] = level;
            
            (adjacency[node.id] || []).forEach(neighborId => {
                if (!visited.has(neighborId)) {
                    const neighborNode = nodes.find(n => n.id === neighborId);
                    if (neighborNode) {
                        queue.push({ node: neighborNode, level: level + 1 });
                    }
                }
            });
        }
        
        return levels;
    }
}


// ============================================================================
// BEZIER PATH CALCULATOR - Creates smooth curved lines between nodes
// ============================================================================
class BezierPathCalculator {
    constructor(options = {}) {
        this.curvature = options.curvature || 0.5;
        this.minControlDistance = options.minControlDistance || 50;
    }

    /**
     * Calculate a Bezier curve path between two points
     * @param {Object} source - { x, y, width, height }
     * @param {Object} target - { x, y, width, height }
     * @param {string} direction - 'horizontal' or 'vertical' or 'auto'
     * @returns {string} SVG path d attribute
     */
    calculatePath(source, target, direction = 'auto') {
        // Calculate connection points (center of each side)
        const sourcePoint = this._getConnectionPoint(source, target, 'source');
        const targetPoint = this._getConnectionPoint(target, source, 'target');
        
        // Determine curve direction
        const dx = targetPoint.x - sourcePoint.x;
        const dy = targetPoint.y - sourcePoint.y;
        
        if (direction === 'auto') {
            direction = Math.abs(dx) > Math.abs(dy) ? 'horizontal' : 'vertical';
        }
        
        // Calculate control points
        const controlPoints = this._calculateControlPoints(sourcePoint, targetPoint, direction);
        
        // Build path
        return `M ${sourcePoint.x} ${sourcePoint.y} C ${controlPoints.cp1.x} ${controlPoints.cp1.y}, ${controlPoints.cp2.x} ${controlPoints.cp2.y}, ${targetPoint.x} ${targetPoint.y}`;
    }

    /**
     * Calculate path for self-referencing relationships
     */
    calculateSelfReferencePath(node) {
        const x = node.x + node.width;
        const y = node.y + node.height / 2;
        const loopSize = 40;
        
        return `M ${x} ${y} C ${x + loopSize} ${y - loopSize}, ${x + loopSize} ${y + loopSize}, ${x} ${y}`;
    }

    _getConnectionPoint(node, otherNode, role) {
        const cx = node.x + (node.width || 180) / 2;
        const cy = node.y + (node.height || 200) / 2;
        const ocx = otherNode.x + (otherNode.width || 180) / 2;
        const ocy = otherNode.y + (otherNode.height || 200) / 2;
        
        const dx = ocx - cx;
        const dy = ocy - cy;
        const angle = Math.atan2(dy, dx);
        
        const w = (node.width || 180) / 2;
        const h = (node.height || 200) / 2;
        
        // Determine which side to connect from
        if (Math.abs(dx) > Math.abs(dy)) {
            // Connect from left or right
            return {
                x: cx + (dx > 0 ? w : -w),
                y: cy + dy * 0.2
            };
        } else {
            // Connect from top or bottom
            return {
                x: cx + dx * 0.2,
                y: cy + (dy > 0 ? h : -h)
            };
        }
    }

    _calculateControlPoints(source, target, direction) {
        const dx = target.x - source.x;
        const dy = target.y - source.y;
        const distance = Math.sqrt(dx * dx + dy * dy);
        const offset = Math.max(this.minControlDistance, distance * this.curvature);
        
        if (direction === 'horizontal') {
            return {
                cp1: { x: source.x + offset, y: source.y },
                cp2: { x: target.x - offset, y: target.y }
            };
        } else {
            return {
                cp1: { x: source.x, y: source.y + offset },
                cp2: { x: target.x, y: target.y - offset }
            };
        }
    }
}


// ============================================================================
// CARDINALITY MARKER RENDERER - Crow's foot and relationship symbols
// ============================================================================
class CardinalityMarkerRenderer {
    constructor(svg) {
        this.svg = svg;
        this._initDefs();
    }

    _initDefs() {
        // Create SVG defs for markers
        let defs = this.svg.select('defs');
        if (defs.empty()) {
            defs = this.svg.append('defs');
        }

        // Arrow marker (one side)
        this._createArrowMarker(defs, 'arrow-one', '#94a3b8');
        this._createArrowMarker(defs, 'arrow-one-active', '#3b82f6');
        this._createArrowMarker(defs, 'arrow-one-bidirectional', '#10b981');

        // Crow's foot marker (many side)
        this._createCrowsFootMarker(defs, 'crows-foot', '#94a3b8');
        this._createCrowsFootMarker(defs, 'crows-foot-active', '#3b82f6');
        this._createCrowsFootMarker(defs, 'crows-foot-bidirectional', '#10b981');

        // Circle marker (optional relationship)
        this._createCircleMarker(defs, 'circle-optional', '#94a3b8');
    }

    _createArrowMarker(defs, id, color) {
        const marker = defs.append('marker')
            .attr('id', id)
            .attr('viewBox', '0 0 10 10')
            .attr('refX', 9)
            .attr('refY', 5)
            .attr('markerWidth', 8)
            .attr('markerHeight', 8)
            .attr('orient', 'auto-start-reverse');

        marker.append('path')
            .attr('d', 'M 0 0 L 10 5 L 0 10 z')
            .attr('fill', color);
    }

    _createCrowsFootMarker(defs, id, color) {
        const marker = defs.append('marker')
            .attr('id', id)
            .attr('viewBox', '0 0 20 20')
            .attr('refX', 18)
            .attr('refY', 10)
            .attr('markerWidth', 12)
            .attr('markerHeight', 12)
            .attr('orient', 'auto-start-reverse');

        // Draw crow's foot shape
        marker.append('path')
            .attr('d', 'M 0 10 L 15 0 M 0 10 L 15 10 M 0 10 L 15 20')
            .attr('stroke', color)
            .attr('stroke-width', 2)
            .attr('fill', 'none');
    }

    _createCircleMarker(defs, id, color) {
        const marker = defs.append('marker')
            .attr('id', id)
            .attr('viewBox', '0 0 10 10')
            .attr('refX', 5)
            .attr('refY', 5)
            .attr('markerWidth', 6)
            .attr('markerHeight', 6)
            .attr('orient', 'auto');

        marker.append('circle')
            .attr('cx', 5)
            .attr('cy', 5)
            .attr('r', 4)
            .attr('fill', 'none')
            .attr('stroke', color)
            .attr('stroke-width', 1.5);
    }

    /**
     * Get marker IDs based on relationship type
     * @param {string} type - Relationship type (e.g., '1:*', '*:1', '1:1')
     * @param {boolean} isActive - Whether the relationship is active
     * @param {boolean} isBidirectional - Whether cross-filter is bidirectional
     */
    getMarkers(type, isActive = true, isBidirectional = false) {
        const suffix = isBidirectional ? '-bidirectional' : (isActive ? '-active' : '');
        
        const markers = {
            '1:*': { start: `url(#arrow-one${suffix})`, end: `url(#crows-foot${suffix})` },
            '*:1': { start: `url(#crows-foot${suffix})`, end: `url(#arrow-one${suffix})` },
            '1:1': { start: `url(#arrow-one${suffix})`, end: `url(#arrow-one${suffix})` },
            '*:*': { start: `url(#crows-foot${suffix})`, end: `url(#crows-foot${suffix})` },
        };
        
        return markers[type] || markers['*:1'];
    }
}


// ============================================================================
// CONTEXT MENU MANAGER - Right-click menus for tables, relationships, canvas
// ============================================================================
class ContextMenuManager {
    constructor(options = {}) {
        this.container = options.container || document.body;
        this.menuElement = null;
        this.callbacks = options.callbacks || {};
        this._init();
    }

    _init() {
        // Create menu element
        this.menuElement = document.createElement('div');
        this.menuElement.className = 'context-menu hidden';
        this.menuElement.innerHTML = `
            <div class="context-menu-content">
                <div class="context-menu-items"></div>
            </div>
        `;
        document.body.appendChild(this.menuElement);

        // Close on click outside
        document.addEventListener('click', () => this.hide());
        document.addEventListener('contextmenu', (e) => {
            if (!this.menuElement.contains(e.target)) {
                this.hide();
            }
        });

        // Add styles
        this._addStyles();
    }

    _addStyles() {
        if (document.getElementById('context-menu-styles')) return;
        
        const style = document.createElement('style');
        style.id = 'context-menu-styles';
        style.textContent = `
            .context-menu {
                position: fixed;
                z-index: 9999;
                min-width: 180px;
                background: white;
                border-radius: 12px;
                box-shadow: 0 10px 40px rgba(0,0,0,0.15), 0 2px 10px rgba(0,0,0,0.1);
                border: 1px solid rgba(0,0,0,0.08);
                padding: 6px;
                overflow: hidden;
            }
            .dark .context-menu {
                background: #1e293b;
                border-color: #334155;
            }
            .context-menu.hidden {
                display: none;
            }
            .context-menu-item {
                display: flex;
                align-items: center;
                gap: 10px;
                padding: 10px 14px;
                font-size: 13px;
                font-weight: 500;
                color: #374151;
                border-radius: 8px;
                cursor: pointer;
                transition: all 0.15s;
            }
            .dark .context-menu-item {
                color: #e2e8f0;
            }
            .context-menu-item:hover {
                background: #f1f5f9;
            }
            .dark .context-menu-item:hover {
                background: #334155;
            }
            .context-menu-item.danger {
                color: #ef4444;
            }
            .context-menu-item.danger:hover {
                background: #fef2f2;
            }
            .dark .context-menu-item.danger:hover {
                background: rgba(239, 68, 68, 0.1);
            }
            .context-menu-divider {
                height: 1px;
                background: #e5e7eb;
                margin: 6px 0;
            }
            .dark .context-menu-divider {
                background: #334155;
            }
            .context-menu-item-icon {
                width: 16px;
                height: 16px;
                opacity: 0.7;
            }
        `;
        document.head.appendChild(style);
    }

    /**
     * Show context menu for a table
     */
    showTableMenu(event, tableData) {
        event.preventDefault();
        event.stopPropagation();

        const items = [
            { icon: '📋', label: 'View Details', action: 'viewDetails' },
            { icon: '🏷️', label: 'Classify Table', action: 'classifyTable' },
            { icon: '✏️', label: 'Edit Metadata', action: 'editMetadata' },
            { divider: true },
            { icon: '🔗', label: 'Create Relationship From...', action: 'createRelFrom' },
            { icon: '↔️', label: 'Highlight Connections', action: 'highlightConnections' },
            { divider: true },
            { icon: '📐', label: 'Toggle Collapse', action: 'toggleCollapse' },
            { icon: '👁️', label: 'Hide Table', action: 'hideTable', className: 'danger' },
        ];

        this._showMenu(event, items, 'table', tableData);
    }

    /**
     * Show context menu for a relationship
     */
    showRelationshipMenu(event, relationshipData) {
        event.preventDefault();
        event.stopPropagation();

        const items = [
            { icon: '📋', label: 'View Properties', action: 'viewProperties' },
            { icon: '✏️', label: 'Edit Relationship', action: 'editRelationship' },
            { divider: true },
            { icon: relationshipData.is_active ? '⏸️' : '▶️', label: relationshipData.is_active ? 'Deactivate' : 'Activate', action: 'toggleActive' },
            { icon: '↔️', label: 'Toggle Cross-filter', action: 'toggleCrossFilter' },
            { divider: true },
            { icon: '🗑️', label: 'Delete Relationship', action: 'deleteRelationship', className: 'danger' },
        ];

        this._showMenu(event, items, 'relationship', relationshipData);
    }

    /**
     * Show context menu for the canvas
     */
    showCanvasMenu(event) {
        event.preventDefault();

        const items = [
            { icon: '➕', label: 'Add Relationship', action: 'addRelationship' },
            { icon: '🔍', label: 'Auto-Detect Relationships', action: 'autoDetect' },
            { divider: true },
            { icon: '⭐', label: 'Star Schema Layout', action: 'layoutStar' },
            { icon: '❄️', label: 'Snowflake Layout', action: 'layoutSnowflake' },
            { icon: '→', label: 'Horizontal Layout', action: 'layoutHorizontal' },
            { icon: '⚪', label: 'Circular Layout', action: 'layoutCircular' },
            { icon: '📊', label: 'Grid Layout', action: 'layoutGrid' },
            { divider: true },
            { icon: '📷', label: 'Export as PNG', action: 'exportPng' },
            { icon: '📄', label: 'Export as SVG', action: 'exportSvg' },
        ];

        this._showMenu(event, items, 'canvas', null);
    }

    _showMenu(event, items, type, data) {
        const itemsContainer = this.menuElement.querySelector('.context-menu-items');
        itemsContainer.innerHTML = '';

        items.forEach(item => {
            if (item.divider) {
                const divider = document.createElement('div');
                divider.className = 'context-menu-divider';
                itemsContainer.appendChild(divider);
            } else {
                const menuItem = document.createElement('div');
                menuItem.className = `context-menu-item ${item.className || ''}`;
                menuItem.innerHTML = `
                    <span class="context-menu-item-icon">${item.icon}</span>
                    <span>${item.label}</span>
                `;
                menuItem.addEventListener('click', () => {
                    this.hide();
                    if (this.callbacks[item.action]) {
                        this.callbacks[item.action](data, type);
                    }
                });
                itemsContainer.appendChild(menuItem);
            }
        });

        // Position menu
        const x = Math.min(event.clientX, window.innerWidth - 200);
        const y = Math.min(event.clientY, window.innerHeight - 300);
        
        this.menuElement.style.left = `${x}px`;
        this.menuElement.style.top = `${y}px`;
        this.menuElement.classList.remove('hidden');
    }

    hide() {
        this.menuElement.classList.add('hidden');
    }
}


// ============================================================================
// PATH HIGHLIGHTER - Highlights connected tables and relationships
// ============================================================================
class PathHighlighter {
    constructor(svg) {
        this.svg = svg;
        this.highlightedNodes = new Set();
        this.highlightedEdges = new Set();
    }

    /**
     * Highlight all nodes and edges connected to the given node
     */
    highlightConnections(nodeId, edges) {
        this.clearHighlight();

        // Find connected edges
        const connectedEdges = edges.filter(e => 
            e.source === nodeId || e.target === nodeId ||
            e.from_table === nodeId || e.to_table === nodeId
        );

        // Find connected nodes
        const connectedNodeIds = new Set([nodeId]);
        connectedEdges.forEach(e => {
            connectedNodeIds.add(e.source || e.from_table);
            connectedNodeIds.add(e.target || e.to_table);
        });

        // Apply highlight styles
        this.svg.selectAll('.table-group').each(function() {
            const node = d3.select(this);
            const nodeData = node.datum();
            if (!connectedNodeIds.has(nodeData?.id)) {
                node.classed('dimmed', true);
                node.style('opacity', 0.3);
            } else {
                node.classed('highlighted', true);
            }
        });

        this.svg.selectAll('.link-group').each(function() {
            const link = d3.select(this);
            const linkData = link.datum();
            const source = linkData?.source || linkData?.from_table;
            const target = linkData?.target || linkData?.to_table;
            
            if (source === nodeId || target === nodeId) {
                link.classed('highlighted', true);
                link.select('.relationship-line').style('stroke-width', 3);
            } else {
                link.classed('dimmed', true);
                link.style('opacity', 0.2);
            }
        });

        this.highlightedNodes = connectedNodeIds;
    }

    /**
     * Highlight the shortest path between two nodes
     */
    highlightPath(sourceId, targetId, edges) {
        this.clearHighlight();
        
        // Build adjacency map
        const adj = {};
        edges.forEach(e => {
            const s = e.source || e.from_table;
            const t = e.target || e.to_table;
            adj[s] = adj[s] || [];
            adj[t] = adj[t] || [];
            adj[s].push({ node: t, edge: e });
            adj[t].push({ node: s, edge: e });
        });

        // BFS to find path
        const visited = new Set();
        const queue = [{ node: sourceId, path: [sourceId], edges: [] }];
        let resultPath = null;

        while (queue.length > 0 && !resultPath) {
            const { node, path, edges: pathEdges } = queue.shift();
            if (node === targetId) {
                resultPath = { nodes: path, edges: pathEdges };
                break;
            }
            if (visited.has(node)) continue;
            visited.add(node);

            (adj[node] || []).forEach(({ node: neighbor, edge }) => {
                if (!visited.has(neighbor)) {
                    queue.push({
                        node: neighbor,
                        path: [...path, neighbor],
                        edges: [...pathEdges, edge]
                    });
                }
            });
        }

        if (resultPath) {
            const pathNodeIds = new Set(resultPath.nodes);
            
            // Dim non-path elements
            this.svg.selectAll('.table-group').each(function() {
                const node = d3.select(this);
                const nodeData = node.datum();
                if (!pathNodeIds.has(nodeData?.id)) {
                    node.style('opacity', 0.3);
                }
            });

            // Highlight path edges
            this.svg.selectAll('.link-group').each(function() {
                const link = d3.select(this);
                if (!resultPath.edges.includes(link.datum())) {
                    link.style('opacity', 0.2);
                } else {
                    link.select('.relationship-line')
                        .style('stroke', '#6366f1')
                        .style('stroke-width', 3);
                }
            });
        }
    }

    /**
     * Clear all highlights
     */
    clearHighlight() {
        this.svg.selectAll('.table-group')
            .classed('dimmed', false)
            .classed('highlighted', false)
            .style('opacity', 1);
        
        this.svg.selectAll('.link-group')
            .classed('dimmed', false)
            .classed('highlighted', false)
            .style('opacity', 1)
            .select('.relationship-line')
            .style('stroke-width', null)
            .style('stroke', null);
        
        this.highlightedNodes.clear();
        this.highlightedEdges.clear();
    }
}


// ============================================================================
// CANVAS EXPORTER - Export canvas as PNG/SVG/PDF
// ============================================================================
class CanvasExporter {
    constructor(svgElement) {
        this.svg = svgElement;
    }

    /**
     * Export canvas as PNG
     */
    async exportPng(filename = 'data-model.png', scale = 2) {
        const svgData = this._prepareSvgData();
        const canvas = document.createElement('canvas');
        const ctx = canvas.getContext('2d');
        
        const width = this.svg.node().getBoundingClientRect().width * scale;
        const height = this.svg.node().getBoundingClientRect().height * scale;
        
        canvas.width = width;
        canvas.height = height;
        
        // Fill background
        ctx.fillStyle = document.documentElement.classList.contains('dark') ? '#0f172a' : '#ffffff';
        ctx.fillRect(0, 0, width, height);
        
        // Draw SVG
        const img = new Image();
        const blob = new Blob([svgData], { type: 'image/svg+xml;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        
        return new Promise((resolve, reject) => {
            img.onload = () => {
                ctx.drawImage(img, 0, 0, width, height);
                URL.revokeObjectURL(url);
                
                canvas.toBlob(blob => {
                    const link = document.createElement('a');
                    link.download = filename;
                    link.href = URL.createObjectURL(blob);
                    link.click();
                    URL.revokeObjectURL(link.href);
                    resolve();
                }, 'image/png');
            };
            img.onerror = reject;
            img.src = url;
        });
    }

    /**
     * Export canvas as SVG
     */
    exportSvg(filename = 'data-model.svg') {
        const svgData = this._prepareSvgData();
        const blob = new Blob([svgData], { type: 'image/svg+xml;charset=utf-8' });
        
        const link = document.createElement('a');
        link.download = filename;
        link.href = URL.createObjectURL(blob);
        link.click();
        URL.revokeObjectURL(link.href);
    }

    _prepareSvgData() {
        // Clone SVG
        const clone = this.svg.node().cloneNode(true);
        
        // Add styles inline
        const styles = document.querySelectorAll('style');
        let cssText = '';
        styles.forEach(style => cssText += style.textContent);
        
        const styleEl = document.createElementNS('http://www.w3.org/2000/svg', 'style');
        styleEl.textContent = cssText;
        clone.insertBefore(styleEl, clone.firstChild);
        
        // Add XML declaration and namespaces
        clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
        clone.setAttribute('xmlns:xlink', 'http://www.w3.org/1999/xlink');
        
        return new XMLSerializer().serializeToString(clone);
    }
}


// ============================================================================
// MINIMAP CONTROLLER - Synced minimap with viewport indicator
// ============================================================================
class MinimapController {
    constructor(mainSvg, minimapSvg, viewportElement) {
        this.mainSvg = mainSvg;
        this.minimapSvg = minimapSvg;
        this.viewport = viewportElement;
        this.scale = 0.15;
        this._initDrag();
    }

    /**
     * Update minimap with current canvas state
     */
    update(nodes, edges, currentTransform) {
        const miniG = this.minimapSvg.select('g.minimap-content');
        if (miniG.empty()) {
            this.minimapSvg.append('g').attr('class', 'minimap-content');
        }

        const g = this.minimapSvg.select('g.minimap-content');
        g.selectAll('*').remove();

        // Draw simplified nodes
        nodes.forEach(node => {
            g.append('rect')
                .attr('x', node.x * this.scale)
                .attr('y', node.y * this.scale + 20)
                .attr('width', 180 * this.scale)
                .attr('height', (node.h || 100) * this.scale)
                .attr('rx', 2)
                .attr('fill', this._getNodeColor(node))
                .attr('stroke', '#94a3b8')
                .attr('stroke-width', 0.5);
        });

        // Draw simplified edges
        edges.forEach(edge => {
            const source = nodes.find(n => n.id === (edge.source || edge.from_table));
            const target = nodes.find(n => n.id === (edge.target || edge.to_table));
            if (source && target) {
                g.append('line')
                    .attr('x1', (source.x + 90) * this.scale)
                    .attr('y1', (source.y + 50) * this.scale + 20)
                    .attr('x2', (target.x + 90) * this.scale)
                    .attr('y2', (target.y + 50) * this.scale + 20)
                    .attr('stroke', '#94a3b8')
                    .attr('stroke-width', 0.5);
            }
        });

        // Update viewport indicator
        this._updateViewport(currentTransform);
    }

    _updateViewport(transform) {
        if (!this.viewport || !transform) return;

        const mainRect = this.mainSvg.node().getBoundingClientRect();
        const minimapRect = this.minimapSvg.node().getBoundingClientRect();

        const viewWidth = mainRect.width / transform.k * this.scale;
        const viewHeight = mainRect.height / transform.k * this.scale;
        const viewX = -transform.x / transform.k * this.scale + 10;
        const viewY = -transform.y / transform.k * this.scale + 20;

        this.viewport.style.width = `${Math.max(20, viewWidth)}px`;
        this.viewport.style.height = `${Math.max(15, viewHeight)}px`;
        this.viewport.style.left = `${Math.max(0, Math.min(minimapRect.width - viewWidth, viewX))}px`;
        this.viewport.style.top = `${Math.max(15, Math.min(minimapRect.height - viewHeight, viewY))}px`;
    }

    _getNodeColor(node) {
        const type = (node.tableType || node.classification || '').toLowerCase();
        const colors = {
            'fact': '#3b82f6',
            'dimension': '#10b981',
            'date': '#8b5cf6',
            'bridge': '#f59e0b',
            'scd_type_2': '#06b6d4',
        };
        return colors[type] || '#6366f1';
    }

    _initDrag() {
        if (!this.viewport) return;

        let startX, startY, startLeft, startTop;

        this.viewport.addEventListener('mousedown', (e) => {
            e.preventDefault();
            startX = e.clientX;
            startY = e.clientY;
            startLeft = parseInt(this.viewport.style.left) || 0;
            startTop = parseInt(this.viewport.style.top) || 0;

            const onMove = (e) => {
                const dx = e.clientX - startX;
                const dy = e.clientY - startY;
                this.viewport.style.left = `${startLeft + dx}px`;
                this.viewport.style.top = `${startTop + dy}px`;
                
                // Sync main canvas (would need zoom reference)
                if (this.onViewportDrag) {
                    this.onViewportDrag(dx / this.scale, dy / this.scale);
                }
            };

            const onUp = () => {
                document.removeEventListener('mousemove', onMove);
                document.removeEventListener('mouseup', onUp);
            };

            document.addEventListener('mousemove', onMove);
            document.addEventListener('mouseup', onUp);
        });
    }
}


// ============================================================================
// EXPORT MODULE
// ============================================================================
window.DataModelingEnhanced = {
    LayoutEngine,
    BezierPathCalculator,
    CardinalityMarkerRenderer,
    ContextMenuManager,
    PathHighlighter,
    CanvasExporter,
    MinimapController,
    version: '2.0.0'
};

console.log('📊 Data Modeling Enhanced v2.0.0 loaded');
