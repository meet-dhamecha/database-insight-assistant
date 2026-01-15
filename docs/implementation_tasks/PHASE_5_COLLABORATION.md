# Phase 5: Collaboration
**Duration:** Weeks 9-10  
**Status:** ⚪ Not Started

---

## Overview
Implement collaboration features including comments, schema versioning, and multi-format exports.

---

## Tasks Breakdown

### Task 5.1: Comments System Models
**Priority:** High | **Effort:** 1 day

**File:** `localdbai/ingest/models.py`

**Sub-tasks:**
- [ ] 5.1.1 Create Comment model
- [ ] 5.1.2 Create CommentThread model
- [ ] 5.1.3 Create Mention model
- [ ] 5.1.4 Run migrations

---

### Task 5.2: Comments API & Logic
**Priority:** High | **Effort:** 2 days

**File:** `localdbai/ingest/services/data_modeling/collaboration.py` (NEW)

**Sub-tasks:**
- [ ] 5.2.1 Add comment to table/relationship/column
- [ ] 5.2.2 Reply to comment (threading)
- [ ] 5.2.3 @mention parsing
- [ ] 5.2.4 Resolve/unresolve comment
- [ ] 5.2.5 Delete comment

---

### Task 5.3: Schema Versioning Models
**Priority:** High | **Effort:** 2 days

**File:** `localdbai/ingest/models.py`

**Sub-tasks:**
- [ ] 5.3.1 Create SchemaVersion model
- [ ] 5.3.2 Create SchemaChange model
- [ ] 5.3.3 Create DeploymentLog model
- [ ] 5.3.4 Run migrations

---

### Task 5.4: Version Control Engine
**Priority:** High | **Effort:** 3 days

**File:** `localdbai/ingest/services/data_modeling/version_control.py` (NEW)

**Sub-tasks:**
- [ ] 5.4.1 Create schema snapshot
- [ ] 5.4.2 Calculate schema diff
- [ ] 5.4.3 Commit changes with message
- [ ] 5.4.4 Rollback to previous version
- [ ] 5.4.5 Branch/merge (optional)
- [ ] 5.4.6 Version history with audit trail

---

### Task 5.5: Schema Comparison Tool
**Priority:** Medium | **Effort:** 2 days

**Sub-tasks:**
- [ ] 5.5.1 Compare two versions
- [ ] 5.5.2 Visual diff display
- [ ] 5.5.3 Highlight added/removed/modified
- [ ] 5.5.4 Side-by-side comparison UI

---

### Task 5.6: Export Manager
**Priority:** Medium | **Effort:** 2 days

**File:** `localdbai/ingest/services/data_modeling/export_manager.py` (NEW)

**Sub-tasks:**
- [ ] 5.6.1 Export to SQL DDL scripts
- [ ] 5.6.2 Export to Markdown documentation
- [ ] 5.6.3 Export to HTML documentation
- [ ] 5.6.4 Export to dbt YAML files
- [ ] 5.6.5 Export data dictionary (PDF)

---

### Task 5.7: Collaboration UI
**Priority:** Medium | **Effort:** 2 days

**File:** `templates/ingest/data_modeling.html`

**Sub-tasks:**
- [ ] 5.7.1 Comment bubble on entities
- [ ] 5.7.2 Comment panel in sidebar
- [ ] 5.7.3 Version history timeline
- [ ] 5.7.4 Diff viewer modal
- [ ] 5.7.5 Export menu dropdown

---

## Acceptance Criteria

1. ✅ Comments can be added to any entity
2. ✅ Threading and mentions working
3. ✅ Version snapshots created on changes
4. ✅ Diff between versions displayed correctly
5. ✅ Export to DDL and Markdown working

---

## Dependencies

- Phases 1-4 completed
- User authentication (optional for v1)
