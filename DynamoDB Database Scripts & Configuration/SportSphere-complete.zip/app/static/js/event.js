/* Event detail page: shows one event and lets an attendee book tickets. */
document.addEventListener('DOMContentLoaded', function () {
  'use strict';
  var MAX_TICKETS = 10;
  var page = document.getElementById('eventPage');
  var eventId = location.pathname.split('/').pop();
  var esc = SS.escapeHtml;

  function bookingBox(ev) {
    var user = SS.getUser();
    var started = new Date(ev.date) <= new Date();
    if (ev.status === 'cancelled') return '<p class="notice notice-warning">This event was cancelled.</p>';
    if (ev.status === 'completed' || started) return '<p class="notice">Booking is closed for this event.</p>';
    if (ev.available_seats <= 0) return '<p class="notice notice-warning">Sold out.</p>';
    if (!user || !SS.getToken()) {
      return '<p class="muted">Log in to book tickets.</p>' +
        '<a class="btn btn-primary btn-block" href="/login?next=' + encodeURIComponent(location.pathname) + '">Log in to book</a>';
    }
    if (user.role !== 'attendee') {
      return '<p class="notice">Tickets can be booked from an attendee account.</p>';
    }
    var max = Math.min(MAX_TICKETS, ev.available_seats);
    return '<form id="bookForm">' +
      '<label for="quantity">Tickets</label>' +
      '<div class="stepper">' +
      '<button type="button" class="icon-btn" data-step="-1" aria-label="Fewer tickets">&minus;</button>' +
      '<input type="number" id="quantity" name="quantity" value="1" min="1" max="' + max + '" required>' +
      '<button type="button" class="icon-btn" data-step="1" aria-label="More tickets">+</button>' +
      '</div>' +
      '<small class="hint">Up to ' + max + ' per booking.</small>' +
      '<div class="total-row"><span>Total</span><strong id="total"></strong></div>' +
      '<button class="btn btn-primary btn-block" type="submit">Book tickets</button>' +
      '</form>';
  }

  function render(ev) {
    document.title = ev.title + ' | SportSphere';
    var sold = ev.total_seats - ev.available_seats;
    var pct = Math.round((sold / ev.total_seats) * 100);
    page.innerHTML =
      '<a class="back-link" href="/events">&larr; All events</a>' +
      '<div class="detail-grid">' +
      '<article>' +
      '<span class="tag">' + esc(ev.sport) + '</span>' +
      '<h1 class="detail-title">' + esc(ev.title) + '</h1>' +
      '<dl class="facts">' +
      '<div><dt>When</dt><dd>' + SS.formatDate(ev.date) + '</dd></div>' +
      '<div><dt>Where</dt><dd>' + esc(ev.venue) + ', ' + esc(ev.city) + '</dd></div>' +
      '<div><dt>Organizer</dt><dd>' + esc(ev.organizer_name) + '</dd></div>' +
      '</dl>' +
      '<h2>About this event</h2>' +
      '<p class="description">' + (esc(ev.description) || 'No description provided.') + '</p>' +
      '</article>' +
      '<aside class="card book-card">' +
      '<div class="price-big">' + SS.money(ev.price) + '<small> per ticket</small></div>' +
      '<div class="meter" aria-hidden="true"><span style="width:' + pct + '%"></span></div>' +
      '<p class="muted">' + ev.available_seats.toLocaleString('en-IN') + ' of ' +
      ev.total_seats.toLocaleString('en-IN') + ' seats left</p>' +
      bookingBox(ev) +
      '</aside></div>';

    var form = document.getElementById('bookForm');
    if (!form) return;
    var qty = form.quantity;
    var max = Number(qty.max);
    function clamp() {
      var n = parseInt(qty.value, 10);
      if (isNaN(n) || n < 1) n = 1;
      if (n > max) n = max;
      qty.value = n;
      document.getElementById('total').textContent = ev.price ? SS.amount(ev.price * n) : 'Free';
      return n;
    }
    form.querySelectorAll('[data-step]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        qty.value = (parseInt(qty.value, 10) || 1) + Number(btn.dataset.step);
        clamp();
      });
    });
    qty.addEventListener('change', clamp);
    clamp();

    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var button = form.querySelector('[type="submit"]');
      SS.setBusy(button, true, 'Booking...');
      SS.api('/bookings', { method: 'POST', body: { event_id: ev.id, quantity: clamp() } })
        .then(function (data) {
          var b = data.booking;
          var m = SS.openModal('Booking confirmed',
            '<p>Your tickets for <strong>' + esc(b.event_title) + '</strong> are booked.</p>' +
            '<dl class="facts"><div><dt>Reference</dt><dd class="mono">' + esc(b.reference) + '</dd></div>' +
            '<div><dt>Tickets</dt><dd>' + b.quantity + '</dd></div>' +
            '<div><dt>Total</dt><dd>' + SS.amount(b.total_price) + '</dd></div></dl>' +
            '<div class="modal-actions"><a class="btn btn-primary" href="/dashboard#tickets">View my tickets</a></div>');
          load();
        })
        .catch(function (err) {
          SS.toast(err.message, 'error');
          SS.setBusy(button, false);
          if (err.status === 409) load();  // seat numbers changed - refresh them
        });
    });
  }

  function load() {
    return SS.api('/events/' + encodeURIComponent(eventId)).then(function (data) {
      render(data.event);
    }).catch(function (err) {
      page.innerHTML = '<p class="empty">' + esc(err.message) + '</p>' +
        '<p style="text-align:center"><a class="btn btn-ghost" href="/events">Back to events</a></p>';
    });
  }
  load();
});
