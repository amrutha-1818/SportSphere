/* Events page: search and filter the list of upcoming events. */
document.addEventListener('DOMContentLoaded', function () {
  'use strict';
  var form = document.getElementById('filters');
  var list = document.getElementById('eventList');
  var count = document.getElementById('resultCount');
  var sportSelect = document.getElementById('sport');
  var sportsLoaded = false;

  // Filters are kept in the address bar so a search can be shared or reloaded.
  var params = new URLSearchParams(location.search);
  form.q.value = params.get('q') || '';

  function load() {
    var query = new URLSearchParams();
    if (form.q.value.trim()) query.set('q', form.q.value.trim());
    if (sportSelect.value) query.set('sport', sportSelect.value);
    history.replaceState(null, '', query.toString() ? '?' + query : location.pathname);

    list.innerHTML = '<p class="muted">Loading events...</p>';
    SS.api('/events?' + query.toString()).then(function (data) {
      if (!sportsLoaded) {
        data.sports.forEach(function (s) {
          var opt = document.createElement('option');
          opt.value = s; opt.textContent = s;
          sportSelect.appendChild(opt);
        });
        sportsLoaded = true;
        var wanted = params.get('sport');
        if (wanted && data.sports.indexOf(wanted) !== -1) {
          sportSelect.value = wanted;
          return load();
        }
      }
      count.textContent = data.events.length + (data.events.length === 1 ? ' event' : ' events') + ' found';
      list.innerHTML = data.events.length
        ? data.events.map(SS.eventCard).join('')
        : '<p class="empty">No events match your search.</p>';
    }).catch(function (err) {
      count.textContent = '';
      list.innerHTML = '<p class="empty">' + SS.escapeHtml(err.message) + '</p>';
    });
  }

  form.addEventListener('submit', function (e) { e.preventDefault(); load(); });
  sportSelect.addEventListener('change', load);
  document.getElementById('clearFilters').addEventListener('click', function () {
    form.reset(); load();
  });
  load();
});
