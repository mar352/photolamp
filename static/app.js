// ── Nav scroll effect ──────────────────────────────────────────────────────
window.addEventListener('scroll', () => {
  document.getElementById('nav').classList.toggle('scrolled', window.scrollY > 20);
});

// ── Mobile menu ────────────────────────────────────────────────────────────
document.getElementById('hamburger')?.addEventListener('click', () => {
  document.getElementById('mobileMenu').classList.toggle('open');
});

// ── Option buttons (size) ──────────────────────────────────────────────────
document.querySelectorAll('.options').forEach(group => {
  group.querySelectorAll('.option-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      group.querySelectorAll('.option-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
    });
  });
});

// ── Color buttons ──────────────────────────────────────────────────────────
document.querySelectorAll('.color-options').forEach(group => {
  group.querySelectorAll('.color-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      group.querySelectorAll('.color-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
    });
  });
});

// ── Photo upload preview ───────────────────────────────────────────────────
function previewPhoto(event) {
  const file = event.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = (e) => {
    const preview = document.getElementById('uploadPreview');
    if (preview) {
      preview.innerHTML = `<img src="${e.target.result}" class="preview-img" alt="Preview" />`;
    }
  };
  reader.readAsDataURL(file);
}

// ── Toast ──────────────────────────────────────────────────────────────────
function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 3000);
}

// ── Add to cart (index page) ───────────────────────────────────────────────
function addToCart(id) {
  fetch('/api/cart/add', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id })
  })
  .then(r => r.json())
  .then(data => {
    showToast(data.message || 'Added to cart!');
    const badge = document.getElementById('cartBadge');
    if (badge) badge.textContent = data.count;
  });
}

// ── Newsletter ─────────────────────────────────────────────────────────────
document.getElementById('newsletterForm')?.addEventListener('submit', (e) => {
  e.preventDefault();
  const email = e.target.querySelector('input[type=email]').value;
  fetch('/api/newsletter', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email })
  })
  .then(r => r.json())
  .then(data => {
    showToast(data.message);
    e.target.reset();
  });
});

// ── Intersection observer for fade-in ─────────────────────────────────────
const observer = new IntersectionObserver((entries) => {
  entries.forEach(e => {
    if (e.isIntersecting) {
      e.target.style.opacity = '1';
      e.target.style.transform = 'translateY(0)';
    }
  });
}, { threshold: 0.1 });

document.querySelectorAll('.product-card, .step, .testimonial-card, .value').forEach(el => {
  el.style.opacity = '0';
  el.style.transform = 'translateY(24px)';
  el.style.transition = 'opacity .5s ease, transform .5s ease';
  observer.observe(el);
});

