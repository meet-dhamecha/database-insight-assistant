# Qdrant Upload UI Guide

## 📍 Where is the Qdrant Upload UI?

You're **already on it**! The Qdrant upload happens automatically when you use the Database Explorer interface.

### Your Current UI
```
http://localhost:8000/
```

There are **TWO ways** to trigger Qdrant indexing:

---

## 🗂️ Method 1: Upload Local Files (Offline Databases)

### **UI Location**
- **Page**: Database Explorer (index.html)
- **Tab**: "Upload Files"
- **Component**: Drag & drop zone

### **Upload Flow**

```
┌─────────────────────────────────────────────────────────────────┐
│  USER ACTION: Drag & drop .db/.sqlite/.csv/.json file          │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│  FRONTEND (index.html)                                          │
│  - Validates file                                               │
│  - Sends to: POST /api/datastores/upload/                       │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│  BACKEND (api_views.py - Line 218)                              │
│  DataStoreUploadView.post()                                     │
│  - Saves file to disk                                           │
│  - Creates DataStore record in PostgreSQL                       │
│  - Queues Celery task for indexing                              │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│  CELERY TASK (tasks.py - Line 182)                              │
│  index_datastore_task()                                         │
│  - Scans SQLite database schema                                 │
│  - Generates table summaries                                    │
│  - Creates embeddings                                           │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│  QDRANT UPLOAD (embedding_manager.py - Line 125)                │
│  embedding_manager.upsert_entries()                             │
│  ✅ YOUR IMPROVEMENTS ARE HERE!                                 │
│  - Validates entries                                            │
│  - Generates 384-dim vectors                                    │
│  - Uploads to Qdrant in batches of 50                           │
│  - Retries 3x on failure                                        │
└─────────────────────────────────────────────────────────────────┘
```

### **Progress Tracking**
You'll see in the UI:
1. "📤 Uploading..." - File being sent
2. "🔄 Indexing Database..." - Qdrant upload happening
3. "✅ Upload complete!" - Ready for queries

---

## 🌐 Method 2: Connect Online Database

### **UI Location**
- **Page**: Database Explorer (index.html)
- **Tab**: "Connect Online"
- **Component**: Connection form (PostgreSQL/MySQL/MSSQL)

### **Upload Flow**

```
┌─────────────────────────────────────────────────────────────────┐
│  USER ACTION: Paste connection string + Click "Connect"        │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│  FRONTEND (index.html)                                          │
│  - Validates connection string                                  │
│  - Sends to: POST /api/datastores/connect/                      │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│  BACKEND (api_views.py - Line 295)                              │
│  DataStoreConnectView.post()                                    │
│  - Tests connection                                             │
│  - Counts tables (FAST - instant response)                      │
│  - Creates DataStore record                                     │
│  - Queues background indexing                                   │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│  CELERY TASK (tasks.py - Line 310)                              │
│  index_online_datastore_task()                                  │
│  - Fetches table schemas                                        │
│  - Fetches column details                                       │
│  - Creates embeddings                                           │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│  QDRANT UPLOAD (embedding_manager.py)                           │
│  embedding_manager.upsert_entries()                             │
│  ✅ YOUR IMPROVEMENTS KICK IN!                                  │
│  - Same robust upload as offline files                          │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🐛 Debugging Your "Bad Request" Error

### **Step 1: Check Browser Console**
1. Press `F12` in Chrome/Edge
2. Go to **Console** tab
3. Try uploading again
4. Look for detailed error:

Now with my improvements, you'll see:
```javascript
Upload failed: {
  status: 400,
  statusText: "Bad Request",
  response: "...",  // Full error message
  errorMessage: "..." // Parsed error
}
```

### **Step 2: Check Django Server Logs**
In your terminal where Django is running, look for:
```
ERROR: Failed to ingest file ...
```

### **Step 3: Common Fixes**

#### **Fix 1: CSRF Token Issue**
The most common cause. Check if CSRF token is being sent:
```javascript
// In browser console:
document.querySelector('[name=csrfmiddlewaretoken]')
// Should return an element
```

**Solution**: Ensure you have the CSRF middleware enabled in `settings.py`:
```python
MIDDLEWARE = [
    ...
    'django.middleware.csrf.CsrfViewMiddleware',
    ...
]
```

#### **Fix 2: File Format**
Make sure your file is a valid database:
- **Valid**: `.db`, `.sqlite`, `.sqlite3`, `.csv`, `.json`, `.xml`, `.sql`  
- **Invalid**: `.txt`, `.pdf`, `.xlsx`

#### **Fix 3: Qdrant Not Running**
Check if Qdrant is available:
```bash
# If using Docker:
docker ps | grep qdrant

