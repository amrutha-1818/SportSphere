/* Login and registration forms. */
document.addEventListener('DOMContentLoaded', function () {
  'use strict';

  // After logging in, return to the page the visitor came from (same site only).
  function nextUrl() {
    var next = new URLSearchParams(location.search).get('next');
    return next && next.charAt(0) === '/' && next.charAt(1) !== '/' && next.charAt(1) !== '\\'
      ? next : '/dashboard';
  }
  if (SS.getToken() && SS.getUser()) { location.replace(nextUrl()); return; }

  var errorBox = document.getElementById('formError');
  function fail(form, err) {
    SS.showFieldErrors(form, err.fields);
    errorBox.textContent = err.message;
    errorBox.hidden = false;
  }
  function submit(form, path, body, busyText) {
    var button = form.querySelector('[type="submit"]');
    errorBox.hidden = true;
    SS.setBusy(button, true, busyText);
    SS.api(path, { method: 'POST', body: body, noRedirect: true }).then(function (data) {
      SS.setSession(data.token, data.user);
      location.href = nextUrl();
    }).catch(function (err) {
      fail(form, err);
      SS.setBusy(button, false);
    });
  }

  var login = document.getElementById('loginForm');
  if (login) {
    login.addEventListener('submit', function (e) {
      e.preventDefault();
      var errors = {};
      if (!login.email.value.trim()) errors.email = 'Email is required.';
      if (!login.password.value) errors.password = 'Password is required.';
      if (Object.keys(errors).length) {
        return fail(login, { message: 'Please fill in both fields.', fields: errors });
      }
      submit(login, '/auth/login',
        { email: login.email.value.trim(), password: login.password.value }, 'Logging in...');
    });
  }

  var register = document.getElementById('registerForm');
  if (register) {
    register.addEventListener('submit', function (e) {
      e.preventDefault();
      var f = register, errors = {};
      var pw = f.password.value;
      if (f.name.value.trim().length < 2) errors.name = 'Enter your full name.';
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(f.email.value.trim())) errors.email = 'Enter a valid email address.';
      if (pw.length < 8 || !/[A-Za-z]/.test(pw) || !/\d/.test(pw)) {
        errors.password = 'At least 8 characters, with a letter and a number.';
      }
      if (f.confirm.value !== pw) errors.confirm = 'Passwords do not match.';
      if (Object.keys(errors).length) {
        return fail(f, { message: 'Please correct the highlighted fields.', fields: errors });
      }
      submit(f, '/auth/register', {
        name: f.name.value.trim(), email: f.email.value.trim(),
        password: pw, role: f.role.value, phone: f.phone.value.trim()
      }, 'Creating account...');
    });
  }
});
