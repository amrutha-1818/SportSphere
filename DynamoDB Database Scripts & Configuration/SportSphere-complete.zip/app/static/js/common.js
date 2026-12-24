/* Shared helpers used on every page: API calls, login state, navigation,
   toasts, modals and formatting. Exposed as the global object `SS`. */
(function () {
  'use strict';

  var TOKEN_KEY = 'sportsphere_token';
  var USER_KEY = 'sportsphere_user';

  // ---------- Login state ----------
  function getToken() { return localStorage.getItem(TOKEN_KEY); }
  function getUser() {
    try { return JSON.parse(localStorage.getItem(USER_KEY)); } catch (e) { return null; }
  }
  function setSession(token, user) {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  }
  function clearSession() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  }
  function logout() {
    clearSession();
    window.location.href = '/';
  }

  // ---------- API ----------
  // Calls the Flask backend. Resolves with the JSON body, or rejects with an
  // Error that carries .status and .fields (per-field validation messages).
  function api(path, options) {
    options = options || {};
    var headers = { 'Accept': 'application/json' };
    var token = getToken();
    if (token) headers['Authorization'] = 'Bearer ' + token;
    var init = { method: options.method || 'GET', headers: headers };
    if (options.body !== undefined) {
      headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(options.body);
    }
    return fetch('/api' + path, init).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (data) {
        if (res.ok) return data;
        var err = new Error(data.error || 'Request failed (' + res.status + ').');
        err.status = res.status;
        err.fields = data.fields || {};
        // Token expired or account removed: log out and go to the login page.
        if (res.status === 401 && token && !options.noRedirect) {
          clearSession();
          window.location.href = '/login?next=' + encodeURIComponent(location.pathname);
        }
        throw err;
      });
    }, function () {
      throw new Error('Cannot reach the server. Is it running?');
    });
  }

  // ---------- Formatting ----------
  function escapeHtml(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function money(value) {
    if (!value) return 'Free';
    return '\u20B9' + Number(value).toLocaleString('en-IN', { maximumFractionDigits: 2 });
  }
  function amount(value) {
    return '\u20B9' + Number(value || 0).toLocaleString('en-IN', { maximumFractionDigits: 2 });
  }
  function formatDate(iso) {
    return new Date(iso).toLocaleString('en-IN', {
      weekday: 'short', day: 'numeric', month: 'short', year: 'numeric',
      hour: 'numeric', minute: '2-digit'
    });
  }
  function dateParts(iso) {
    var d = new Date(iso);
    return {
      day: d.toLocaleString('en-IN', { day: '2-digit' }),
      month: d.toLocaleString('en-IN', { month: 'short' }).toUpperCase(),
      time: d.toLocaleString('en-IN', { hour: 'numeric', minute: '2-digit' })
    };
  }

  // ---------- Toasts ----------
  function toast(message, type) {
    var box = document.getElementById('toasts');
    var el = document.createElement('div');
    el.className = 'toast toast-' + (type || 'info');
    el.textContent = message;
    box.appendChild(el);
    setTimeout(function () { el.classList.add('hide'); }, 3800);
    setTimeout(function () { el.remove(); }, 4300);
  }

  // ---------- Modal ----------
  // openModal(title, html) returns { el, close }.
  function openModal(title, html) {
    var root = document.getElementById('modalRoot');
    var previous = document.activeElement;
    root.innerHTML =
      '<div class="modal-backdrop">' +
      '<div class="modal" role="dialog" aria-modal="true" aria-label="' + escapeHtml(title) + '">' +
      '<div class="modal-head"><h2>' + escapeHtml(title) + '</h2>' +
      '<button class="icon-btn" data-close aria-label="Close">&times;</button></div>' +
      '<div class="modal-body">' + html + '</div></div></div>';
    var backdrop = root.firstChild;
    function close() {
      root.innerHTML = '';
      document.removeEventListener('keydown', onKey);
      if (previous && previous.focus) previous.focus();
    }
    function onKey(e) { if (e.key === 'Escape') close(); }
    backdrop.addEventListener('mousedown', function (e) {
      if (e.target === backdrop || e.target.hasAttribute('data-close')) close();
    });
    document.addEventListener('keydown', onKey);
    var first = backdrop.querySelector('input, select, textarea, .modal-body button');
    (first || backdrop.querySelector('[data-close]')).focus();
    return { el: backdrop, close: close };
  }

  function confirmDialog(title, message, confirmLabel) {
    return new Promise(function (resolve) {
      var m = openModal(title,
        '<p>' + escapeHtml(message) + '</p><div class="modal-actions">' +
        '<button class="btn btn-ghost" data-no>Keep it</button>' +
        '<button class="btn btn-danger" data-yes>' + escapeHtml(confirmLabel || 'Confirm') + '</button></div>');
      m.el.querySelector('[data-yes]').addEventListener('click', function () { m.close(); resolve(true); });
      m.el.querySelector('[data-no]').addEventListener('click', function () { m.close(); resolve(false); });
    });
  }

  // ---------- Forms ----------
  function showFieldErrors(form, fields) {
    form.querySelectorAll('[data-error]').forEach(function (el) { el.textContent = ''; });
    form.querySelectorAll('.invalid').forEach(function (el) { el.classList.remove('invalid'); });
    Object.keys(fields || {}).forEach(function (name) {
      var msg = form.querySelector('[data-error="' + name + '"]');
      if (msg) msg.textContent = fields[name];
      var input = form.querySelector('[name="' + name + '"]');
      if (input) input.classList.add('invalid');
    });
  }
  function setBusy(button, busy, busyText) {
    if (busy) {
      button.dataset.label = button.textContent;
      button.textContent = busyText || 'Please wait...';
      button.disabled = true;
    } else {
      button.textContent = button.dataset.label || button.textContent;
      button.disabled = false;
    }
  }

  // ---------- Event card (home + events pages) ----------
  function eventCard(ev) {
    var d = dateParts(ev.date);
    var soldOut = ev.available_seats <= 0;
    var low = !soldOut && ev.available_seats <= Math.max(5, ev.total_seats * 0.1);
    var seats = soldOut ? 'Sold out' : ev.available_seats.toLocaleString('en-IN') + ' seats left';
    return '<a class="event-card" href="/events/' + encodeURIComponent(ev.id) + '">' +
      '<div class="event-date"><strong>' + d.day + '</strong><span>' + d.month + '</span></div>' +
      '<div class="event-body">' +
      '<span class="tag">' + escapeHtml(ev.sport) + '</span>' +
      '<h3>' + escapeHtml(ev.title) + '</h3>' +
      '<p class="muted">' + escapeHtml(ev.venue) + ', ' + escapeHtml(ev.city) + ' &middot; ' + d.time + '</p>' +
      '<div class="event-foot"><span class="price">' + money(ev.price) + '</span>' +
      '<span class="seats' + (soldOut ? ' out' : low ? ' low' : '') + '">' + seats + '</span></div>' +
      '</div></a>';
  }

  // ---------- Navigation ----------
  function renderNav() {
    var user = getUser();
    var slot = document.getElementById('navAuth');
    if (user && getToken()) {
      slot.innerHTML =
        '<a href="/dashboard" data-nav="dashboard">Dashboard</a>' +
        '<span class="nav-user">' + escapeHtml(user.name.split(' ')[0]) + '</span>' +
        '<button class="btn btn-ghost btn-sm" id="logoutBtn" type="button">Log out</button>';
      document.getElementById('logoutBtn').addEventListener('click', logout);
    } else {
      slot.innerHTML =
        '<a href="/login" data-nav="login">Log in</a>' +
        '<a class="btn btn-primary btn-sm" href="/register">Sign up</a>';
    }
    var path = location.pathname;
    var current = path === '/' ? 'home' : path.split('/')[1];
    document.querySelectorAll('[data-nav]').forEach(function (a) {
      if (a.dataset.nav === current) a.setAttribute('aria-current', 'page');
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    renderNav();
    // A field's error message disappears as soon as the user edits that field.
    document.addEventListener('input', function (e) {
      var form = e.target.form;
      if (!form || !e.target.name) return;
      e.target.classList.remove('invalid');
      var msg = form.querySelector('[data-error="' + e.target.name + '"]');
      if (msg) msg.textContent = '';
    });
    var toggle = document.getElementById('navToggle');
    var links = document.getElementById('navLinks');
    toggle.addEventListener('click', function () {
      var open = links.classList.toggle('open');
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  });

  window.SS = {
    api: api, getToken: getToken, getUser: getUser, setSession: setSession,
    clearSession: clearSession, logout: logout, escapeHtml: escapeHtml,
    money: money, amount: amount, formatDate: formatDate, dateParts: dateParts,
    toast: toast, openModal: openModal, confirmDialog: confirmDialog,
    showFieldErrors: showFieldErrors, setBusy: setBusy, eventCard: eventCard
  };
})();