// ── Chat Widget ────────────────────────────────────────────────────────────
(function () {
  const fab       = document.getElementById('chatFab');
  const window_   = document.getElementById('chatWindow');
  const closeBtn  = document.getElementById('chatClose');
  const form      = document.getElementById('chatForm');
  const input     = document.getElementById('chatInput');
  const messages  = document.getElementById('chatMessages');
  const badge     = document.getElementById('chatFabBadge');
  const fabIcon   = document.getElementById('chatFabIcon');

  if (!fab) return;

  let isOpen = false;

  function toggleChat() {
    isOpen = !isOpen;
    window_.classList.toggle('open', isOpen);
    fabIcon.className = isOpen ? 'fa-solid fa-xmark' : 'fa-solid fa-comment-dots';
    if (isOpen) {
      badge.classList.add('hidden');
      input.focus();
      scrollToBottom();
    }
  }

  fab.addEventListener('click', toggleChat);
  closeBtn.addEventListener('click', toggleChat);

  // Close on outside click
  document.addEventListener('click', (e) => {
    if (isOpen && !document.getElementById('chatWidget').contains(e.target)) {
      toggleChat();
    }
  });

  function scrollToBottom() {
    setTimeout(() => { messages.scrollTop = messages.scrollHeight; }, 50);
  }

  function appendMessage(text, role) {
    const wrap = document.createElement('div');
    wrap.className = `chat-msg ${role}`;
    const bubble = document.createElement('div');
    bubble.className = 'msg-bubble';
    // Render **bold** and [link](url)
    bubble.innerHTML = text
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/\[(.+?)\]\((.+?)\)/g, '<a href="$2">$1</a>');
    wrap.appendChild(bubble);
    messages.appendChild(wrap);
    scrollToBottom();
    return wrap;
  }

  function showTyping() {
    const wrap = document.createElement('div');
    wrap.className = 'chat-msg bot';
    wrap.id = 'typingIndicator';
    wrap.innerHTML = `<div class="typing-bubble"><span></span><span></span><span></span></div>`;
    messages.appendChild(wrap);
    scrollToBottom();
  }

  function removeTyping() {
    document.getElementById('typingIndicator')?.remove();
  }

  async function sendMessage(text) {
    if (!text.trim()) return;
    appendMessage(text, 'user');
    input.value = '';
    showTyping();

    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text })
      });
      const data = await res.json();
      removeTyping();
      appendMessage(data.reply, 'bot');
    } catch {
      removeTyping();
      appendMessage('Oops, something went wrong. Please try again!', 'bot');
    }
  }

  form.addEventListener('submit', (e) => {
    e.preventDefault();
    sendMessage(input.value);
  });

  // Suggestion chips
  window.sendSuggestion = (text) => sendMessage(text);
})();

// ── Auth Modal (Firebase) ──────────────────────────────────────────────────
(function () {
  const overlay      = document.getElementById('authModal');
  const openBtn      = document.getElementById('openLoginBtn');
  const closeBtn     = document.getElementById('closeAuthBtn');
  const tabs         = document.querySelectorAll('.auth-tab');
  const loginForm    = document.getElementById('loginForm');
  const registerForm = document.getElementById('registerForm');

  if (!overlay) return;

  function openModal(tab = 'login') { overlay.classList.add('open'); switchTab(tab); }
  function closeModal() { overlay.classList.remove('open'); }

  openBtn?.addEventListener('click', () => openModal('login'));
  closeBtn?.addEventListener('click', closeModal);
  overlay.addEventListener('click', (e) => { if (e.target === overlay) closeModal(); });

  function switchTab(name) {
    tabs.forEach(t => t.classList.toggle('active', t.dataset.tab === name));
    loginForm.classList.toggle('hidden', name !== 'login');
    registerForm.classList.toggle('hidden', name !== 'register');
  }
  tabs.forEach(t => t.addEventListener('click', () => switchTab(t.dataset.tab)));
  document.querySelectorAll('.auth-switch a').forEach(a => {
    a.addEventListener('click', (e) => { e.preventDefault(); switchTab(a.dataset.tab); });
  });

  // ── Firebase helpers ──────────────────────────────────────────────────────
  async function sendTokenToFlask(idToken) {
    const res  = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ idToken })
    });
    return res.json();
  }

  // ── Login ─────────────────────────────────────────────────────────────────
  loginForm?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn   = loginForm.querySelector('button[type=submit]');
    const email = document.getElementById('loginEmail').value;
    const pass  = document.getElementById('loginPassword').value;
    btn.textContent = 'Logging in…'; btn.disabled = true;

    try {
      const cred    = await firebase.auth().signInWithEmailAndPassword(email, pass);
      const idToken = await cred.user.getIdToken();
      const data    = await sendTokenToFlask(idToken);
      if (data.error) { showToast(data.error); return; }
      showToast(data.message);
      closeModal();
      setTimeout(() => { window.location.href = data.redirect || '/'; }, 800);
    } catch (err) {
      showToast(firebaseErrMsg(err.code));
    } finally {
      btn.textContent = 'Log In'; btn.disabled = false;
    }
  });

  // ── Register ──────────────────────────────────────────────────────────────
  registerForm?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn   = registerForm.querySelector('button[type=submit]');
    const name  = document.getElementById('regName').value;
    const email = document.getElementById('regEmail').value;
    const pass  = document.getElementById('regPassword').value;
    btn.textContent = 'Creating…'; btn.disabled = true;

    try {
      // Create user via Flask (which calls Firebase Admin)
      const res  = await fetch('/api/auth/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, email, password: pass })
      });
      const data = await res.json();
      if (data.error) { showToast(data.error); return; }

      // Sign in with custom token so we get an ID token back
      const cred    = await firebase.auth().signInWithCustomToken(data.customToken);
      const idToken = await cred.user.getIdToken();
      await sendTokenToFlask(idToken);

      showToast(data.message);
      closeModal();
      setTimeout(() => location.reload(), 800);
    } catch (err) {
      showToast(firebaseErrMsg(err.code) || err.message);
    } finally {
      btn.textContent = 'Create Account'; btn.disabled = false;
    }
  });

  function firebaseErrMsg(code) {
    const map = {
      'auth/user-not-found':      'No account found with this email.',
      'auth/wrong-password':      'Incorrect password.',
      'auth/invalid-email':       'Invalid email address.',
      'auth/email-already-in-use':'An account with this email already exists.',
      'auth/weak-password':       'Password must be at least 6 characters.',
      'auth/too-many-requests':   'Too many attempts. Please try again later.',
      'auth/invalid-credential':  'Invalid email or password.',
    };
    return map[code] || 'Something went wrong. Please try again.';
  }

  // ── User dropdown toggle ──────────────────────────────────────────────────
  const userBtn      = document.getElementById('userBtn');
  const userDropdown = document.getElementById('userDropdown');
  userBtn?.addEventListener('click', (e) => {
    e.stopPropagation();
    userDropdown.classList.toggle('open');
  });
  document.addEventListener('click', () => userDropdown?.classList.remove('open'));
})();

