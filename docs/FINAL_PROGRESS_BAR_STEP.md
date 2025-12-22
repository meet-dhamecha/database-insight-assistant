# ✅ Progress Bar - Final Step

Your `index.html` now has the premium design! 

Now we just need to add the progress tracking JavaScript.

## 📝 **Final Step: Update handleFiles Function**

Open `templates/ingest/index.html` and find the `handleFiles` function (around line 326).

**Replace this entire function:**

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
      setUploadStatus('✅ Upload successful!', false);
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

**With this NEW version (copy everything below):**

```javascript
function handleFiles(fileList) {
  if (!fileList || !fileList.length) return;
  
  const formData = new FormData();
  let totalSize = 0;
  
  for (const file of fileList) {
    formData.append('files', file);
    totalSize += file.size;
  }
  
  const progressContainer = document.getElementById('upload-progress-container');
  const progressBar = document.getElementById('upload-progress-bar');
  const progressPercentage = document.getElementById('upload-percentage');
  const fileInfo = document.getElementById('upload-file-info');
  
  if (progressContainer) {
    progressContainer.classList.remove('hidden');
    if (progressBar) progressBar.style.width = '0%';
    if (progressPercentage) progressPercentage.textContent = '0%';
  }
  
  const fileCount = fileList.length;
  const sizeText = formatBytes(totalSize);
  if (fileInfo) {
    fileInfo.textContent = `Uploading ${fileCount} file(s) - ${sizeText}`;
  }
  
  setUploadStatus('Preparing upload...', true);
  
  const xhr = new XMLHttpRequest();
  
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
  
  xhr.addEventListener('error', () => {
    console.error('Upload error');
    setUploadStatus('❌ Upload error: Network failure', false);
    if (progressContainer) progressContainer.classList.add('hidden');
  });
  
  xhr.addEventListener('abort', () => {
    setUploadStatus('Upload cancelled', false);
    if (progressContainer) progressContainer.classList.add('hidden');
  });
  
  const token = ensureCSRFToken();
  xhr.open('POST', '/api/datastores/upload/');
  xhr.setRequestHeader('X-CSRFToken', token);
  xhr.send(formData);
}
```

## 🎉 **That's It!**

Save the file and refresh your browser. You should now see:
- ✅ Premium design with animations
- ✅ Real-time progress bar (0-100%)
- ✅ File count and size display
- ✅ Smooth gradient animation

Test it by uploading a database file! 🚀
