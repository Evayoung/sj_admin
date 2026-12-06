/* SJ Interiors Admin — Client-side behaviors */

// HTMX loading bar
document.addEventListener('htmx:beforeRequest', function() {
  const loadingBar = document.getElementById('admin-loading-bar');
  if (loadingBar) loadingBar.style.opacity = '1';
});
document.addEventListener('htmx:afterRequest', function() {
  const loadingBar = document.getElementById('admin-loading-bar');
  if (loadingBar) loadingBar.style.opacity = '0';
});

// Ensure the mobile menu's explicit close control closes its Offcanvas drawer.
document.addEventListener('click', function(event) {
  const closeButton = event.target.closest('#adminMobileDrawer [data-bs-dismiss="offcanvas"]');
  if (!closeButton) return;
  const drawer = document.getElementById('adminMobileDrawer');
  if (drawer && window.bootstrap && bootstrap.Offcanvas) {
    bootstrap.Offcanvas.getOrCreateInstance(drawer).hide();
  }
});

// Bring mobile editors into view after a list item is opened or saved.
document.addEventListener('htmx:afterSwap', function(event) {
  const target = event.detail && event.detail.target;
  if (!target || !target.matches('#category-editor, #product-editor, #service-editor, #order-detail, #document-editor')) return;
  if (window.matchMedia('(max-width: 991.98px)').matches) {
    window.requestAnimationFrame(function() {
      target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  }
});

// Dynamic line items builder for documents
window.addDocumentItemRow = function() {
  const container = document.getElementById('document-items-container');
  if (!container) return;
  const row = document.createElement('div');
  row.className = 'row align-items-center g-2 doc-item-row';
  row.innerHTML = `
    <div class="col-12 col-md-3 mb-2"><label class="form-label small d-md-none">Category</label>
      <input type="text" name="item_category[]" placeholder="e.g. Curtains" aria-label="Item category" class="form-control">
    </div>
    <div class="col-12 col-md-3 mb-2"><label class="form-label small d-md-none">Item name</label>
      <input type="text" name="item_desc[]" placeholder="e.g. Blackout curtain fabric" aria-label="Item name" required class="form-control">
    </div>
    <div class="col-12 col-md-2 mb-2"><label class="form-label small d-md-none">Details</label>
      <input type="text" name="item_spec[]" placeholder="Size, fabric, finish" aria-label="Item details" class="form-control">
    </div>
    <div class="col-5 col-md-1 mb-2"><label class="form-label small d-md-none">Quantity</label>
      <input type="number" name="item_qty[]" value="1" step="any" min="0.01" placeholder="Qty" aria-label="Quantity" required class="form-control">
    </div>
    <div class="col-5 col-md-2 mb-2"><label class="form-label small d-md-none">Unit price (NGN)</label>
      <input type="number" name="item_price[]" value="" step="0.01" min="0" placeholder="0.00" aria-label="Unit price in Nigerian naira" required class="form-control">
    </div>
    <div class="col-2 col-md-1 mb-2">
      <button type="button" aria-label="Remove line item" class="btn btn-outline-danger w-100" onclick="this.closest('.row').remove();">
        <i class="bi bi-x-lg"></i>
      </button>
    </div>
  `;
  container.appendChild(row);
};

document.addEventListener('input', function(event) {
  if (event.target.matches('[name="item_qty[]"], [name="item_price[]"]')) {
    const total = document.getElementById('document-estimate-total');
    if (total) {
      const sum = Array.from(document.querySelectorAll('.doc-item-row')).reduce((acc, item) => {
        return acc + Number(item.querySelector('[name="item_qty[]"]').value || 0) * Number(item.querySelector('[name="item_price[]"]').value || 0);
      }, 0);
      total.textContent = new Intl.NumberFormat('en-NG', {style: 'currency', currency: 'NGN'}).format(sum);
    }
  }
});

// ─────────────────────────────────────────────────────────────────────────────
// Auto-slug generation for inputs with data-slug-source="true"
// The target slug input id is specified via data-slug-target="<id>"
// ─────────────────────────────────────────────────────────────────────────────
function _toSlug(text) {
  return text
    .toLowerCase()
    .trim()
    .replace(/[&]/g, 'and')
    .replace(/[^a-z0-9\s-]/g, '')
    .replace(/[\s_]+/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '');
}

document.addEventListener('htmx:afterSwap', _bindSlugListeners);
document.addEventListener('DOMContentLoaded', _bindSlugListeners);

function _bindSlugListeners() {
  document.querySelectorAll('[data-slug-source="true"]').forEach(function(src) {
    if (src._slugBound) return;
    src._slugBound = true;
    src.addEventListener('input', function() {
      const targetId = src.getAttribute('data-slug-target');
      if (!targetId) return;
      const target = document.getElementById(targetId);
      if (!target || target.value) return; // Don't overwrite if user typed a slug
      target.value = _toSlug(src.value);
    });
    // Also allow clearing the slug to auto-regenerate
    const targetId = src.getAttribute('data-slug-target');
    if (targetId) {
      const target = document.getElementById(targetId);
      if (target) {
        target.addEventListener('focus', function() {
          target._userEdited = true;
        });
        // Override: if target was cleared, re-enable auto-fill
        target.addEventListener('input', function() {
          if (!target.value) target._userEdited = false;
        });
      }
    }
  });
}

// ─────────────────────────────────────────────────────────────────────────────
// Media Library Picker — fills the field identified by window.currentMediaTarget
// Called from bootstrap modal when admin clicks an image thumbnail
// ─────────────────────────────────────────────────────────────────────────────
window.selectMediaForTarget = function(url) {
  const targetId = window.currentMediaTarget;
  if (!targetId) return;
  const el = document.getElementById(targetId);
  if (el) {
    el.value = url;
    el.dispatchEvent(new Event('input', { bubbles: true }));
  }
  // Close the modal
  const modal = document.getElementById('mediaPickerModal');
  if (modal) {
    const bsModal = bootstrap.Modal.getInstance(modal);
    if (bsModal) bsModal.hide();
  }
  window.currentMediaTarget = null;
};