// ── Chat Tabs ──────────────────────────────────────────────────────────────
let chatSessionId = null;
let adminPollInterval = null;

function switchChatTab(tab) {
  document.querySelectorAll('.chat-tab').forEach(t =>
    t.classList.toggle('active', t.dataset.tab === tab));
  document.querySelectorAll('.chat-tab-panel').forEach(p =>
    p.classList.toggle('active', p.id === 'tab' + tab.charAt(0).toUpperCase() + tab.slice(1)));

  const name = tab === 'bot' ? 'Lumie' : 'Admin Team';
  document.getElementById('chatHeaderName').textContent = name;

  if (tab === 'admin') {
    initAdminChat();
  } else {
    clearInterval(adminPollInterval);
  }
}

function initAdminChat() {
  // Generate or retrieve session ID
  if (!chatSessionId) {
    chatSessionId = 'sess_' + Date.now() + '_' + Math.random().toString(36).slice(2, 8);
    sessionStorage.setItem('chatSessionId', chatSessionId);
  }
  loadAdminMessages();
  clearInterval(adminPollInterval);
  adminPollInterval = setInterval(loadAdminMessages, 5000);
}

async function loadAdminMessages() {
  if (!chatSessionId) return;
  const res  = await fetch(`/api/chat/messages/${chatSessionId}`);
  const data = await res.json();
  const box  = document.getElementById('adminMessages');
  const msgs = data.messages || [];

  if (!msgs.length) return;

  box.innerHTML = msgs.map(m => {
    // customer's own messages → right (user), admin replies → left (bot)
    const isOwn = m.role === 'customer';
    return `
    <div class="chat-msg ${isOwn ? 'user' : 'bot'}">
      ${!isOwn ? `<div class="admin-reply-label"><i class="fa-solid fa-headset"></i> Admin</div>` : ''}
      <div class="msg-bubble">${m.text}</div>
    </div>`;
  }).join('');
  box.scrollTop = box.scrollHeight;

  // Show unread badge if admin replied and tab not active
  const lastMsg = msgs[msgs.length - 1];
  if (lastMsg.role === 'admin') {
    const badge = document.getElementById('adminUnreadBadge');
    if (badge && !document.querySelector('.chat-tab[data-tab="admin"]').classList.contains('active')) {
      badge.classList.remove('hidden');
    }
  }
}

