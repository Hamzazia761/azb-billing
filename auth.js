const apiBase = 'http://127.0.0.1:5000';

// Populated by requireAuth / requireAdmin
window.currentUser = null;

async function requireAuth() {
  try {
    const res = await fetch(`${apiBase}/api/me`, { credentials: 'include' });
    if (!res.ok) { window.location.replace('/login.html'); return null; }
    const user = await res.json();
    window.currentUser = user;
    renderUserBadge(user);
    return user;
  } catch {
    window.location.replace('/login.html');
    return null;
  }
}

async function requireAdmin() {
  const user = await requireAuth();
  if (!user) return null;
  if (user.role !== 'admin') { window.location.replace('/landing.html'); return null; }
  return user;
}

async function logout() {
  await fetch(`${apiBase}/api/logout`, { method: 'POST', credentials: 'include' });
  window.location.replace('/login.html');
}

function renderUserBadge(user) {
  const existing = document.getElementById('_userBadge');
  if (existing) return;
  const badge = document.createElement('div');
  badge.id = '_userBadge';
  badge.style.cssText = 'position:fixed;top:12px;right:16px;display:flex;align-items:center;gap:10px;background:rgba(255,255,255,0.92);border:1px solid rgba(15,118,110,0.2);border-radius:20px;padding:6px 14px;font-size:13px;font-weight:600;color:#0f766e;z-index:9999;box-shadow:0 2px 8px rgba(0,0,0,0.08);';
  const roleLabel = user.role === 'admin' ? ' (Admin)' : '';
  badge.innerHTML = `
    <span>${esc(user.username)}${roleLabel}</span>
    <a href="/profile.html" style="color:#2563eb;font-weight:700;font-size:13px;text-decoration:none;">Profile</a>
    <button onclick="logout()" style="background:none;border:none;cursor:pointer;color:#b91c1c;font-weight:700;font-size:13px;padding:0;">Logout</button>
  `;
  document.body.appendChild(badge);
}

function esc(s) { return String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
