# Manual Fix Instructions

## The Problem
The datastore_detail.html file has JavaScript errors. The `loadDatastore` function is missing.

## The Solution

Find this section in the file (around line 360-390):

```javascript
function hideLoadingOverlay(container) {
  $(container).find('.absolute.inset-0.z-50').fadeOut(200, function () {
    $(this).remove();
  });
}

async function refreshTableList() {
```

Replace it with:

```javascript
function hideLoadingOverlay(container) {
  $(container).find('.absolute.inset-0.z-50').fadeOut(200, function () {
    $(this).remove();
  });
}

async function loadDatastore(id) {
  renderLoadingState();
  try {
    const [detailResponse, tablesResponse] = await Promise.all([
      $.ajax({
        url: `/api/datastores/${id}/`,
        method: 'GET',
        dataType: 'json'
      }),
      $.ajax({
        url: `/api/datastores/${id}/tables/`,
        method: 'GET',
        data: { refresh: 'true' },
        dataType: 'json'
      })
    ]);

    renderDetail(detailResponse, tablesResponse);
  } catch (error) {
    console.error('Error loading datastore:', error);
    renderError(error.responseText || error.message || 'Failed to load datastore');
  }
}

async function refreshTableList() {
```

## OR - Easier: Just Restore from Git

```bash
cd c:\Users\admin\Documents\django_advance_concepts\localdbai
git checkout templates/ingest/datastore_detail.html
```

Then the page will work again!
