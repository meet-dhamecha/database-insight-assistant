# 🎯 Step-by-Step Progress Bar Implementation

## ✅ **STEP 1: Add Progress Bar HTML**

**Location:** Lines 169-171 in `index.html`

**Find this code:**
```html
                </div>
                <div id="upload-status" class="mt-4 text-sm text-slate-500 dark:text-slate-300" aria-live="polite">
                </div>
```

**Replace with this:**
```html
                </div>
                <!-- Progress Bar -->
                <div id="upload-progress-container" class="mt-4 hidden">
                    <div class="rounded-2xl border border-slate-200 bg-white/90 p-4 shadow-lg dark:border-slate-700 dark:bg-slate-800/90">
                        <div class="flex items-center justify-between mb-2">
                            <span class="text-sm font-semibold text-slate-700 dark:text-slate-200">Uploading...</span>
                            <span id="upload-percentage" class="text-sm font-bold text-brand-600 dark:text-brand-400">0%</span>
                        </div>
                        <div class="w-full h-3 bg-slate-200 rounded-full overflow-hidden dark:bg-slate-700">
                            <div id="upload-progress-bar" class="h-full bg-gradient-to-r from-brand-600 to-brand-500 rounded-full transition-all duration-300 ease-out" style="width: 0%"></div>
                        </div>
                        <p id="upload-file-info" class="mt-2 text-xs text-slate-500 dark:text-slate-400"></p>
                    </div>
                </div>
                <div id="upload-status" class="mt-4 text-sm text-slate-500 dark:text-slate-300" aria-live="polite">
                </div>
```

**How to do it:**
1. Press `Ctrl+G` (Go to line)
2. Type `169` and press Enter
3. Select lines 169-171 (3 lines total)
4. Delete them
5. Paste the new code

---

## ✅ **STEP 2: Replace handleFiles Function**

**Location:** Lines 326-362 in `index.html`

**Find this entire function:**
```javascript
        async function handleFiles(fileList) {
            if (!fileList || !fileList.length) return;
            const formData = new FormData();
            for (const file of fileList) {
                formData.append('files', file);
            }
            setUploadStatus('Uploading...', true);
            try {
                const token = ensureCSRFToken();
                const response = await fetch('/api/datastores/upload/', {
                    method: 'POST',
                    credentials: 'same-origin',
                    headers: token ? { 'X-CSRFToken': token } : {},
                    body: formData,
                });
                if (!response.ok) {
                    const errorText = await response.text();
                    throw new Error(errorText || 'Upload failed');
                }
                const data = await response.json();
                if (data.errors && data.errors.length) {
                    const messages = data.errors
                        .map((item) => `${item.filename || 'file'}: ${item.error}`)
                        .join('; ');
                    setUploadStatus('Upload completed with warnings: ' + messages, false);
                } else {
                    setUploadStatus('✅ Upload successful', false);
                }
                if (data.datastores && data.datastores.length) {
                    selectedDatastore = data.datastores[0].id;
                }
                await loadDatastores();
            } catch (error) {
                console.error(error);
                setUploadStatus('❌ Upload error: ' + error.message, false);
            }
        }
```

