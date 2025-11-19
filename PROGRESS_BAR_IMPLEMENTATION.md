# Progress Bar Implementation for index.html

## Quick Implementation Guide

Since the file editing tool is having issues with the large HTML file, here's a simple copy-paste solution:

### Step 1: Add Progress Bar HTML

Find this line in your `index.html` (around line 169):
```html
</div>
<div id="upload-status" class="mt-4 text-sm text-slate-500 dark:text-slate-300" aria-live="polite"></div>
```

Replace it with:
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
<div id="upload-status" class="mt-4 text-sm text-slate-500 dark:text-slate-300" aria-live="polite"></div>
```

### Step 2: Replace handleFiles Function

Find the `async function handleFiles(fileList)` function (around line 188) and replace it with this version:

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
  
  // Show progress bar and reset
  const progressContainer = document.getElementById('upload-progress-container');
  const progressBar = document.getElementById('upload-progress-bar');
  const progressPercentage = document.getElementById('upload-percentage');
  const fileInfo = document.getElementById('upload-file-info');
  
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

### Step 3: Add formatBytes Helper (if not already present)

Add this function after the `handleFiles` function:

```javascript
function formatBytes(bytes) {
  if (bytes === 0) return '0 Bytes';
  const k = 1024;
  const sizes = ['Bytes', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
}
```

## That's It!

Save the file and refresh your browser. You should now see a beautiful progress bar when uploading files!

## Visual Result

When you upload files, you'll see:
- **Progress bar** with gradient (brand-600 to brand-500)
- **Percentage** displayed (0% to 100%)
- **File info** showing count and total size
- **Smooth animations** as the bar fills
- **Auto-hide** after 2 seconds on completion

## Troubleshooting

If it doesn't work:
1. Check browser console for errors
2. Make sure you replaced the entire `handleFiles` function
3. Verify the progress bar HTML is added correctly
4. Clear browser cache and refresh

Enjoy your new progress bar! 🎉
