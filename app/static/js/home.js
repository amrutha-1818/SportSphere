/* Home page: live numbers in the scoreboard and the next few events. */
document.addEventListener('DOMContentLoaded', function () {
  'use strict';
  if (SS.getUser() && SS.getToken()) {
    var cta = document.getElementById('heroSecondary');
    cta.textContent = 'Go to dashboard';
    cta.href = '/dashboard';
  }

  var box = document.getElementById('featured');
  SS.api('/events?limit=100').then(function (data) {
    var events = data.events;
    var sports = {}, cities = {}, seats = 0;
    events.forEach(function (e) {
      sports[e.sport] = 1; cities[e.city.toLowerCase()] = 1; seats += e.available_seats;
    });
    document.getElementById('statEvents').textContent = events.length;
    document.getElementById('statSports').textContent = Object.keys(sports).length;
    document.getElementById('statCities').textContent = Object.keys(cities).length;
    document.getElementById('statSeats').textContent = seats.toLocaleString('en-IN');

    box.innerHTML = events.length
      ? events.slice(0, 6).map(SS.eventCard).join('')
      : '<p class="empty">No upcoming events yet. Check back soon.</p>';
  }).catch(function (err) {
    box.innerHTML = '<p class="empty">' + SS.escapeHtml(err.message) + '</p>';
  });
});
