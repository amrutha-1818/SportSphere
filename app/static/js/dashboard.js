/* Dashboard: one page whose tabs depend on the signed-in user's role.
   attendee  -> My tickets
   organizer -> My events (create / edit / cancel / delete, see bookings)
   admin     -> All events, Users, All bookings
   everyone  -> Notifications, Profile */
document.addEventListener('DOMContentLoaded', function () {
  'use strict';
  var esc = SS.escapeHtml;
  var panel = document.getElementById('panel');
  var tabsEl = document.getElementById('tabs');
  var user = null;
  var sports = [];
  var currentTab = null;

  if (!SS.getToken()) { location.replace('/login?next=/dashboard'); return; }

  var TABS = {
    attendee: [['tickets', 'My tickets'], ['notifications', 'Notifications'], ['profile', 'Profile']],
    organizer: [['events', 'My events'], ['notifications', 'Notifications'], ['profile', 'Profile']],
    admin: [['events', 'All events'], ['users', 'Users'], ['bookings', 'All bookings'],
            ['notifications', 'Notifications'], ['profile', 'Profile']]
  };

  function badge(status) {
    return '<span class="badge badge-' + esc(status) + '">' + esc(status) + '</span>';
  }
  function showError(err) {
    panel.innerHTML = '<p class="empty">' + esc(err.message) + '</p>';
  }
  function table(headers, rows, emptyText) {
    if (!rows.length) return '<p class="empty">' + esc(emptyText) + '</p>';
    return '<div class="table-wrap"><table><thead><tr>' +
      headers.map(function (h) { return '<th>' + h + '</th>'; }).join('') +
      '</tr></thead><tbody>' + rows.join('') + '</tbody></table></div>';
  }

  // ---------- Stats ----------
  function loadStats() {
    SS.api('/dashboard').then(function (data) {
      document.getElementById('stats').innerHTML = data.stats.map(function (s) {
        var value = s.money ? SS.amount(s.value) : Number(s.value).toLocaleString('en-IN');
        return '<div class="stat"><span>' + value + '</span><small>' + esc(s.label) + '</small></div>';
      }).join('');
    }).catch(function () {});
  }

  // ---------- Tabs ----------
  function renderTabs() {
    tabsEl.innerHTML = TABS[user.role].map(function (t) {
      return '<button role="tab" data-tab="' + t[0] + '" aria-selected="' + (t[0] === currentTab) + '">' +
        t[1] + (t[0] === 'notifications' ? ' <span class="count" id="unreadCount" hidden></span>' : '') +
        '</button>';
    }).join('');
    refreshUnread();
  }
  function showTab(name) {
    var names = TABS[user.role].map(function (t) { return t[0]; });
    if (names.indexOf(name) === -1) name = names[0];
    currentTab = name;
    history.replaceState(null, '', '#' + name);
    renderTabs();
    panel.innerHTML = '<p class="muted">Loading...</p>';
    ({ tickets: loadTickets, events: loadEvents, users: loadUsers, bookings: loadAllBookings,
       notifications: loadNotifications, profile: loadProfile })[name]();
  }
  tabsEl.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-tab]');
    if (btn) showTab(btn.dataset.tab);
  });
  function refreshUnread() {
    SS.api('/notifications').then(function (data) {
      var el = document.getElementById('unreadCount');
      if (!el) return;
      el.textContent = data.unread;
      el.hidden = !data.unread;
    }).catch(function () {});
  }

  // ---------- Attendee: tickets ----------
  function loadTickets() {
    SS.api('/bookings').then(function (data) {
      if (!data.bookings.length) {
        panel.innerHTML = '<p class="empty">You have no bookings yet.</p>' +
          '<p style="text-align:center"><a class="btn btn-primary" href="/events">Browse events</a></p>';
        return;
      }
      panel.innerHTML = '<div class="ticket-list">' + data.bookings.map(function (b) {
        var d = SS.dateParts(b.event_date);
        var canCancel = b.status === 'confirmed' && new Date(b.event_date) > new Date();
        return '<article class="ticket' + (b.status === 'cancelled' ? ' is-cancelled' : '') + '">' +
          '<div class="ticket-stub"><strong>' + d.day + '</strong><span>' + d.month + '</span></div>' +
          '<div class="ticket-main">' +
          '<h3><a href="/events/' + encodeURIComponent(b.event_id) + '">' + esc(b.event_title) + '</a></h3>' +
          '<p class="muted">' + esc(b.event_venue) + ', ' + esc(b.event_city) + ' &middot; ' + d.time + '</p>' +
          '<p>' + b.quantity + (b.quantity === 1 ? ' ticket' : ' tickets') + ' &middot; ' +
          SS.amount(b.total_price) + ' &middot; <span class="mono">' + esc(b.reference) + '</span></p>' +
          '</div>' +
          '<div class="ticket-side">' + badge(b.status) +
          (canCancel ? '<button class="btn btn-ghost btn-sm" data-cancel="' + esc(b.id) +
            '" data-title="' + esc(b.event_title) + '">Cancel booking</button>' : '') +
          '</div></article>';
      }).join('') + '</div>';
    }).catch(showError);
  }

  // ---------- Organizer / admin: events ----------
  function toLocalInput(iso) {
    var d = new Date(iso);
    d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
    return d.toISOString().slice(0, 16);
  }

  function loadEvents() {
    SS.api('/events/mine').then(function (data) {
      var rows = data.events.map(function (ev) {
        var sold = ev.total_seats - ev.available_seats;
        var editable = ev.status !== 'cancelled';
        return '<tr>' +
          '<td data-label="Event"><a href="/events/' + encodeURIComponent(ev.id) + '"><strong>' + esc(ev.title) + '</strong></a>' +
          '<br><small class="muted">' + esc(ev.sport) + ' &middot; ' + esc(ev.city) +
          (user.role === 'admin' ? ' &middot; by ' + esc(ev.organizer_name) : '') + '</small></td>' +
          '<td data-label="Date">' + SS.formatDate(ev.date) + '</td>' +
          '<td data-label="Sold">' + sold + ' / ' + ev.total_seats + '</td>' +
          '<td data-label="Price">' + SS.money(ev.price) + '</td>' +
          '<td data-label="Status">' + badge(ev.status) + '</td>' +
          '<td class="actions">' +
          '<button class="btn btn-ghost btn-sm" data-ev-bookings="' + esc(ev.id) + '">Bookings</button>' +
          (editable ? '<button class="btn btn-ghost btn-sm" data-ev-edit="' + esc(ev.id) + '">Edit</button>' +
            '<button class="btn btn-ghost btn-sm" data-ev-cancel="' + esc(ev.id) + '">Cancel event</button>' : '') +
          '<button class="btn btn-danger btn-sm" data-ev-delete="' + esc(ev.id) + '">Delete</button>' +
          '</td></tr>';
      });
      panel.innerHTML =
        '<div class="panel-head"><h2>' + (user.role === 'admin' ? 'All events' : 'My events') + '</h2>' +
        '<button class="btn btn-primary" id="newEvent">+ New event</button></div>' +
        table(['Event', 'Date', 'Sold', 'Price', 'Status', ''], rows, 'No events yet. Create your first one.');
      panel._events = data.events;
      document.getElementById('newEvent').addEventListener('click', function () { eventForm(null); });
    }).catch(showError);
  }

  function eventForm(ev) {
    var v = ev || {};
    var m = SS.openModal(ev ? 'Edit event' : 'New event',
      '<form id="eventForm" novalidate>' +
      '<div class="form-error" id="eventFormError" hidden></div>' +
      '<div class="field"><label for="ev_title">Title</label>' +
      '<input id="ev_title" name="title" maxlength="120" value="' + esc(v.title) + '" required>' +
      '<small class="field-error" data-error="title"></small></div>' +
      '<div class="grid-2">' +
      '<div class="field"><label for="ev_sport">Sport</label><select id="ev_sport" name="sport">' +
      sports.map(function (s) {
        return '<option' + (s === v.sport ? ' selected' : '') + '>' + esc(s) + '</option>';
      }).join('') + '</select><small class="field-error" data-error="sport"></small></div>' +
      '<div class="field"><label for="ev_date">Date and time</label>' +
      '<input type="datetime-local" id="ev_date" name="date" value="' + (v.date ? toLocalInput(v.date) : '') + '" required>' +
      '<small class="field-error" data-error="date"></small></div>' +
      '<div class="field"><label for="ev_venue">Venue</label>' +
      '<input id="ev_venue" name="venue" maxlength="120" value="' + esc(v.venue) + '" required>' +
      '<small class="field-error" data-error="venue"></small></div>' +
      '<div class="field"><label for="ev_city">City</label>' +
      '<input id="ev_city" name="city" maxlength="80" value="' + esc(v.city) + '" required>' +
      '<small class="field-error" data-error="city"></small></div>' +
      '<div class="field"><label for="ev_price">Ticket price (\u20B9)</label>' +
      '<input type="number" id="ev_price" name="price" min="0" step="0.01" value="' + (v.price != null ? v.price : '') + '" required>' +
      '<small class="hint">Enter 0 for a free event.</small>' +
      '<small class="field-error" data-error="price"></small></div>' +
      '<div class="field"><label for="ev_seats">Total seats</label>' +
      '<input type="number" id="ev_seats" name="total_seats" min="1" step="1" value="' + (v.total_seats || '') + '" required>' +
      '<small class="field-error" data-error="total_seats"></small></div>' +
      '</div>' +
      '<div class="field"><label for="ev_desc">Description</label>' +
      '<textarea id="ev_desc" name="description" rows="4" maxlength="2000">' + esc(v.description) + '</textarea>' +
      '<small class="field-error" data-error="description"></small></div>' +
      '<div class="modal-actions"><button type="button" class="btn btn-ghost" data-close>Close</button>' +
      '<button class="btn btn-primary" type="submit">' + (ev ? 'Save changes' : 'Create event') + '</button></div>' +
      '</form>');

    var form = m.el.querySelector('#eventForm');
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var errorBox = form.querySelector('#eventFormError');
      var when = form.date.value ? new Date(form.date.value) : null;
      var body = {
        title: form.title.value.trim(),
        sport: form.sport.value,
        venue: form.venue.value.trim(),
        city: form.city.value.trim(),
        description: form.description.value.trim(),
        date: when && !isNaN(when) ? when.toISOString() : '',
        price: form.price.value === '' ? null : Number(form.price.value),
        total_seats: /^\d+$/.test(form.total_seats.value) ? Number(form.total_seats.value) : null
      };
      var button = form.querySelector('[type="submit"]');
      SS.setBusy(button, true, 'Saving...');
      errorBox.hidden = true;
      SS.api(ev ? '/events/' + ev.id : '/events', { method: ev ? 'PUT' : 'POST', body: body })
        .then(function () {
          m.close();
          SS.toast(ev ? 'Event updated.' : 'Event created.', 'success');
          loadEvents(); loadStats();
        })
        .catch(function (err) {
          SS.showFieldErrors(form, err.fields);
          errorBox.textContent = err.message;
          errorBox.hidden = false;
          SS.setBusy(button, false);
        });
    });
  }

  function showEventBookings(id) {
    SS.api('/events/' + id + '/bookings').then(function (data) {
      var rows = data.bookings.map(function (b) {
        return '<tr><td data-label="Attendee">' + esc(b.user_name) + '<br><small class="muted">' + esc(b.user_email) + '</small></td>' +
          '<td data-label="Reference" class="mono">' + esc(b.reference) + '</td>' +
          '<td data-label="Tickets">' + b.quantity + '</td>' +
          '<td data-label="Total">' + SS.amount(b.total_price) + '</td>' +
          '<td data-label="Status">' + badge(b.status) + '</td></tr>';
      });
      SS.openModal('Bookings: ' + data.event.title,
        table(['Attendee', 'Reference', 'Tickets', 'Total', 'Status'], rows, 'No bookings for this event yet.'));
    }).catch(function (err) { SS.toast(err.message, 'error'); });
  }

  // ---------- Admin: users ----------
  function loadUsers() {
    SS.api('/admin/users').then(function (data) {
      var rows = data.users.map(function (u) {
        var self = u.id === user.id;
        return '<tr><td data-label="Name"><strong>' + esc(u.name) + '</strong>' + (self ? ' <small class="muted">(you)</small>' : '') + '</td>' +
          '<td data-label="Email">' + esc(u.email) + '</td>' +
          '<td data-label="Joined">' + new Date(u.created_at).toLocaleDateString('en-IN') + '</td>' +
          '<td data-label="Role">' + (self ? badge(u.role) :
            '<select data-role="' + esc(u.id) + '" data-current="' + esc(u.role) + '" aria-label="Role for ' + esc(u.name) + '">' +
            ['attendee', 'organizer', 'admin'].map(function (r) {
              return '<option' + (r === u.role ? ' selected' : '') + '>' + r + '</option>';
            }).join('') + '</select>') + '</td>' +
          '<td class="actions">' + (self ? '' :
            '<button class="btn btn-danger btn-sm" data-user-delete="' + esc(u.id) + '" data-name="' + esc(u.name) + '">Delete</button>') +
          '</td></tr>';
      });
      panel.innerHTML = '<div class="panel-head"><h2>Users</h2></div>' +
        table(['Name', 'Email', 'Joined', 'Role', ''], rows, 'No users.');
    }).catch(showError);
  }

  // ---------- Admin: all bookings ----------
  function loadAllBookings() {
    SS.api('/admin/bookings').then(function (data) {
      var rows = data.bookings.map(function (b) {
        var canCancel = b.status === 'confirmed' && new Date(b.event_date) > new Date();
        return '<tr><td data-label="Reference" class="mono">' + esc(b.reference) + '</td>' +
          '<td data-label="Event">' + esc(b.event_title) + '<br><small class="muted">' + SS.formatDate(b.event_date) + '</small></td>' +
          '<td data-label="Attendee">' + esc(b.user_name) + '<br><small class="muted">' + esc(b.user_email) + '</small></td>' +
          '<td data-label="Tickets">' + b.quantity + '</td>' +
          '<td data-label="Total">' + SS.amount(b.total_price) + '</td>' +
          '<td data-label="Status">' + badge(b.status) + '</td>' +
          '<td class="actions">' + (canCancel ? '<button class="btn btn-ghost btn-sm" data-cancel="' + esc(b.id) +
            '" data-title="' + esc(b.event_title) + '">Cancel</button>' : '') + '</td></tr>';
      });
      panel.innerHTML = '<div class="panel-head"><h2>All bookings</h2></div>' +
        table(['Reference', 'Event', 'Attendee', 'Tickets', 'Total', 'Status', ''], rows, 'No bookings yet.');
    }).catch(showError);
  }

  // ---------- Notifications ----------
  function loadNotifications() {
    SS.api('/notifications').then(function (data) {
      var items = data.notifications.map(function (n) {
        return '<li class="note note-' + esc(n.kind) + (n.read ? '' : ' unread') + '">' +
          '<div><strong>' + esc(n.title) + '</strong><p>' + esc(n.message) + '</p>' +
          '<small class="muted">' + SS.formatDate(n.created_at) + '</small></div>' +
          (n.read ? '' : '<button class="btn btn-ghost btn-sm" data-read="' + esc(n.id) + '">Mark read</button>') +
          '</li>';
      });
      panel.innerHTML = '<div class="panel-head"><h2>Notifications</h2>' +
        (data.unread ? '<button class="btn btn-ghost" id="readAll">Mark all as read</button>' : '') + '</div>' +
        (items.length ? '<ul class="note-list">' + items.join('') + '</ul>' : '<p class="empty">No notifications yet.</p>');
      var all = document.getElementById('readAll');
      if (all) all.addEventListener('click', function () {
        SS.api('/notifications/read-all', { method: 'POST' }).then(loadNotifications).then(refreshUnread);
      });
    }).catch(showError);
  }

  // ---------- Profile ----------
  function loadProfile() {
    panel.innerHTML =
      '<div class="grid-2 profile">' +
      '<form class="card" id="nameForm" novalidate><h2>Your details</h2>' +
      '<div class="field"><label>Email</label><input value="' + esc(user.email) + '" disabled></div>' +
      '<div class="field"><label>Role</label><input value="' + esc(user.role) + '" disabled></div>' +
      '<div class="field"><label for="pf_name">Full name</label>' +
      '<input id="pf_name" name="name" maxlength="80" value="' + esc(user.name) + '" required>' +
      '<small class="field-error" data-error="name"></small></div>' +
      '<button class="btn btn-primary" type="submit">Save name</button></form>' +
      '<form class="card" id="passwordForm" novalidate><h2>Change password</h2>' +
      '<div class="field"><label for="pf_current">Current password</label>' +
      '<input type="password" id="pf_current" name="current_password" autocomplete="current-password" required>' +
      '<small class="field-error" data-error="current_password"></small></div>' +
      '<div class="field"><label for="pf_new">New password</label>' +
      '<input type="password" id="pf_new" name="new_password" autocomplete="new-password" required>' +
      '<small class="hint">At least 8 characters, with a letter and a number.</small>' +
      '<small class="field-error" data-error="new_password"></small></div>' +
      '<button class="btn btn-primary" type="submit">Update password</button></form></div>';

    function wire(formId, buildBody, successText) {
      var form = document.getElementById(formId);
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        var button = form.querySelector('[type="submit"]');
        SS.setBusy(button, true, 'Saving...');
        SS.api('/auth/me', { method: 'PUT', body: buildBody(form) }).then(function (data) {
          user = data.user;
          SS.setSession(null, user);
          SS.toast(successText, 'success');
          SS.showFieldErrors(form, {});
          setHeader();
          if (formId === 'passwordForm') form.reset();
        }).catch(function (err) {
          SS.showFieldErrors(form, err.fields);
          SS.toast(err.message, 'error');
        }).then(function () { SS.setBusy(button, false); });
      });
    }
    wire('nameForm', function (f) { return { name: f.name.value.trim() }; }, 'Name updated.');
    wire('passwordForm', function (f) {
      return { current_password: f.current_password.value, new_password: f.new_password.value || ' ' };
    }, 'Password updated.');
  }

  // ---------- Button clicks inside the panel ----------
  panel.addEventListener('click', function (e) {
    var t = e.target.closest('button');
    if (!t) return;
    var d = t.dataset;
    function fail(err) { SS.toast(err.message, 'error'); }
    function findEvent(id) {
      return (panel._events || []).filter(function (ev) { return ev.id === id; })[0];
    }

    if (d.cancel) {
      SS.confirmDialog('Cancel booking?', 'Cancel the booking for "' + d.title + '"? The seats will be released.', 'Cancel booking')
        .then(function (ok) {
          if (!ok) return;
          return SS.api('/bookings/' + d.cancel + '/cancel', { method: 'POST' }).then(function () {
            SS.toast('Booking cancelled.', 'success');
            showTab(currentTab); loadStats();
          });
        }).catch(fail);
    } else if (d.evEdit) {
      eventForm(findEvent(d.evEdit));
    } else if (d.evBookings) {
      showEventBookings(d.evBookings);
    } else if (d.evCancel) {
      var ev = findEvent(d.evCancel);
      SS.confirmDialog('Cancel event?', 'Cancel "' + ev.title + '"? All its bookings will be cancelled and ticket holders notified. This cannot be undone.', 'Cancel event')
        .then(function (ok) {
          if (!ok) return;
          return SS.api('/events/' + ev.id, { method: 'PUT', body: { status: 'cancelled' } }).then(function () {
            SS.toast('Event cancelled.', 'success');
            loadEvents(); loadStats();
          });
        }).catch(fail);
    } else if (d.evDelete) {
      var del = findEvent(d.evDelete);
      SS.confirmDialog('Delete event?', 'Permanently delete "' + del.title + '"?', 'Delete')
        .then(function (ok) {
          if (!ok) return;
          return SS.api('/events/' + del.id, { method: 'DELETE' }).then(function () {
            SS.toast('Event deleted.', 'success');
            loadEvents(); loadStats();
          });
        }).catch(fail);
    } else if (d.userDelete) {
      SS.confirmDialog('Delete user?', 'Permanently delete the account of ' + d.name + '?', 'Delete')
        .then(function (ok) {
          if (!ok) return;
          return SS.api('/admin/users/' + d.userDelete, { method: 'DELETE' }).then(function () {
            SS.toast('User deleted.', 'success');
            loadUsers(); loadStats();
          });
        }).catch(fail);
    } else if (d.read) {
      SS.api('/notifications/' + d.read + '/read', { method: 'POST' })
        .then(loadNotifications).then(refreshUnread).catch(fail);
    }
  });

  panel.addEventListener('change', function (e) {
    var select = e.target.closest('select[data-role]');
    if (!select) return;
    SS.api('/admin/users/' + select.dataset.role, { method: 'PATCH', body: { role: select.value } })
      .then(function () {
        select.dataset.current = select.value;
        SS.toast('Role updated.', 'success');
      })
      .catch(function (err) {
        select.value = select.dataset.current;
        SS.toast(err.message, 'error');
      });
  });

  // ---------- Start ----------
  function setHeader() {
    document.getElementById('dashRole').textContent = user.role + ' dashboard';
    document.getElementById('dashTitle').textContent = 'Hello, ' + user.name.split(' ')[0];
    document.getElementById('dashActions').innerHTML = user.role === 'attendee'
      ? '<a class="btn btn-primary" href="/events">Book tickets</a>' : '';
  }

  // Always ask the server who is logged in, so a role change made by an
  // admin is picked up on the next visit.
  Promise.all([SS.api('/auth/me'), SS.api('/events?limit=1')]).then(function (res) {
    user = res[0].user;
    sports = res[1].sports;
    SS.setSession(null, user);
    setHeader();
    loadStats();
    showTab(location.hash.slice(1));
  }).catch(showError);
});
