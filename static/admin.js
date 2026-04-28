// ── Toast ──────────────────────────────────────────────────────────────────
function showToast(msg) {
  const t = document.getElementById('toast');
  if (!t) return;
  t.textContent = msg;
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 3000);
}

// ── Sidebar toggle (mobile) ────────────────────────────────────────────────
document.getElementById('sidebarToggle')?.addEventListener('click', () => {
  document.getElementById('sidebar').classList.toggle('open');
});

// ── Pending badge ──────────────────────────────────────────────────────────
fetch('/admin/api/stats')
  .then(r => r.json())
  .then(d => {
    const b = document.getElementById('pendingBadge');
    if (b) b.textContent = d.queued || 0;
  }).catch(() => {});
