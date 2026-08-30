/* Shared API helper: token storage + fetch wrapper. */
(function (global) {
  "use strict";

  var TOKEN_KEY = "aivideo_access_token";
  var REFRESH_KEY = "aivideo_refresh_token";

  var Api = {
    getToken: function () {
      return localStorage.getItem(TOKEN_KEY);
    },
    getRefreshToken: function () {
      return localStorage.getItem(REFRESH_KEY);
    },
    setTokens: function (access, refresh) {
      localStorage.setItem(TOKEN_KEY, access);
      if (refresh) localStorage.setItem(REFRESH_KEY, refresh);
    },
    clearTokens: function () {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(REFRESH_KEY);
    },
    hasToken: function () {
      return !!Api.getToken();
    },

    /* request(method, path, body) -> Promise<{ok, status, data}> */
    request: function (method, path, body) {
      var opts = {
        method: method,
        headers: { "Content-Type": "application/json" },
      };
      var token = Api.getToken();
      if (token) opts.headers["Authorization"] = "Bearer " + token;
      if (body !== undefined) opts.body = JSON.stringify(body);

      return fetch(path, opts).then(function (res) {
        return res
          .json()
          .catch(function () {
            return {};
          })
          .then(function (data) {
            return { ok: res.ok, status: res.status, data: data };
          });
      });
    },

    auth: function (path, body) {
      return fetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }).then(function (res) {
        return res
          .json()
          .catch(function () {
            return {};
          })
          .then(function (data) {
            return { ok: res.ok, status: res.status, data: data };
          });
      });
    },

    /* Redirect to login if not authenticated. Returns true if allowed. */
    requireLogin: function () {
      if (!Api.hasToken()) {
        window.location.href = "/login";
        return false;
      }
      return true;
    },

    logout: function () {
      Api.request("POST", "/api/auth/logout").finally(function () {
        Api.clearTokens();
        window.location.href = "/login";
      });
    },
  };

  global.Api = Api;
})(window);