# Check health:
curl http://localhost:6333
```

If Qdrant is down, start it:
```bash
docker start qdrant
# OR
docker-compose up -d qdrant
```

#### **Fix 4: File Too Large**
Django has upload limits. Check `settings.py`:
```python
DATA_UPLOAD_MAX_MEMORY_SIZE = 100 * 1024 * 1024  # 100 MB
FILE_UPLOAD_MAX_MEMORY_SIZE = 100 * 1024 * 1024   # 100 MB
```

---

## 🔍 How to Verify Qdrant Upload Succeeded

### **Method 1: Check Browser Console**
After upload, you should see in logs:
```
✅ Qdrant connection established successfully
✅ Validated 5 entries for embedding generation
✅ Generated 5 embeddings
✅ Upserted batch 1/1 (5 points)
✅ Successfully upserted all 5 entries to collection 'datastore-abc123'
```

### **Method 2: Check Qdrant Dashboard**
Visit: `http://localhost:6333/dashboard`

You should see a collection named like:
- `datastore-{uuid}` for offline files
- `online_{random}` for online databases

### **Method 3: Test AI Query**
Once uploaded, try querying:
1. Select the datastore from the list
2. Enter a question, click "AI Query"
3. If Qdrant indexing worked, AI will understand your schema

---

## 📊 Qdrant Upload Status Indicators

### **In the UI**

| Status | Meaning |
|--------|---------|
| "Processing files..." | File being converted to SQLite |
| "🔄 Indexing Database..." | **Qdrant upload happening** |
| "✅ Upload complete!" | Qdrant indexing finished |
| "❌ Upload failed: ..." | Error (check console for details) |

### **In Celery Progress Modal**
If you see:
- "Scanning Schema" (10%)
- "Profiling Tables" (10-80%)
- **"Generating Embeddings"** (80-95%) ← Qdrant!
- **"Storing in Qdrant"** (90-95%) ← Upload happening!
- "Complete" (100%)

---

## 🎯 Quick Test

### **Test 1: Upload a Small SQLite File**
1. Create a test SQLite file:
   ```bash
   sqlite3 test.db "CREATE TABLE users (id INT, name TEXT); INSERT INTO users VALUES (1, 'Alice');"
   ```

2. Drag into Upload Files zone

3. Open Browser Console (F12)

4. Look for Qdrant logs:
   ```
   ✅ Qdrant connection established successfully
   ✅ Successfully upserted all X entries...
   ```

### **Test 2: Check Qdrant Health**
```bash
# Test Qdrant connection
curl http://localhost:6333/collections

# Should return JSON with list of collections
```

### **Test 3: Verify Database Appears**
After upload:
1. Check "Datastores" section on right side
2. Your database should appear in the list
3. Click it to see tables

---

## 🚨 Troubleshooting Checklist

- [ ] Django server is running (`python manage.py runserver`)
- [ ] Qdrant is running (`docker ps | grep qdrant`)
- [ ] Celery worker is running (`celery -A localdbai worker`)
- [ ] CSRF middleware is enabled in settings
- [ ] File is valid SQLite/CSV/JSON format
- [ ] File size is under limit (check settings)
- [ ] Browser console shows detailed error
- [ ] Django server logs show detailed error

---

## ✅ Summary

**There is NO separate Qdrant upload UI!**

Qdrant upload happens **automatically** in the background when you:
1. Upload a file (drag & drop)
2. Connect to an online database

The process is:
1. ✅ You upload → File saved immediately
2. ✅ Backend queues indexing task → Returns instantly
3. ✅ Celery worker indexes in background → Qdrant upload happens here
4. ✅ Status updates via polling → You see progress

**Your improvements** to `embedding_manager.py` make this process robust with:
- Automatic retries
- Better error messages  
- Progress tracking
- Partial success handling

Now try uploading again and check the browser console for detailed error messages!