**Replace with this NEW version:**
```javascript
        function handleFiles(fileList) {
            if (!fileList || !fileList.length) return;
            
            const formData = new FormData();
            let totalSize = 0;
            
            // Add files to FormData and calculate total size
            for (const file of fileList) {
                formData.append('files', file);
                totalSize += file.size;
            }
            
            // Get progress bar elements
            const progressContainer = document.getElementById('upload-progress-container');
            const progressBar = document.getElementById('upload-progress-bar');
            const progressPercentage = document.getElementById('upload-percentage');
            const fileInfo = document.getElementById('upload-file-info');
            
            // Show progress bar and reset
            if (progressContainer) {
                progressContainer.classList.remove('hidden');
                if (progressBar) progressBar.style.width = '0%';
                if (progressPercentage) progressPercentage.textContent = '0%';
            }
            
            // Set file info
            const fileCount = fileList.length;
            const sizeText = formatBytes(totalSize);
            if (fileInfo) {
                fileInfo.textContent = `Uploading ${fileCount} file(s) - ${sizeText}`;
            }
            
            setUploadStatus('Preparing upload...', true);
            
            // Create XMLHttpRequest for progress tracking
            const xhr = new XMLHttpRequest();
            
            // Track upload progress
            xhr.upload.addEventListener('progress', (event) => {
                if (event.lengthComputable) {
                    const percentComplete = (event.loaded / event.total) * 100;
                    if (progressBar) progressBar.style.width = `${percentComplete}%`;
                    if (progressPercentage) progressPercentage.textContent = `${Math.round(percentComplete)}%`;
                    
                    if (percentComplete < 100) {
                        setUploadStatus(`Uploading... ${Math.round(percentComplete)}%`, true);
                    } else {
                        setUploadStatus('Processing files...', true);
                    }
                }
            });
            
            // Handle completion
            xhr.addEventListener('load', async () => {
                if (xhr.status >= 200 && xhr.status < 300) {
                    try {
                        const data = JSON.parse(xhr.responseText);
                        
                        if (progressBar) progressBar.style.width = '100%';
                        if (progressPercentage) progressPercentage.textContent = '100%';
                        
                        if (data.errors && data.errors.length) {
                            const messages = data.errors
                                .map((item) => `${item.filename || 'file'}: ${item.error}`)
                                .join('; ');
                            setUploadStatus('⚠️ Upload completed with warnings: ' + messages, false);
                        } else {
                            setUploadStatus('✅ Upload successful!', false);
                        }
                        
                        if (data.datastores && data.datastores.length) {
                            selectedDatastore = data.datastores[0].id;
                        }
                        
                        await loadDatastores();
                        
                        // Hide progress bar after 2 seconds
                        setTimeout(() => {
                            if (progressContainer) progressContainer.classList.add('hidden');
                        }, 2000);
                        
                    } catch (error) {
                        console.error('Parse error:', error);
                        setUploadStatus('❌ Upload error: Invalid response', false);
                        if (progressContainer) progressContainer.classList.add('hidden');
                    }
                } else {
                    setUploadStatus(`❌ Upload failed: ${xhr.statusText}`, false);
                    if (progressContainer) progressContainer.classList.add('hidden');
                }
            });
            
            // Handle errors
            xhr.addEventListener('error', () => {
                console.error('Upload error');
                setUploadStatus('❌ Upload error: Network failure', false);
                if (progressContainer) progressContainer.classList.add('hidden');
            });
            
            // Handle abort
            xhr.addEventListener('abort', () => {
                setUploadStatus('Upload cancelled', false);
                if (progressContainer) progressContainer.classList.add('hidden');
            });
            
            // Send request
            const token = ensureCSRFToken();
            xhr.open('POST', '/api/datastores/upload/');
            xhr.setRequestHeader('X-CSRFToken', token);
            xhr.send(formData);
        }
```

**How to do it:**
1. Press `Ctrl+G` and go to line `326`
2. Select from line 326 to line 362 (the entire function - 37 lines)
3. Delete them
4. Paste the new function

---

## ✅ **STEP 3: Add formatBytes Helper Function**

**Location:** After the `handleFiles` function (around line 363)

**Add this new function right after the closing `}` of `handleFiles`:**

```javascript

        function formatBytes(bytes) {
            if (bytes === 0) return '0 Bytes';
            const k = 1024;
            const sizes = ['Bytes', 'KB', 'MB', 'GB'];
            const i = Math.floor(Math.log(bytes) / Math.log(k));
            return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
        }
```

**How to do it:**
1. After replacing `handleFiles`, place your cursor at the end of the function (after the closing `}`)
2. Press Enter to create a new line
3. Paste the `formatBytes` function

---

## 🎉 **That's It! You're Done!**

### **What You'll See:**

When you upload files, you'll now see:
- ✅ **Progress bar** with smooth gradient animation
- ✅ **Real-time percentage** (0% → 100%)
- ✅ **File information** ("Uploading 2 file(s) - 5.2 MB")
- ✅ **Status updates** as it progresses
- ✅ **Auto-hide** after 2 seconds on completion

### **Test It:**
1. Save your `index.html` file
2. Refresh your browser (Ctrl+F5)
3. Upload a database file
4. Watch the beautiful progress bar in action! 🚀

---

## 📝 **Summary of Changes:**

| Step | What Changed | Lines |
|------|-------------|-------|
| 1 | Added progress bar HTML | 169-171 → 169-184 |
| 2 | Replaced handleFiles with XHR version | 326-362 → 326-437 |
| 3 | Added formatBytes helper | New function after handleFiles |

**Total lines added:** ~70 lines
**Total lines removed:** ~40 lines
**Net change:** +30 lines

---

## ❓ **Need Help?**

If something doesn't work:
1. Check browser console (F12) for errors
2. Make sure you replaced the ENTIRE `handleFiles` function
3. Verify the progress bar HTML is correctly placed
4. Clear browser cache (Ctrl+Shift+Delete)

**You've got this!** 💪
