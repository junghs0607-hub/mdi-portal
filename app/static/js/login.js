/* Login page logic. */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    Api.clearTokens(); /* start clean; the login page is public */

    var form = document.getElementById("login-form");
    var msg = document.getElementById("login-msg");
    var btn = document.getElementById("login-btn");

    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      btn.disabled = true;
      msg.textContent = "로그인 중…";

      var payload = {
        email: document.getElementById("email").value.trim(),
        password: document.getElementById("password").value,
      };

      Api.auth("/api/auth/login", payload).then(function (res) {
        if (res.ok && res.data.access_token) {
          Api.setTokens(res.data.access_token, res.data.refresh_token);
          window.location.href = "/projects";
        } else {
          msg.textContent = res.data.error || "로그인에 실패했습니다.";
          btn.disabled = false;
        }
      });
    });
  });
})();