// Admin chat form
document.getElementById('adminChatForm')?.addEventListener('submit', async (e) => {
  e.preventDefault();
  const input = document.getElementById('adminChatInput');
  const text  = input.value.trim();
  if (!text) return;

  if (!chatSessionId) {
    chatSessionId = sessionStorage.getItem('chatSessionId') ||
      'sess_' + Date.now() + '_' + Math.random().toString(36).slice(2, 8);
    sessionStorage.setItem('chatSessionId', chatSessionId);
  }

  input.value = '';

  // Optimistic UI — customer's own message goes right
  const box = document.getElementById('adminMessages');
  const div = document.createElement('div');
  div.className = 'chat-msg user';
  div.innerHTML = `<div class="msg-bubble">${text}</div>`;
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;

  await fetch('/api/chat/send', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, session_id: chatSessionId })
  });
});

// Clear unread badge when admin tab is clicked
document.querySelector('.chat-tab[data-tab="admin"]')?.addEventListener('click', () => {
  const badge = document.getElementById('adminUnreadBadge');
  if (badge) badge.classList.add('hidden');
});

// Restore session ID on page load
(function() {
  const saved = sessionStorage.getItem('chatSessionId');
  if (saved) chatSessionId = saved;
})();

// ── Notifications ──────────────────────────────────────────────────────────
(function () {
  const btn      = document.getElementById('notifBtn');
  const dropdown = document.getElementById('notifDropdown');
  const badge    = document.getElementById('notifBadge');
  const list     = document.getElementById('notifList');
  if (!btn) return;

  // Toggle dropdown
  btn.addEventListener('click', (e) => {
    e.stopPropagation();
    dropdown.classList.toggle('open');
    if (dropdown.classList.contains('open')) loadNotifications();
  });
  document.addEventListener('click', () => dropdown?.classList.remove('open'));

  async function loadNotifications() {
    const res  = await fetch('/api/notifications');
    const data = await res.json();
    const notifs = data.notifications || [];

    // Update badge
    if (data.unread > 0) {
      badge.textContent = data.unread > 9 ? '9+' : data.unread;
      badge.classList.remove('hidden');
    } else {
      badge.classList.add('hidden');
    }

    if (!notifs.length) {
      list.innerHTML = '<div class="notif-empty"><i class="fa-solid fa-bell-slash"></i><p>No notifications yet</p></div>';
      return;
    }

    list.innerHTML = notifs.map(n => `
      <div class="notif-item ${n.read ? '' : 'unread'}" onclick="readNotif('${n.id}', this)">
        <div class="notif-icon ${n.type}">
          ${n.type === 'order'      ? '<i class="fa-solid fa-bag-shopping"></i>' :
            n.type === 'processing' ? '<i class="fa-solid fa-gears"></i>' :
            n.type === 'completed'  ? '<i class="fa-solid fa-circle-check"></i>' :
            n.type === 'shipped'    ? '<i class="fa-solid fa-truck"></i>' :
                                      '<i class="fa-solid fa-bell"></i>'}
        </div>
        <div class="notif-body">
          <p>${n.message}</p>
          <span>${n.time}</span>
        </div>
        ${!n.read ? '<span class="notif-dot"></span>' : ''}
      </div>`).join('');
  }

  window.readNotif = async function(id, el) {
    el.classList.remove('unread');
    el.querySelector('.notif-dot')?.remove();
    await fetch('/api/notifications/read', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id })
    });
    // Update badge
    const cur = parseInt(badge.textContent) || 0;
    if (cur <= 1) badge.classList.add('hidden');
    else badge.textContent = cur - 1;
  };

  window.markAllRead = async function() {
    await fetch('/api/notifications/read', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({})
    });
    badge.classList.add('hidden');
    document.querySelectorAll('.notif-item').forEach(el => {
      el.classList.remove('unread');
      el.querySelector('.notif-dot')?.remove();
    });
  };

  // Poll every 30s
  loadNotifications();
  setInterval(loadNotifications, 30000);
})();
