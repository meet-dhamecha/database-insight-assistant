# Automatic Cleanup Flow Diagram

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    DELETE REQUEST FLOW                          │
└─────────────────────────────────────────────────────────────────┘

    User Action
        │
        ▼
┌───────────────────┐
│  DELETE Request   │  (API, Admin, or Shell)
│  /api/datastores/ │
│  {id}/delete/     │
└─────────┬─────────┘
          │
          ▼
┌───────────────────────────────────────────────────────────────┐
│              DataStoreDeleteView (api_views.py)               │
│  • Validates request                                          │
│  • Logs deletion attempt                                      │
│  • Calls datastore.delete()                                   │
└─────────────────────────┬─────────────────────────────────────┘
                          │
                          ▼
┌───────────────────────────────────────────────────────────────┐
│           Django ORM - DataStore.delete()                     │
│  • Triggers pre_delete signal                                 │
└─────────────────────────┬─────────────────────────────────────┘
                          │
                          ▼
┌───────────────────────────────────────────────────────────────┐
│         SIGNAL: cleanup_datastore_files (signals.py)          │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │  STEP 1: Delete Physical Database File                 │  │
│  │  ✓ Path: media/databases/{id}.sqlite                   │  │
│  │  ✓ Uses: Path.unlink()                                 │  │
│  │  ✓ Logs: "Deleted database file: {path}"              │  │
│  └─────────────────────────────────────────────────────────┘  │
│                          │                                     │
│                          ▼                                     │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │  STEP 2: Delete ChromaDB Embedding Collection          │  │
│  │  ✓ Collection: datastore-{id}                          │  │
│  │  ✓ Uses: embedding_manager.delete_collection()         │  │
│  │  ✓ Logs: "Deleted embedding collection: {name}"        │  │
│  └─────────────────────────────────────────────────────────┘  │
│                          │                                     │
│                          ▼                                     │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │  STEP 3: Delete Orphaned OperationLogs                 │  │
│  │  ✓ Query: datastore.operations.all()                   │  │
│  │  ✓ Uses: QuerySet.delete()                             │  │
│  │  ✓ Logs: "Deleted {count} orphaned operation logs"     │  │
│  └─────────────────────────────────────────────────────────┘  │
│                          │                                     │
│                          ▼                                     │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │  COMPLETE: Log Cleanup Summary                          │  │
│  │  ✓ "Cleanup completed for DataStore {id}"              │  │
│  └─────────────────────────────────────────────────────────┘  │
└───────────────────────────┬───────────────────────────────────┘
                            │
                            ▼
┌───────────────────────────────────────────────────────────────┐
│           Django ORM - Complete Deletion                      │
│  • Deletes DataStore record from database                    │
│  • CASCADE deletes TableProfile records                      │
└─────────────────────────┬─────────────────────────────────────┘
                          │
                          ▼
┌───────────────────────────────────────────────────────────────┐
│              Return Success Response                          │
│  {                                                            │
│    "message": "DataStore deleted",                            │
│    "deleted_id": "{id}"                                       │
│  }                                                            │
└───────────────────────────────────────────────────────────────┘
```

## Error Handling Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                    ERROR SCENARIOS                              │
└─────────────────────────────────────────────────────────────────┘

    Cleanup Step Fails
        │
        ▼
┌───────────────────┐
│  Exception Caught │
│  in Signal        │
└─────────┬─────────┘
          │
          ▼
┌─────────────────────────────────┐
│  Log Error with Stack Trace     │
│  logger.error(...)              │
└─────────┬───────────────────────┘
          │
          ▼
┌─────────────────────────────────┐
│  Continue to Next Step          │
│  (Fault Tolerant)               │
└─────────┬───────────────────────┘
          │
          ▼
┌─────────────────────────────────┐
│  Database Record Still Deleted  │
│  (Cleanup is best-effort)       │
└─────────────────────────────────┘
```

## File System State Changes

```
BEFORE DELETION:
├── media/
│   └── databases/
│       └── abc-123-def.sqlite  ← Database file
├── storage/
│   └── chroma/
│       └── datastore-abc-123/  ← Embedding collection
│           ├── chroma.sqlite3
│           └── ...
└── Database:
    ├── DataStore (id=abc-123)
    ├── TableProfile (datastore_id=abc-123) × 3
    └── OperationLog (datastore_id=abc-123) × 5

AFTER DELETION:
├── media/
│   └── databases/
│       └── [EMPTY - file deleted]  ✓
├── storage/
│   └── chroma/
│       └── [EMPTY - collection deleted]  ✓
└── Database:
    ├── [DataStore deleted]  ✓
    ├── [TableProfiles cascade deleted]  ✓
    └── [OperationLogs manually deleted]  ✓
```

## Signal Registration Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                  DJANGO STARTUP SEQUENCE                        │
└─────────────────────────────────────────────────────────────────┘

    Django Starts
        │
        ▼
┌───────────────────┐
│  Load INSTALLED_  │
│  APPS             │
└─────────┬─────────┘
          │
          ▼
┌───────────────────────────────┐
│  Find App Config              │
│  (IngestConfig in apps.py)    │
└─────────┬─────────────────────┘
          │
          ▼
┌───────────────────────────────┐
│  Call IngestConfig.ready()    │
└─────────┬─────────────────────┘
          │
          ▼
┌───────────────────────────────┐
│  Import signals.py            │
│  (Registers @receiver)        │
└─────────┬─────────────────────┘
          │
          ▼
┌───────────────────────────────┐
│  Signal Handler Active        │
│  ✓ Listening for pre_delete   │
└───────────────────────────────┘
```

## Logging Output Example

```
[2025-11-19 14:46:00] INFO: Delete request received for DataStore: customers_db (ID: abc-123)
[2025-11-19 14:46:00] INFO: Starting cleanup for DataStore abc-123 (customers_db)
[2025-11-19 14:46:00] INFO: ✓ Deleted database file: /path/to/media/databases/abc-123.sqlite
[2025-11-19 14:46:00] INFO: ✓ Deleted embedding collection: datastore-abc-123
[2025-11-19 14:46:00] INFO: ✓ Deleted 12 orphaned operation log(s)
[2025-11-19 14:46:00] INFO: Cleanup completed for DataStore abc-123
[2025-11-19 14:46:00] INFO: Successfully deleted DataStore: customers_db (ID: abc-123)
```

## Component Interaction

```
┌──────────────┐         ┌──────────────┐         ┌──────────────┐
│              │         │              │         │              │
│  API View    │────────▶│  Django ORM  │────────▶│   Signal     │
│              │ delete()│              │ trigger │   Handler    │
└──────────────┘         └──────────────┘         └──────┬───────┘
                                                          │
                         ┌────────────────────────────────┘
                         │
                         ▼
        ┌────────────────────────────────────────┐
        │                                        │
        ▼                                        ▼
┌──────────────┐                        ┌──────────────┐
│              │                        │              │
│  File System │                        │  ChromaDB    │
│  (unlink)    │                        │  (delete)    │
└──────────────┘                        └──────────────┘
```
