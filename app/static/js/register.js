/* Registration page logic. */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    var form = document.getElementById("register-form");
    var msg = document.getElementById("register-msg");
    var btn = document.getElementById("register-btn");

    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      btn.disabled = true;
      msg.textContent = "가입 중…";

      var payload = {
        email: document.getElementById("email").value.trim(),
        full_name: document.getElementById("full_name").value.trim(),
        password: document.getElementById("password").value,
      };

      Api.auth("/api/auth/register", payload).then(function (res) {
        if (res.ok && res.data.access_token) {
          Api.setTokens(res.data.access_token, res.data.refresh_token);
          window.location.href = "/projects";
        } else {
          msg.textContent = res.data.error || "회원가입에 실패했습니다.";
          btn.disabled = false;
        }
      });
    });
  });
})();
