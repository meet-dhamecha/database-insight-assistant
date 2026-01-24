# 🎨 Database Insight Assistant - UI/UX Design System

**Version:** 1.0  
**Theme:** Light Mode Only  
**Last Updated:** January 16, 2026  
**Status:** Design Reference Document

---

## 📋 Table of Contents

1. [Design System Overview](#design-system-overview)
2. [Color Palette](#color-palette)
3. [Typography](#typography)
4. [Page Designs](#page-designs)
   - [Home Page (index.html)](#1-home-page)
   - [Power BI Dashboard (powerbi_dashboard.html)](#2-power-bi-dashboard)
   - [Data Modeling (data_modeling.html)](#3-data-modeling)
   - [Datastore Explorer (datastore_detail.html)](#4-datastore-explorer)
   - [Advanced DAX Builder (advanced_dax_builder.html)](#5-advanced-dax-builder)
   - [Reports (reports.html)](#6-reports-page)
   - [Dashboard Builder (dashboard_builder.html)](#7-dashboard-builder)
   - [Data Transformation (data_transformation.html)](#8-data-transformation)
5. [Upcoming Features (Not Yet Implemented)](#upcoming-features)
6. [Component Library](#component-library)

---

## 🎯 Design System Overview

### Design Philosophy
- **Clean & Professional**: Inspired by Power BI and modern SaaS applications
- **Glassmorphism**: Subtle frosted glass effects with soft shadows
- **Accessibility First**: High contrast, readable typography
- **Micro-interactions**: Smooth animations and hover effects
- **Consistent Spacing**: 8px grid system

### Light Mode Theme Principles
- Primary background: Soft gradient from slate-50 to indigo-100
- Cards: White with subtle shadows
- Text: Dark slate tones for readability
- Accents: Vibrant indigo/brand colors for CTAs

---

## 🎨 Color Palette (Light Mode)

### Primary Colors
```css
--brand-50: #eef2ff;    /* Lightest - Backgrounds */
--brand-100: #e0e7ff;   /* Light - Hover states */
--brand-200: #c7d2fe;   /* Soft - Borders */
--brand-300: #a5b4fc;   /* Medium - Icons */
--brand-400: #818cf8;   /* Accent - Secondary buttons */
--brand-500: #6366f1;   /* Primary - Main brand color */
--brand-600: #4f46e5;   /* Strong - Primary buttons */
--brand-700: #4338ca;   /* Deep - Active states */
```

### Semantic Colors
```css
/* Success */
--emerald-500: #10b981;
--emerald-100: #d1fae5;

/* Warning */
--amber-500: #f59e0b;
--amber-100: #fef3c7;

/* Error */
--red-500: #ef4444;
--red-100: #fee2e2;

/* Info */
--blue-500: #3b82f6;
--blue-100: #dbeafe;
```

### Neutral Colors
```css
--slate-50: #f8fafc;    /* Page background */
--slate-100: #f1f5f9;   /* Card backgrounds */
--slate-200: #e2e8f0;   /* Borders */
--slate-400: #94a3b8;   /* Muted text */
--slate-600: #475569;   /* Body text */
--slate-900: #0f172a;   /* Headings */
```

---

## 📝 Typography

### Font Family
```css
font-family: 'Inter', system-ui, -apple-system, sans-serif;
```

### Type Scale
| Element | Size | Weight | Color |
|---------|------|--------|-------|
| H1 | 36px | 800 (Extra Bold) | slate-900 |
| H2 | 24px | 700 (Bold) | slate-900 |
| H3 | 20px | 600 (Semi Bold) | slate-800 |
| Body | 16px | 400 (Regular) | slate-600 |
| Small | 14px | 500 (Medium) | slate-500 |
| Caption | 12px | 500 (Medium) | slate-400 |

---

## 📄 Page Designs

---

### 1. Home Page
**File:** `index.html`  
**Purpose:** Main dashboard with data source management and query interface

#### Layout Structure
```
┌─────────────────────────────────────────────────────────────────┐
│  HEADER (Gradient: slate-900 → indigo-900 → slate-900)          │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │ 🗄️ Database Explorer          [Dashboard] [☀️ Light Theme] ││
│  └─────────────────────────────────────────────────────────────┘│
├─────────────────────────────────────────────────────────────────┤
│  MAIN CONTENT (Background: gradient slate-50 → blue-50 → indigo-100)
│                                                                 │
│  ┌──────────────────────┐  ┌──────────────────────────────────┐│
│  │  DATA SOURCES PANEL  │  │     DATASTORES LIST              ││
│  │  ┌────────────────┐  │  │  ┌────────────────────────────┐  ││
│  │  │ [Upload Files] │  │  │  │ 📁 Sales Database           │  ││
│  │  │ [Connect Online]│  │  │  │    SQLite • 15 tables       │  ││
│  │  └────────────────┘  │  │  │    ○ Primary  ☐ Include     │  ││
│  │                      │  │  ├────────────────────────────┤  ││
│  │  Upload Zone:        │  │  │ 🌐 Production PostgreSQL    │  ││
│  │  ┌────────────────┐  │  │  │    PostgreSQL • 42 tables   │  ││
│  │  │  ☁️ Drag & Drop │  │  │  │    ○ Primary  ☐ Include     │  ││
│  │  │  or click here  │  │  │  └────────────────────────────┘  ││
│  │  └────────────────┘  │  │                                    ││
│  └──────────────────────┘  └──────────────────────────────────┘│
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │  QUERY SECTION                                              ││
│  │  ┌──────────────────────────────────────────────────────┐  ││
│  │  │ [🤖 AI Query] [🧠 Multi-Agent] [⚡ Direct SQL] │ [📊]  ││
│  │  └──────────────────────────────────────────────────────┘  ││
│  │  AI Model: [🌟 Gemini 2.5 Flash ▾]                         ││
│  │                                                              ││
│  │  ┌──────────────────────────────────────────────────────┐  ││
│  │  │ Ask about your data...                                │  ││
│  │  │                                                        │  ││
│  │  └──────────────────────────────────────────────────────┘  ││
│  │  [⚡ Run AI Query]                                         ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │  RESULTS SECTION (Dynamic)                                  ││
│  │  ┌────────┐ ┌────────┐ ┌────────┐                          ││
│  │  │ Table  │ │ Chart  │ │ SQL    │                          ││
│  │  └────────┘ └────────┘ └────────┘                          ││
│  └─────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────┘
```

#### Design Specifications

**Header**
- Height: 80px
- Background: `linear-gradient(to right, #0f172a, #312e81, #0f172a)`
- Logo: 48x48px rounded-xl with gradient background
- Title: Gradient text (white → blue-200)

**Data Sources Card**
- Border-radius: 24px (rounded-3xl)
- Background: `rgba(255, 255, 255, 0.7)` with `backdrop-filter: blur(20px)`
- Border: `1px solid rgba(255, 255, 255, 0.3)`
- Shadow: `0 25px 50px -12px rgba(0, 0, 0, 0.1)`
- Padding: 32px

**Upload Zone (Improved Design)**
```css
.upload-zone {
  background: linear-gradient(135deg, #eef2ff 0%, #e0e7ff 100%);
  border: 2px dashed #6366f1;
  border-radius: 16px;
  padding: 48px 32px;
  transition: all 0.3s ease;
}

.upload-zone:hover {
  border-color: #4f46e5;
  background: linear-gradient(135deg, #e0e7ff 0%, #c7d2fe 100%);
  box-shadow: 0 0 40px rgba(99, 102, 241, 0.2);
}
```

**Database Type Selector Buttons**
```css
.db-type-btn {
  border: 2px solid #e2e8f0;
  border-radius: 12px;
  padding: 16px;
  background: white;
  transition: all 0.2s ease;
}

.db-type-btn:hover {
  border-color: #6366f1;
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(99, 102, 241, 0.15);
}

.db-type-btn.selected {
  border-color: #10b981;
  background: #ecfdf5;
}
```

**Query Mode Tabs**
```css
.query-tab {
  padding: 8px 16px;
  border-radius: 8px;
  font-weight: 600;
  transition: all 0.2s ease;
}

.query-tab.active {
  background: white;
  color: #4f46e5;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
}
```

**Primary Button (Run Query)**
```css
.btn-primary {
  background: linear-gradient(135deg, #4f46e5 0%, #6366f1 100%);
  color: white;
  padding: 14px 32px;
  border-radius: 16px;
  font-weight: 700;
  box-shadow: 0 0 40px rgba(99, 102, 241, 0.3);
  transition: all 0.3s ease;
}

.btn-primary:hover {
  background: linear-gradient(135deg, #6366f1 0%, #818cf8 100%);
  box-shadow: 0 0 60px rgba(99, 102, 241, 0.4);
  transform: translateY(-2px);
}
```

---

### 2. Power BI Dashboard
**File:** `powerbi_dashboard.html`  
**Purpose:** AI-powered dashboard generation with interactive widgets

#### Layout Structure
```
┌─────────────────────────────────────────────────────────────────┐
│  NAVIGATION BAR                                                 │
│  🗄️ Database Insight AI | Power BI Dashboard    [☀️] [← Back] │
├──────────────────┬──────────────────────────────────────────────┤
│  SIDEBAR (320px) │  MAIN CANVAS                                 │
│                  │                                              │
│  ┌────────────┐  │  ┌─────────────────────────────────────────┐│
│  │DATA SOURCE │  │  │  DASHBOARD HEADER                       ││
│  │[Select ▾]  │  │  │  Sales Analysis Dashboard    [Live]     ││
│  │[⚡Import]  │  │  │  Comprehensive revenue insights...      ││
│  │Status: ●   │  │  │  [🔄 Refresh] [💾 Save] [📤 Export]     ││
│  └────────────┘  │  └─────────────────────────────────────────┘│
│                  │                                              │
│  ┌────────────┐  │  ┌─────────────────────────────────────────┐│
│  │AI INSIGHTS │  │  │  SLICERS / FILTERS                      ││
│  │[Prompt...] │  │  │  [Region ▾] [Date Range] [Category ▾]   ││
│  │Complexity: │  │  │                         [Clear All]     ││
│  │[6 Widgets] │  │  └─────────────────────────────────────────┘│
│  │[✓ Cache]   │  │                                              │
│  │            │  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────┐│
│  │[Synthesize]│  │  │ $1.2M   │ │ 15,234  │ │ 89.4%   │ │+12%││
│  │            │  │  │ Revenue │ │ Orders  │ │Retention│ │Growth│
│  │[Templates] │  │  └─────────┘ └─────────┘ └─────────┘ └─────┘│
│  └────────────┘  │                                              │
│                  │  ┌─────────────────┐ ┌─────────────────────┐│
│  ┌────────────┐  │  │  📊 BAR CHART   │ │  📈 LINE CHART      ││
│  │SAVED       │  │  │                 │ │                     ││
│  │REPORTS     │  │  │  ████           │ │      ╱╲             ││
│  │            │  │  │  ████  ███      │ │   ╱╲╱  ╲╱╲          ││
│  │ ○ Sales Q4 │  │  │  ████  ███ ██   │ │ ╱╱       ╲          ││
│  │ ○ Revenue  │  │  └─────────────────┘ └─────────────────────┘│
│  │ ○ KPIs     │  │                                              │
│  └────────────┘  │  ┌─────────────────┐ ┌─────────────────────┐│
│                  │  │  🥧 PIE CHART   │ │  📋 DATA TABLE      ││
│                  │  │     ╱▓▓╲        │ │  Name  | Value      ││
│                  │  │   ╱▓▓▓▓▓▓╲      │ │  ─────────────      ││
│                  │  │   ╲░░░░░╱       │ │  Item A | $500      ││
│                  │  └─────────────────┘ └─────────────────────┘│
└──────────────────┴──────────────────────────────────────────────┘
```

#### Widget Card Design
```css
.widget-card {
  background: white;
  border-radius: 16px;
  padding: 24px;
  border: 1px solid #e2e8f0;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
  transition: all 0.3s ease;
}

.widget-card:hover {
  border-color: rgba(139, 92, 246, 0.3);
  box-shadow: 0 20px 40px -12px rgba(0, 0, 0, 0.15);
}
```

#### KPI Card Design
```css
.kpi-card {
  background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%);
  border-radius: 16px;
  padding: 20px 24px;
  border: 1px solid #e2e8f0;
  position: relative;
  overflow: hidden;
}

.kpi-card::after {
  content: '';
  position: absolute;
  top: -50%;
  left: -50%;
  width: 200%;
  height: 200%;
  background: radial-gradient(circle, rgba(99, 102, 241, 0.05) 0%, transparent 70%);
}

.kpi-value {
  font-size: 32px;
  font-weight: 800;
  color: #0f172a;
  line-height: 1;
}

.kpi-label {
  font-size: 13px;
  font-weight: 600;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-top: 4px;
}

.kpi-change.positive {
  color: #10b981;
  background: #ecfdf5;
  padding: 4px 8px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 700;
}
```

---

### 3. Data Modeling
**File:** `data_modeling.html`  
**Purpose:** Visual relationship diagram with Power BI-style table cards

#### Layout Structure
```
┌─────────────────────────────────────────────────────────────────┐
│  HEADER                                                         │
│  🗄️ Data Modeling | Visualize & Manage Relationships           │
│  [Select DataStore ▾]                    [☀️ Light] [← Home]   │
├─────────────────────────────────────────────────────────────────┤
│  TOOLBAR                                                        │
│  [🔍 Auto-Detect] [+ New] [⚙️ Manage] │ Layouts ▾ │ [±] [Fit]  │
│  Legend: ■ Fact ■ Dimension ■ Date │ ── Active ╌╌ Inactive     │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────────────────────────────────────┐ ┌────────────┐│
│  │  CANVAS (SVG with D3.js)                    │ │ PROPERTIES ││
│  │                                             │ │            ││
│  │    ┌──────────┐         ┌──────────┐       │ │Relationships│
│  │    │ Orders   │ ───────→│ Customers│       │ │ ● Orders→   ││
│  │    │──────────│    1:*  │──────────│       │ │   Customers ││
│  │    │ order_id │         │customer_id│      │ │ ● Products→ ││
│  │    │ date     │         │ name     │       │ │   Categories││
│  │    │ total    │         │ email    │       │ │            ││
│  │    └──────────┘         └──────────┘       │ ├────────────┤│
│  │           │                                 │ │ Details    ││
│  │           │ 1:*                             │ │ From: Orders││
│  │           ▼                                 │ │ To: Custs  ││
│  │    ┌──────────┐                            │ │ Type: 1:*  ││
│  │    │ Products │                            │ │ [Active ✓] ││
│  │    │──────────│                            │ │            ││
│  │    │product_id│                            │ │[🗑️ Delete] ││
│  │    │ name     │                            │ │            ││
│  │    │ price    │                            │ └────────────┘│
│  │    └──────────┘                            │               │
│  │                      ┌────────┐            │               │
│  │                      │Minimap │            │               │
│  └──────────────────────┴────────┴────────────┘               │
└─────────────────────────────────────────────────────────────────┘
```

#### Table Card (Power BI Style)
```css
.table-card-container {
  background: white;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  min-width: 180px;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
  overflow: hidden;
}

.table-card-header {
  height: 6px;
  border-radius: 8px 8px 0 0;
}

.table-card-header.fact { background: #3b82f6; }
.table-card-header.dimension { background: #10b981; }
.table-card-header.date { background: #8b5cf6; }

.table-card-title-area {
  padding: 12px 16px;
  background: #fafafa;
  border-bottom: 1px solid #e5e7eb;
}

.table-card-title {
  font-size: 13px;
  font-weight: 600;
  color: #1f2937;
}

.table-card-row-count {
  font-size: 10px;
  color: #9ca3af;
}

.table-card-column {
  padding: 8px 16px;
  font-size: 12px;
  color: #4b5563;
  border-bottom: 1px solid #f3f4f6;
  display: flex;
  align-items: center;
  gap: 8px;
}

.table-card-column:last-child {
  border-bottom: none;
}

.column-icon.pk { color: #f59e0b; }
.column-icon.fk { color: #10b981; }
.column-type {
  font-size: 10px;
  color: #9ca3af;
  margin-left: auto;
}
```

#### Relationship Line
```css
.relationship-line {
  stroke: #94a3b8;
  stroke-width: 2;
  fill: none;
  marker-end: url(#arrowhead);
}

.relationship-line.active {
  stroke: #3b82f6;
  stroke-width: 2.5;
}

.relationship-line.inactive {
  stroke: #9ca3af;
  stroke-dasharray: 8, 4;
  opacity: 0.7;
}

.relationship-line:hover {
  stroke: #6366f1;
  stroke-width: 3;
  filter: drop-shadow(0 0 8px rgba(99, 102, 241, 0.5));
}

.cardinality-badge {
  background: white;
  border: 1px solid #e5e7eb;
  border-radius: 4px;
  padding: 2px 6px;
  font-size: 10px;
  font-weight: 700;
  color: #374151;
}
```

---

### 4. Datastore Explorer
**File:** `datastore_detail.html`  
**Purpose:** Table viewer with data quality metrics

#### Layout Structure
```
┌─────────────────────────────────────────────────────────────────┐
│  HEADER                                                         │
│  🗄️ Datastore Explorer                          [☀️] [← Back] │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │  DATASTORE INFO CARD                                        ││
│  │  📁 Sales Database (SQLite)                                 ││
│  │  Uploaded: Jan 15, 2026 • 15 tables • 156MB                ││
│  │  [📥 Download] [🔄 Refresh] [🗑️ Delete] [📊 Dashboard]     ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│  ┌────────────────┬────────────────────────────────────────────┐│
│  │  TABLE LIST    │  TABLE VIEWER                               ││
│  │                │                                              ││
│  │  🔍 Search...  │  ┌────────────────────────────────────────┐ ││
│  │                │  │  ORDERS TABLE                          │ ││
│  │  ┌──────────┐  │  │  500,000 rows • 8 columns              │ ││
│  │  │ ● orders │  │  │  Quality Score: 94/100 ████████░░      │ ││
│  │  │   500K   │  │  └────────────────────────────────────────┘ ││
│  │  └──────────┘  │                                              ││
│  │  ┌──────────┐  │  ┌────────────────────────────────────────┐ ││
│  │  │ customers│  │  │  ID  │ Date       │ Customer │ Total   │ ││
│  │  │   50K    │  │  │──────┼────────────┼──────────┼─────────│ ││
│  │  └──────────┘  │  │  1   │ 2026-01-15 │ John D.  │ $156.00 │ ││
│  │  ┌──────────┐  │  │  2   │ 2026-01-14 │ Jane S.  │ $89.50  │ ││
│  │  │ products │  │  │  3   │ 2026-01-14 │ Bob W.   │ $234.00 │ ││
│  │  │   2K     │  │  │  ... │ ...        │ ...      │ ...     │ ││
│  │  └──────────┘  │  └────────────────────────────────────────┘ ││
│  │                │                                              ││
│  │                │  [◀ Prev] Page 1 of 50 [Next ▶]             ││
│  └────────────────┴────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────┘
```

#### Table List Item
```css
.table-list-item {
  padding: 12px 16px;
  border-radius: 12px;
  border: 2px solid transparent;
  background: white;
  cursor: pointer;
  transition: all 0.2s ease;
  margin-bottom: 8px;
}

.table-list-item:hover {
  border-color: #c7d2fe;
  background: #f8fafc;
  transform: translateX(4px);
}

.table-list-item.selected {
  border-color: #6366f1;
  background: #eef2ff;
  box-shadow: 0 0 0 4px rgba(99, 102, 241, 0.1);
}

.table-name {
  font-weight: 600;
  color: #1f2937;
  font-size: 14px;
}

.table-row-count {
  font-size: 12px;
  color: #64748b;
}
```

#### Quality Score Indicator
```css
.quality-score {
  display: flex;
  align-items: center;
  gap: 12px;
}

.quality-bar {
  flex: 1;
  height: 8px;
  background: #e2e8f0;
  border-radius: 4px;
  overflow: hidden;
}

.quality-bar-fill {
  height: 100%;
  border-radius: 4px;
  transition: width 0.5s ease;
}

.quality-bar-fill.excellent { background: linear-gradient(90deg, #10b981, #34d399); }
.quality-bar-fill.good { background: linear-gradient(90deg, #3b82f6, #60a5fa); }
.quality-bar-fill.fair { background: linear-gradient(90deg, #f59e0b, #fbbf24); }
.quality-bar-fill.poor { background: linear-gradient(90deg, #ef4444, #f87171); }

.quality-label {
  font-size: 14px;
  font-weight: 700;
}
.quality-label.excellent { color: #10b981; }
.quality-label.good { color: #3b82f6; }
.quality-label.fair { color: #f59e0b; }
.quality-label.poor { color: #ef4444; }
```

---

### 5. Advanced DAX Builder
**File:** `advanced_dax_builder.html`  
**Purpose:** Power BI-like formula builder with AI assistance

#### Layout Structure
```
┌─────────────────────────────────────────────────────────────────┐
│  HEADER (Gradient: amber tones)                                 │
│  📐 Advanced DAX Builder | Power BI-style Measures              │
│  [LLM: Gemini ●]                               [← Home]        │
├──────────────────┬──────────────────────────────────────────────┤
│  FUNCTION        │  FORMULA EDITOR                              │
│  LIBRARY         │                                              │
│                  │  ┌────────────────────────────────────────┐ │
│  🔍 Search...    │  │  Measure Name: [Total Sales______]     │ │
│                  │  └────────────────────────────────────────┘ │
│  ▼ AGGREGATION   │                                              │
│    SUM           │  ┌────────────────────────────────────────┐ │
│    AVERAGE       │  │  = SUM ( Sales[Amount] )               │ │
│    COUNT         │  │                                         │ │
│    MIN / MAX     │  │  ▓▓▓▓ ▓▓▓▓▓ ( ▓▓▓▓▓[▓▓▓▓▓▓] )         │ │
│                  │  │  func  table  col                       │ │
│  ▼ TIME INTEL    │  │                                         │ │
│    DATEADD       │  └────────────────────────────────────────┘ │
│    SAMEPERIOD    │                                              │
│    DATESYTD      │  Status: ✓ Valid                            │
│                  │                                              │
│  ▼ FILTER        │  ┌───────────────────────────────────────┐  │
│    CALCULATE     │  │  QUICK ACTIONS                         │  │
│    FILTER        │  │  [📋 YoY%] [📋 MoM%] [📋 YTD]          │  │
│    ALL           │  │  [📋 Margin%] [📋 Rank] [📋 Running]   │  │
│                  │  └───────────────────────────────────────┘  │
│  ▼ LOGICAL       │                                              │
│    IF / SWITCH   │  ┌────────────────────────────────────────┐ │
│    IFERROR       │  │  AI GENERATE                            │ │
│                  │  │  [Describe what you want to calculate]  │ │
├──────────────────┤  │  [🧠 Generate with AI]                  │ │
│  SCHEMA          │  └────────────────────────────────────────┘ │
│                  │                                              │
│  ▼ Sales         │  ┌────────────────────────────────────────┐ │
│    Amount        │  │  RESULT PREVIEW                         │ │
│    Date          │  │  Total Sales: $1,234,567.89             │ │
│    ProductID     │  │  Rows affected: 15,234                  │ │
│  ▼ Products      │  │  [Execute] [Save Measure]               │ │
│    Name          │  └────────────────────────────────────────┘ │
│    Price         │                                              │
└──────────────────┴──────────────────────────────────────────────┘
```

#### DAX Editor Styling
```css
.dax-editor {
  background: #1e1e1e;
  border-radius: 12px;
  padding: 20px;
  font-family: 'Fira Code', 'Consolas', monospace;
  font-size: 14px;
  line-height: 1.6;
  color: #d4d4d4;
  min-height: 200px;
  border: 2px solid #374151;
}

.dax-editor:focus {
  border-color: #6366f1;
  box-shadow: 0 0 0 4px rgba(99, 102, 241, 0.1);
}

/* Syntax Highlighting */
.dax-function { color: #dcdcaa; font-weight: 600; }
.dax-table { color: #4ec9b0; }
.dax-column { color: #9cdcfe; }
.dax-measure { color: #ce9178; }
.dax-number { color: #b5cea8; }
.dax-string { color: #ce9178; }
.dax-keyword { color: #c586c0; }
.dax-operator { color: #d4d4d4; }
.dax-comment { color: #6a9955; font-style: italic; }
```

#### Function Library Item
```css
.function-item {
  padding: 8px 12px;
  border-radius: 8px;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 8px;
  transition: all 0.15s ease;
}

.function-item:hover {
  background: #eef2ff;
}

.function-icon {
  width: 24px;
  height: 24px;
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 10px;
  font-weight: 700;
}

.function-icon.aggregation { background: #fef3c7; color: #d97706; }
.function-icon.time { background: #dbeafe; color: #2563eb; }
.function-icon.filter { background: #dcfce7; color: #16a34a; }
.function-icon.logical { background: #f3e8ff; color: #9333ea; }
```

---

### 6. Reports Page
**File:** `reports.html`  
**Purpose:** Report generation, scheduling, and export

#### Layout (Already well-designed - Minor enhancements)

**Quick Export Cards Enhancement**
```css
.export-card {
  border: 2px solid #e2e8f0;
  border-radius: 20px;
  padding: 32px;
  background: white;
  text-align: center;
  transition: all 0.3s ease;
  cursor: pointer;
}

.export-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 20px 40px rgba(0, 0, 0, 0.1);
}

.export-card.pdf:hover {
  border-color: #ef4444;
  background: linear-gradient(135deg, #fef2f2 0%, #fee2e2 100%);
}

.export-card.excel:hover {
  border-color: #10b981;
  background: linear-gradient(135deg, #ecfdf5 0%, #d1fae5 100%);
}

.export-card.pptx:hover {
  border-color: #f59e0b;
  background: linear-gradient(135deg, #fffbeb 0%, #fef3c7 100%);
}

.export-icon {
  width: 72px;
  height: 72px;
  border-radius: 50%;
  margin: 0 auto 16px;
  display: flex;
  align-items: center;
  justify-content: center;
}
```

---

### 7. Dashboard Builder
**File:** `dashboard_builder.html`  
**Purpose:** Visual drag-and-drop dashboard editor with Power BI-style visualization panel

#### Layout Structure (Enhanced with Visualizations Panel)
```
┌─────────────────────────────────────────────────────────────────┐
│  HEADER                                                         │
│  📊 Dashboard Builder                         [Preview] [Save]  │
├──────────────────┬──────────────────────────────────────────────┤
│  VISUALIZATIONS  │  CANVAS (Drag & Drop Grid)                  │
│  PANEL           │                                              │
│  ┌────────────┐  │  ┌─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┐ │
│  │Visualizations >│  │                                       │ │
│  │ ┌─┬─┬─┬─┬─┬─┬─┐│  │    Click a visualization type        │ │
│  │ │▊│▋│▌│▍│▎│▏│█││  │    from the panel to add             │ │
│  │ ├─┼─┼─┼─┼─┼─┼─┤│  │                                       │ │
│  │ │╱│△│▵│M│▼│▾│~││  │         or                            │ │
│  │ ├─┼─┼─┼─┼─┼─┼─┤│  │                                       │ │
│  │ │▐│▂│⊡│◐│◯│▣│⬚││  │    Drag widget to canvas              │ │
│  │ ├─┼─┼─┼─┼─┼─┼─┤│  │                                       │ │
│  │ │🌍│⬡│⬢│🎯│123│≡││  └─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┘ │
│  │ ├─┼─┼─┼─┼─┼─┼─┤│                                              │
│  │ │▲│▼│⊞│⊞│⊞│R│Py│                                              │
│  │ ├─┼─┼─┼─┼─┼─┼─┤│                                              │
│  │ │⊟│⊡│◻│⊙│⬧│⧫│•••│                                              │
│  │ └─┴─┴─┴─┴─┴─┴─┘│                                              │
│  └────────────┘  │                                              │
│                  │                                              │
│  ┌────────────┐  │  ┌─────────────────────────────────────────┐│
│  │ FIELDS     │  │  │  SELECTED WIDGET CONFIG                 ││
│  │ ▼ Sales    │  │  │  Chart Type: Clustered Bar              ││
│  │   Amount   │  │  │  X-Axis: [Category ▾]                   ││
│  │   Date     │  │  │  Y-Axis: [Sum of Amount ▾]              ││
│  │   Region   │  │  │  Legend: [Region ▾]                     ││
│  │ ▼ Products │  │  │  [Apply] [Cancel]                       ││
│  │   Name     │  │  └─────────────────────────────────────────┘│
│  │   Price    │  │                                              │
│  └────────────┘  │                                              │
└──────────────────┴──────────────────────────────────────────────┘
```

---

### 📊 Power BI-Style Visualizations Panel (NEW)

**Component Location:** Used in `dashboard_builder.html` and `powerbi_dashboard.html`  
**Purpose:** Chart type selection grid matching Power BI Desktop interface

#### Visualizations Panel Layout
```
┌─────────────────────────────────────────────────────────┐
│  Visualizations                                    [>]  │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  ROW 1: Bar Charts                                      │
│  ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐     │
│  │▊▊▊ │ │ ▋▋ │ │▌▌▌▌│ │▋▊▋ │ │▊ ▋ │ │▊▋▌ │ │▊▋▊▋│     │
│  │▊▊  │ │ ▋  │ │▌▌  │ │▋▊  │ │▊   │ │▊▋  │ │▊▋▊ │     │
│  │▊   │ │    │ │    │ │▋   │ │    │ │▊   │ │▊▋  │     │
│  └────┘ └────┘ └────┘ └────┘ └────┘ └────┘ └────┘     │
│  Stack  Stack  100%   Clust  Clust  Clust  Ribbon     │
│  Bar    Column Stack  Bar    Column Combo  Chart      │
│                                                         │
│  ROW 2: Line & Area Charts                              │
│  ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐     │
│  │ ╱╲ │ │ △  │ │ ▲  │ │╱╲╱╲│ │╲╱╲╱│ │▋╱╲ │ │~~~~│     │
│  │╱  ╲│ │△ △ │ │▲▲  │ │    │ │    │ │▋   │ │~~~~│     │
│  │    │ │    │ │    │ │    │ │    │ │    │ │    │     │
│  └────┘ └────┘ └────┘ └────┘ └────┘ └────┘ └────┘     │
│  Line   Area   Stack  Line   Area   Line+  Stream     │
│  Chart  Chart  Area   Combo  Combo  Bar    Graph      │
│                                                         │
│  ROW 3: Part-to-Whole Charts                            │
│  ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐     │
│  │▊▊  │ │ ▂▃▅│ │ ⊡⊡ │ │ ◐  │ │ ◯  │ │▣▣▣ │ │ ⬚⬚│     │
│  │▊   │ │    │ │⊡⊡⊡ │ │◐◐  │ │◯◯  │ │▣▣  │ │⬚⬚⬚│     │
│  │    │ │    │ │    │ │    │ │    │ │    │ │    │     │
│  └────┘ └────┘ └────┘ └────┘ └────┘ └────┘ └────┘     │
│  Waterfall Funnel Scatter Pie   Donut Tree-  Matrix   │
│  Chart   Chart  Plot    Chart Chart map            │
│                                                         │
│  ROW 4: Geographic & Cards                              │
│  ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐     │
│  │ 🌍 │ │ ⬡  │ │ ⬢  │ │ 🎯 │ │123 │ │ ≡  │ │    │     │
│  │    │ │⬡ ⬡ │ │⬢⬢  │ │    │ │    │ │≡≡≡ │ │    │     │
│  │    │ │    │ │    │ │    │ │    │ │    │ │    │     │
│  └────┘ └────┘ └────┘ └────┘ └────┘ └────┘ └────┘     │
│  Map    Filled Shape  Gauge  Card   Multi- Decomp   │
│         Map    Map           (KPI)  Row    Tree      │
│                                                         │
│  ROW 5: Advanced & Tables                               │
│  ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐     │
│  │ ▲▼ │ │ ▽  │ │⊞⊞⊞ │ │⊞⊞  │ │ ⊞  │ │ R  │ │ Py │     │
│  │    │ │    │ │⊞⊞⊞ │ │⊞⊞  │ │⊞⊞⊞ │ │    │ │    │     │
│  │    │ │    │ │    │ │    │ │    │ │    │ │    │     │
│  └────┘ └────┘ └────┘ └────┘ └────┘ └────┘ └────┘     │
│  Key    Slicer Table  Matrix Paginated  R    Python  │
│  Influencers                  Report   Visual Visual │
│                                                         │
│  ROW 6: Other Visuals                                   │
│  ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐ ┌────┐     │
│  │ ⊟  │ │ ⊡  │ │ ◻  │ │ ⊙  │ │ ⬧  │ │ ⧫  │ │•••│     │
│  │    │ │    │ │    │ │    │ │    │ │    │ │    │     │
│  │    │ │    │ │    │ │    │ │    │ │    │ │    │     │
│  └────┘ └────┘ └────┘ └────┘ └────┘ └────┘ └────┘     │
│  Smart  Q&A   Button Text   Image  Power  Get More  │
│  Narrative    Visual  Box          Apps   Visuals   │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

#### Complete Chart Types Reference
| Row | Position | Chart Name | Icon | Description |
|-----|----------|------------|------|-------------|
| 1 | 1 | Stacked Bar | ▊▊▊ | Horizontal stacked bars |
| 1 | 2 | Stacked Column | ▋▋ | Vertical stacked bars |
| 1 | 3 | 100% Stacked Column | ▌▌▌ | Full-height stacked bars |
| 1 | 4 | Clustered Bar | ▋▊▋ | Grouped horizontal bars |
| 1 | 5 | Clustered Column | ▊ ▋ | Grouped vertical bars |
| 1 | 6 | Clustered Combo | ▊▋▌ | Bar + Line combination |
| 1 | 7 | Ribbon Chart | ▊▋▊▋ | Ranked stacked bars |
| 2 | 1 | Line Chart | ╱╲ | Basic line chart |
| 2 | 2 | Area Chart | △ | Filled area under line |
| 2 | 3 | Stacked Area | ▲ | Multiple stacked areas |
| 2 | 4 | Line & Stacked Column | ╱╲╱╲ | Combo chart |
| 2 | 5 | Line & Clustered Column | ╲╱╲╱ | Combo chart variant |
| 2 | 6 | Line + Bar Combo | ▋╱╲ | Mixed visualization |
| 2 | 7 | Stream Graph | ~~~~ | Flowing area chart |
| 3 | 1 | Waterfall | ▊▊ | Show cumulative effect |
| 3 | 2 | Funnel | ▂▃▅ | Conversion funnel |
| 3 | 3 | Scatter Plot | ⊡⊡ | X-Y point distribution |
| 3 | 4 | Pie Chart | ◐ | Basic pie chart |
| 3 | 5 | Donut Chart | ◯ | Pie with center hole |
| 3 | 6 | Treemap | ▣▣▣ | Hierarchical rectangles |
| 3 | 7 | Matrix | ⬚⬚ | Pivot table style |
| 4 | 1 | Map | 🌍 | Geographic map |
| 4 | 2 | Filled Map | ⬡ | Choropleth map |
| 4 | 3 | Shape Map | ⬢ | Custom shapes map |
| 4 | 4 | Gauge | 🎯 | Dial/radial gauge |
| 4 | 5 | Card (KPI) | 123 | Single value display |
| 4 | 6 | Multi-Row Card | ≡ | Multiple KPIs |
| 4 | 7 | Decomposition Tree | 🌳 | Drill-down tree |
| 5 | 1 | Key Influencers | ▲▼ | AI-powered insights |
| 5 | 2 | Slicer | ▽ | Interactive filter |
| 5 | 3 | Table | ⊞ | Data grid |
| 5 | 4 | Matrix | ⊞⊞ | Row/column grouping |
| 5 | 5 | Paginated Report | ⊞ | Multi-page report |
| 5 | 6 | R Visual | R | Custom R script |
| 5 | 7 | Python Visual | Py | Custom Python script |
| 6 | 1 | Smart Narrative | ⊟ | AI text generation |
| 6 | 2 | Q&A Visual | ⊡ | Natural language |
| 6 | 3 | Button | ◻ | Interactive button |
| 6 | 4 | Text Box | ⊙ | Rich text |
| 6 | 5 | Image | ⬧ | Static image |
| 6 | 6 | Power Apps | ⧫ | Embedded app |
| 6 | 7 | Get More Visuals | ••• | Marketplace |

#### Visualizations Panel CSS Styling
```css
/* Visualizations Panel Container */
.visualizations-panel {
  background: #f3f2f1;
  border: 1px solid #e1dfdd;
  border-radius: 4px;
  padding: 12px;
  width: 280px;
}

.visualizations-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 12px;
  border-bottom: 1px solid #e1dfdd;
  margin-bottom: 12px;
}

.visualizations-title {
  font-size: 14px;
  font-weight: 600;
  color: #323130;
}

.visualizations-expand {
  color: #605e5c;
  cursor: pointer;
}

/* Visualization Icons Grid */
.viz-icons-grid {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 4px;
}

.viz-icon {
  width: 36px;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid transparent;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.15s ease;
  background: white;
}

.viz-icon:hover {
  border-color: #0078d4;
  background: #f0f6fc;
  box-shadow: 0 2px 4px rgba(0, 120, 212, 0.15);
}

.viz-icon.selected {
  border-color: #0078d4;
  background: #e5f1fb;
  box-shadow: 0 0 0 2px rgba(0, 120, 212, 0.2);
}

.viz-icon img,
.viz-icon svg {
  width: 24px;
  height: 24px;
}

/* Icon Types - Color Coding */
.viz-icon.bar-chart svg { color: #3b82f6; }
.viz-icon.line-chart svg { color: #10b981; }
.viz-icon.pie-chart svg { color: #f59e0b; }
.viz-icon.map-chart svg { color: #8b5cf6; }
.viz-icon.table svg { color: #64748b; }
.viz-icon.kpi svg { color: #ef4444; }
.viz-icon.filter svg { color: #06b6d4; }
.viz-icon.custom svg { color: #ec4899; }

/* Tooltip on Hover */
.viz-icon[data-tooltip] {
  position: relative;
}

.viz-icon[data-tooltip]::after {
  content: attr(data-tooltip);
  position: absolute;
  bottom: 100%;
  left: 50%;
  transform: translateX(-50%);
  padding: 4px 8px;
  background: #323130;
  color: white;
  font-size: 11px;
  font-weight: 500;
  border-radius: 4px;
  white-space: nowrap;
  opacity: 0;
  visibility: hidden;
  transition: all 0.2s ease;
  z-index: 100;
}

.viz-icon[data-tooltip]:hover::after {
  opacity: 1;
  visibility: visible;
  bottom: calc(100% + 8px);
}

/* Light Mode Optimized */
.visualizations-panel {
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
}

.viz-icon {
  background: #ffffff;
  border: 1px solid #e5e7eb;
}

.viz-icon:hover {
  background: #eff6ff;
  border-color: #3b82f6;
}
```

#### SVG Icons for Chart Types
```html
<!-- Bar Chart Icon -->
<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
  <rect x="4" y="14" width="4" height="6" fill="#3b82f6"/>
  <rect x="10" y="10" width="4" height="10" fill="#3b82f6"/>
  <rect x="16" y="6" width="4" height="14" fill="#3b82f6"/>
</svg>

<!-- Line Chart Icon -->
<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
  <polyline points="4,16 8,12 12,14 16,8 20,10" stroke="#10b981" fill="none"/>
  <circle cx="4" cy="16" r="1.5" fill="#10b981"/>
  <circle cx="8" cy="12" r="1.5" fill="#10b981"/>
  <circle cx="12" cy="14" r="1.5" fill="#10b981"/>
  <circle cx="16" cy="8" r="1.5" fill="#10b981"/>
  <circle cx="20" cy="10" r="1.5" fill="#10b981"/>
</svg>

<!-- Pie Chart Icon -->
<svg viewBox="0 0 24 24" fill="none">
  <path d="M12 2 A10 10 0 0 1 22 12 L12 12 Z" fill="#3b82f6"/>
  <path d="M22 12 A10 10 0 0 1 12 22 L12 12 Z" fill="#10b981"/>
  <path d="M12 22 A10 10 0 0 1 2 12 L12 12 Z" fill="#f59e0b"/>
  <path d="M2 12 A10 10 0 0 1 12 2 L12 12 Z" fill="#94a3b8"/>
</svg>

<!-- Donut Chart Icon -->
<svg viewBox="0 0 24 24" fill="none">
  <circle cx="12" cy="12" r="8" stroke="#3b82f6" stroke-width="4" fill="none" 
          stroke-dasharray="25 75" stroke-dashoffset="0"/>
  <circle cx="12" cy="12" r="8" stroke="#10b981" stroke-width="4" fill="none" 
          stroke-dasharray="35 65" stroke-dashoffset="-25"/>
  <circle cx="12" cy="12" r="8" stroke="#f59e0b" stroke-width="4" fill="none" 
          stroke-dasharray="40 60" stroke-dashoffset="-60"/>
</svg>

<!-- Area Chart Icon -->
<svg viewBox="0 0 24 24" fill="none">
  <path d="M4 18 L4 14 L8 10 L12 12 L16 6 L20 8 L20 18 Z" fill="#3b82f6" opacity="0.3"/>
  <polyline points="4,14 8,10 12,12 16,6 20,8" stroke="#3b82f6" stroke-width="2" fill="none"/>
</svg>

<!-- Scatter Plot Icon -->
<svg viewBox="0 0 24 24" fill="none">
  <circle cx="6" cy="14" r="2" fill="#3b82f6"/>
  <circle cx="10" cy="10" r="2" fill="#3b82f6"/>
  <circle cx="14" cy="16" r="2" fill="#3b82f6"/>
  <circle cx="18" cy="8" r="2" fill="#3b82f6"/>
  <circle cx="8" cy="18" r="2" fill="#3b82f6"/>
</svg>

<!-- KPI Card Icon -->
<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
  <rect x="3" y="6" width="18" height="12" rx="2" stroke="#64748b"/>
  <text x="12" y="14" text-anchor="middle" font-size="8" font-weight="bold" fill="#3b82f6">123</text>
</svg>

<!-- Gauge Icon -->
<svg viewBox="0 0 24 24" fill="none">
  <path d="M4 14 A8 8 0 0 1 20 14" stroke="#e2e8f0" stroke-width="3" fill="none"/>
  <path d="M4 14 A8 8 0 0 1 16 8" stroke="#3b82f6" stroke-width="3" fill="none"/>
  <circle cx="12" cy="14" r="2" fill="#1e293b"/>
</svg>

<!-- Map Icon -->
<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
  <circle cx="12" cy="10" r="3" stroke="#3b82f6"/>
  <path d="M12 2 C16.4 2 20 5.6 20 10 C20 16 12 22 12 22 C12 22 4 16 4 10 C4 5.6 7.6 2 12 2" 
        stroke="#3b82f6" fill="none"/>
</svg>

<!-- Table Icon -->
<svg viewBox="0 0 24 24" fill="none" stroke="#64748b" stroke-width="1.5">
  <rect x="3" y="3" width="18" height="18" rx="2"/>
  <line x1="3" y1="9" x2="21" y2="9"/>
  <line x1="3" y1="15" x2="21" y2="15"/>
  <line x1="9" y1="3" x2="9" y2="21"/>
  <line x1="15" y1="3" x2="15" y2="21"/>
</svg>

<!-- Slicer Icon -->
<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
  <polygon points="4,4 20,4 12,16" stroke="#06b6d4" fill="none"/>
  <line x1="12" y1="16" x2="12" y2="22" stroke="#06b6d4"/>
</svg>

<!-- Treemap Icon -->
<svg viewBox="0 0 24 24" fill="none">
  <rect x="3" y="3" width="10" height="10" fill="#3b82f6"/>
  <rect x="14" y="3" width="7" height="5" fill="#10b981"/>
  <rect x="14" y="9" width="7" height="4" fill="#f59e0b"/>
  <rect x="3" y="14" width="6" height="7" fill="#8b5cf6"/>
  <rect x="10" y="14" width="11" height="7" fill="#94a3b8"/>
</svg>
```

#### JavaScript: Visualization Selection Handler
```javascript
// Visualization Panel Selection
class VisualizationPanel {
  constructor(containerId) {
    this.container = document.getElementById(containerId);
    this.selectedType = null;
    this.onSelect = null;
    this.init();
  }

  init() {
    this.container.querySelectorAll('.viz-icon').forEach(icon => {
      icon.addEventListener('click', (e) => {
        // Remove previous selection
        this.container.querySelectorAll('.viz-icon.selected')
          .forEach(el => el.classList.remove('selected'));
        
        // Select current
        icon.classList.add('selected');
        this.selectedType = icon.dataset.chartType;
        
        // Callback
        if (this.onSelect) {
          this.onSelect(this.selectedType);
        }
      });
    });
  }

  getSelectedType() {
    return this.selectedType;
  }

  setOnSelect(callback) {
    this.onSelect = callback;
  }
}

// Usage
const vizPanel = new VisualizationPanel('viz-panel');
vizPanel.setOnSelect((chartType) => {
  console.log('Selected chart type:', chartType);
  addWidgetToCanvas(chartType);
});
```

---

### 8. Data Transformation
**File:** `data_transformation.html`  
**Purpose:** ETL tools for data cleaning and transformation

#### Layout Structure
```
┌─────────────────────────────────────────────────────────────────┐
│  HEADER                                                         │
│  🔄 Data Transformation | Clean & Transform Your Data          │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌────────────────────────┐ ┌──────────────────────────────────┐│
│  │  SOURCE TABLE          │ │  TRANSFORMATION STEPS            ││
│  │  [Select Table ▾]      │ │                                  ││
│  │                        │ │  1. [Remove Duplicates ✓]        ││
│  │  Preview:              │ │  2. [Fill Missing Values ✓]      ││
│  │  ┌──────────────────┐  │ │  3. [Rename Columns]             ││
│  │  │ Col1 | Col2 | ...│  │ │  4. [Change Data Types]          ││
│  │  │──────┼──────┼────│  │ │  5. [+ Add Step]                 ││
│  │  │ val  | val  | ...│  │ │                                  ││
│  │  └──────────────────┘  │ │  [▶ Apply Transformations]       ││
│  └────────────────────────┘ └──────────────────────────────────┘│
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │  OUTPUT PREVIEW                                              ││
│  │  Rows: 1,000 → 950 (50 duplicates removed)                  ││
│  │  ┌──────────────────────────────────────────────────────┐   ││
│  │  │ Transformed data preview...                           │   ││
│  │  └──────────────────────────────────────────────────────┘   ││
│  │  [💾 Save as New Table] [↻ Reset]                           ││
│  └─────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────┘
```

---

## 🚀 Upcoming Features (Not Yet Implemented)

These features are planned but not yet implemented in the current version:

### 1. Advanced Drill-Down & Drill-Through
**Status:** 🔴 Not Implemented

**Design Concept:**
```
┌─────────────────────────────────────────┐
│  DRILL-DOWN PANEL                       │
│                                         │
│  ↑ Year → Quarter → Month → Day        │
│                                         │
│  Current Level: Quarter                 │
│  ┌─────────────────────────────────────┐│
│  │  Q1 2026                            ││
│  │  ├─ January  ($45,000)              ││
│  │  ├─ February ($52,000)              ││
│  │  └─ March    ($48,000)              ││
│  └─────────────────────────────────────┘│
│                                         │
│  [Drill Down ▼] [Drill Up ▲] [Reset]   │
└─────────────────────────────────────────┘
```

### 2. Scheduled PDF Report Generation
**Status:** 🔴 Not Implemented

**Design Concept:**
```
┌─────────────────────────────────────────┐
│  SCHEDULE REPORT                        │
│                                         │
│  Name: [Monthly Sales Report____]       │
│                                         │
│  Schedule: [Weekly ▾]                   │
│  Day: [Monday ▾]  Time: [09:00 AM ▾]   │
│                                         │
│  Recipients:                            │
│  ┌─────────────────────────────────────┐│
│  │ ✉️ john@company.com              [×]││
│  │ ✉️ jane@company.com              [×]││
│  │ [+ Add recipient]                   ││
│  └─────────────────────────────────────┘│
│                                         │
│  Format: ○ PDF  ○ Excel  ○ Both        │
│                                         │
│  [📅 Schedule Report]                   │
└─────────────────────────────────────────┘
```

### 3. Row-Level Security (RLS)
**Status:** 🔴 Not Implemented

**Design Concept:**
```
┌─────────────────────────────────────────┐
│  ROW-LEVEL SECURITY                     │
│                                         │
│  ┌─────────────────────────────────────┐│
│  │  ROLE: Sales Manager                ││
│  │  ───────────────────────────────────││
│  │  Table: Sales                       ││
│  │  Filter: [Region] = USERPRINCIPAL() ││
│  │                                     ││
│  │  Users in Role:                     ││
│  │  • john@company.com                 ││
│  │  • jane@company.com                 ││
│  │  [+ Add User]                       ││
│  └─────────────────────────────────────┘│
│                                         │
│  [+ Create New Role] [Test as User]     │
└─────────────────────────────────────────┘
```

### 4. Real-Time Dashboard (WebSocket)
**Status:** 🔴 Not Implemented

**Design Concept:**
```
┌─────────────────────────────────────────┐
│  REAL-TIME CONFIG                       │
│                                         │
│  Connection Status: 🟢 Live             │
│  Last Update: 2 seconds ago             │
│                                         │
│  Refresh Interval:                      │
│  ○ 5 seconds  ● 30 seconds  ○ 1 minute │
│                                         │
│  Auto-refresh Widgets:                  │
│  ☑ Revenue KPI                          │
│  ☑ Orders Chart                         │
│  ☐ Customer Table                       │
│                                         │
│  [Apply Settings]                       │
└─────────────────────────────────────────┘
```

### 5. Additional Chart Types
**Status:** 🔴 Not Implemented

**Planned Charts:**
- **Heatmap**: For correlation and density visualization
- **Treemap**: For hierarchical data representation
- **Gauge Chart**: For progress and target tracking
- **Waterfall Chart**: For financial analysis
- **Funnel Chart**: For conversion funnels

**Design Concept:**
```
┌─────────────────────────────────────────┐
│  CHART GALLERY (Expanded)               │
│                                         │
│  Basic:          Advanced:              │
│  [Bar] [Line]    [Heatmap] [Treemap]   │
│  [Pie] [Scatter] [Gauge]   [Waterfall] │
│  [Area][Donut]   [Funnel]  [Radar]     │
│                                         │
│  Coming Soon: [Sankey] [Chord]          │
└─────────────────────────────────────────┘
```

### 6. Collaborative Bookmarks & Sharing
**Status:** 🔴 Not Implemented

**Design Concept:**
```
┌─────────────────────────────────────────┐
│  SHARE DASHBOARD                        │
│                                         │
│  Share Link:                            │
│  ┌─────────────────────────────────────┐│
│  │ https://app.com/d/abc123...    [📋]││
│  └─────────────────────────────────────┘│
│                                         │
│  Permissions:                           │
│  ○ View Only  ● Can Edit  ○ Full Access│
│                                         │
│  Expires: [Never ▾]                     │
│                                         │
│  Embed Code:                            │
│  ┌─────────────────────────────────────┐│
│  │ <iframe src="..."></iframe>    [📋]││
│  └─────────────────────────────────────┘│
│                                         │
│  [Generate Link] [Revoke Access]        │
└─────────────────────────────────────────┘
```

### 7. Natural Language to DAX Improvements
**Status:** 🟡 Partially Implemented

**Enhanced Design:**
```
┌─────────────────────────────────────────┐
│  SMART DAX ASSISTANT                    │
│                                         │
│  📝 "Calculate year over year growth    │
│      for sales by product category"     │
│                                         │
│  ┌─────────────────────────────────────┐│
│  │ 🤖 Generated Formula:               ││
│  │                                     ││
│  │ YoY Growth % =                      ││
│  │ VAR CurrentYearSales =              ││
│  │   CALCULATE(                        ││
│  │     SUM(Sales[Amount]),             ││
│  │     DATESYTD(Calendar[Date])        ││
│  │   )                                 ││
│  │ VAR PrevYearSales = ...             ││
│  │ RETURN                              ││
│  │   DIVIDE(Current - Prev, Prev)      ││
│  └─────────────────────────────────────┘│
│                                         │
│  Confidence: ████████░░ 85%             │
│                                         │
│  [✅ Accept] [✏️ Edit] [🔄 Regenerate] │
└─────────────────────────────────────────┘
```

### 8. Incremental Sync for Online Databases
**Status:** 🔴 Not Implemented

**Design Concept:**
```
┌─────────────────────────────────────────┐
│  INCREMENTAL SYNC SETTINGS              │
│                                         │
│  Sync Mode:                             │
│  ○ Full Refresh  ● Incremental          │
│                                         │
│  Timestamp Column: [updated_at ▾]       │
│  Key Column: [id ▾]                     │
│                                         │
│  Last Sync: Jan 16, 2026 10:30 AM       │
│  Changes: +156 new, ~42 modified        │
│                                         │
│  Schedule:                              │
│  ☑ Auto-sync every [15 ▾] minutes       │
│                                         │
│  [Sync Now] [View History]              │
└─────────────────────────────────────────┘
```

---

## 🧩 Component Library

### Buttons

#### Primary Button
```css
.btn-primary {
  background: linear-gradient(135deg, #4f46e5 0%, #6366f1 100%);
  color: white;
  padding: 12px 24px;
  border-radius: 12px;
  font-weight: 600;
  font-size: 14px;
  border: none;
  cursor: pointer;
  box-shadow: 0 4px 14px rgba(99, 102, 241, 0.25);
  transition: all 0.2s ease;
}

.btn-primary:hover {
  background: linear-gradient(135deg, #6366f1 0%, #818cf8 100%);
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(99, 102, 241, 0.35);
}
```

#### Secondary Button
```css
.btn-secondary {
  background: white;
  color: #475569;
  padding: 12px 24px;
  border-radius: 12px;
  font-weight: 600;
  font-size: 14px;
  border: 2px solid #e2e8f0;
  cursor: pointer;
  transition: all 0.2s ease;
}

.btn-secondary:hover {
  border-color: #6366f1;
  color: #4f46e5;
  background: #f8fafc;
}
```

#### Icon Button
```css
.btn-icon {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f1f5f9;
  border: none;
  cursor: pointer;
  transition: all 0.2s ease;
}

.btn-icon:hover {
  background: #e2e8f0;
}

.btn-icon svg {
  width: 20px;
  height: 20px;
  color: #475569;
}
```

### Form Inputs

#### Text Input
```css
.input-text {
  width: 100%;
  padding: 12px 16px;
  border: 2px solid #e2e8f0;
  border-radius: 10px;
  font-size: 14px;
  color: #1f2937;
  background: white;
  transition: all 0.2s ease;
}

.input-text:focus {
  outline: none;
  border-color: #6366f1;
  box-shadow: 0 0 0 4px rgba(99, 102, 241, 0.1);
}

.input-text::placeholder {
  color: #94a3b8;
}
```

#### Select Dropdown
```css
.select {
  width: 100%;
  padding: 12px 16px;
  border: 2px solid #e2e8f0;
  border-radius: 10px;
  font-size: 14px;
  color: #1f2937;
  background: white;
  cursor: pointer;
  appearance: none;
  background-image: url("data:image/svg+xml,...");
  background-repeat: no-repeat;
  background-position: right 16px center;
}
```

### Cards

#### Glass Card
```css
.glass-card {
  background: rgba(255, 255, 255, 0.8);
  backdrop-filter: blur(20px);
  border: 1px solid rgba(255, 255, 255, 0.5);
  border-radius: 24px;
  padding: 32px;
  box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.08);
}
```

#### Elevated Card
```css
.elevated-card {
  background: white;
  border-radius: 16px;
  padding: 24px;
  border: 1px solid #e2e8f0;
  box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.05);
  transition: all 0.3s ease;
}

.elevated-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 20px 40px -10px rgba(0, 0, 0, 0.1);
}
```

### Badges & Pills

```css
.badge {
  display: inline-flex;
  align-items: center;
  padding: 4px 12px;
  border-radius: 9999px;
  font-size: 12px;
  font-weight: 600;
}

.badge-success {
  background: #ecfdf5;
  color: #059669;
}

.badge-warning {
  background: #fffbeb;
  color: #d97706;
}

.badge-error {
  background: #fef2f2;
  color: #dc2626;
}

.badge-info {
  background: #eff6ff;
  color: #2563eb;
}
```

### Toast Notifications

```css
.toast {
  position: fixed;
  bottom: 24px;
  right: 24px;
  padding: 16px 24px;
  border-radius: 12px;
  background: white;
  border: 1px solid #e2e8f0;
  box-shadow: 0 20px 40px rgba(0, 0, 0, 0.15);
  display: flex;
  align-items: center;
  gap: 12px;
  z-index: 9999;
  animation: slideIn 0.3s ease;
}

@keyframes slideIn {
  from {
    transform: translateX(100%);
    opacity: 0;
  }
  to {
    transform: translateX(0);
    opacity: 1;
  }
}

.toast-success {
  border-left: 4px solid #10b981;
}

.toast-error {
  border-left: 4px solid #ef4444;
}
```

---

## 📐 Spacing & Layout

### Grid System
- Base unit: 8px
- Container max-width: 1600px
- Sidebar width: 320px (desktop), full-width (mobile)
- Card gap: 24px
- Section padding: 32px

### Responsive Breakpoints
```css
/* Mobile First */
@media (min-width: 640px) { /* sm */ }
@media (min-width: 768px) { /* md */ }
@media (min-width: 1024px) { /* lg */ }
@media (min-width: 1280px) { /* xl */ }
@media (min-width: 1536px) { /* 2xl */ }
```

---

**Document Created:** January 16, 2026  
**Design System Version:** 1.0  
**Compatible With:** Database Insight Assistant v5.0
