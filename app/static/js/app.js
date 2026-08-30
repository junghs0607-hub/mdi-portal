/* AI Video Platform — minimal client-side health check. */
(function () {
  "use strict";

  function setText(id, value) {
    var el = document.getElementById(id);
    if (el) el.textContent = value;
  }

  function setBadge(id, state, text) {
    var el = document.getElementById(id);
    if (!el) return;
    el.className = "badge " + state;
    el.textContent = text;
  }

  function fmtDuration(seconds) {
    var s = Math.round(seconds);
    var days = Math.floor(s / 86400);
    var hours = Math.floor((s % 86400) / 3600);
    var minutes = Math.floor((s % 3600) / 60);
    var secs = s % 60;
    var parts = [];
    if (days) parts.push(days + "d");
    if (hours) parts.push(hours + "h");
    if (minutes) parts.push(minutes + "m");
    parts.push(secs + "s");
    return parts.join(" ");
  }

  function renderHealth(payload) {
    var connected = payload && payload.database && payload.database.connected;
    var statusText = connected ? "정상 (Connected)" : "연결 실패";

    setText("svc-service", payload ? payload.service : "—");
    setText("svc-version", payload ? payload.version : "—");
    setText("svc-env", payload && payload.environment ? payload.environment : "—");
    setText("svc-uptime", payload ? fmtDuration(payload.uptime_seconds) : "—");

    if (connected) {
      setBadge("db-status", "ok", statusText);
      setText("db-dialect", payload.database.dialect || "—");
      setText("db-error", "없음");
      setText("footer-health", "DB 정상 연결");
    } else {
      setBadge("db-status", "error", statusText);
      setText("db-dialect", "—");
      setText("db-error", (payload && payload.database && payload.database.error) || "데이터 없음");
      setText("footer-health", "DB 연결 실패");
    }
  }

  function checkHealth() {
    setBadge("db-status", "loading", "확인 중…");
    setText("footer-health", "상태 확인 중…");

    fetch("/api/health")
      .then(function (res) {
        return res.json().then(function (data) {
          return { ok: res.ok, data: data };
        });
      })
      .then(function (result) {
        renderHealth(result.data);
      })
      .catch(function (err) {
        setBadge("db-status", "error", "요청 실패");
        setText("svc-service", "—");
        setText("svc-version", "—");
        setText("db-dialect", "—");
        setText("db-error", err.message || String(err));
        setText("footer-health", "상태 확인 실패");
      });
  }

  /* --- Header auth indicator --- */
  function renderAuthIndicator() {
    var box = document.getElementById("auth-indicator");
    if (!box) return;

    if (window.Api && Api.hasToken()) {
      Api.request("GET", "/api/auth/profile")
        .then(function (res) {
          if (!res.ok) {
            Api.clearTokens();
            box.innerHTML = '<a class="nav-link" href="/login">로그인</a>';
            return;
          }
          var u = res.data;
          box.innerHTML =
            '<span class="nav-user">' + (u.full_name || u.email) + ' (' + (u.role || "") +
            ')</span>' +
            '<button class="btn btn-outline btn-sm" id="logout-btn">로그아웃</button>';
          var btn = document.getElementById("logout-btn");
          if (btn) btn.addEventListener("click", function () { Api.logout(); });
          // Show settings & admin nav only for admin.
          if (u.role === "ADMIN") {
            var navSettings = document.getElementById("nav-settings");
            if (navSettings) navSettings.hidden = false;
            var navAdmin = document.getElementById("nav-admin");
            if (navAdmin) navAdmin.hidden = false;
          }
        })
        .catch(function () {
          box.innerHTML = '<a class="nav-link" href="/login">로그인</a>';
        });
    } else {
      box.innerHTML = '<a class="nav-link" href="/login">로그인</a>';
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      checkHealth();
      renderAuthIndicator();
    });
  } else {
    checkHealth();
    renderAuthIndicator();
  }
})();
