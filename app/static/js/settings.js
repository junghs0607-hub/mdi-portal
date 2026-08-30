/* Settings page: genres + AI providers. Admin-only. */
(function () {
  "use strict";

  function el(id) { return document.getElementById(id); }
  function esc(s) {
    var d = document.createElement("div");
    d.textContent = s === null || s === undefined ? "" : String(s);
    return d.innerHTML;
  }

  function isAdmin() {
    // role is rendered in header; we also verify via profile call.
    return window.__isAdmin === true;
  }

  function showMsg(id, text) { if (el(id)) el(id).textContent = text || ""; }

  /* ------------------------- Tabs ------------------------- */
  function initTabs() {
    var tabs = document.querySelectorAll("#settings-tabs .tab");
    tabs.forEach(function (tab) {
      tab.addEventListener("click", function () {
        tabs.forEach(function (t) { t.classList.remove("active"); });
        tab.classList.add("active");
        var name = tab.getAttribute("data-tab");
        document.querySelectorAll(".tab-panel").forEach(function (p) { p.classList.remove("active"); p.hidden = true; });
        var panel = el("panel-" + name);
        if (panel) { panel.hidden = false; panel.classList.add("active"); }
        if (name === "genres") loadGenres();
        if (name === "ai") loadProviders();
      });
    });
  }

  /* ------------------------- Genres ------------------------- */
  var editingGenreId = null;

  function resetGenreForm() {
    el("genre-form").hidden = true;
    el("genre-form-title").textContent = "새 장르";
    el("genre-name").value = "";
    el("genre-order").value = 0;
    ["genre-story", "genre-visual", "genre-camera", "genre-transformation", "genre-narration", "genre-prompt"]
      .forEach(function (id) { el(id).value = ""; });
    editingGenreId = null;
    showMsg("genre-msg", "");
  }

  function openGenreEditor(g) {
    editingGenreId = g ? g.id : null;
    el("genre-form").hidden = false;
    el("genre-form-title").textContent = g ? "장르 편집: " + g.name : "새 장르";
    el("genre-name").value = g ? g.name : "";
    el("genre-order").value = g ? g.sort_order : 0;
    if (g) {
      el("genre-story").value = g.story || "";
      el("genre-visual").value = g.visual || "";
      el("genre-camera").value = g.camera || "";
      el("genre-transformation").value = g.transformation || "";
      el("genre-narration").value = g.narration || "";
      el("genre-prompt").value = g.prompt || "";
    }
    el("genre-name").focus();
  }

  function renderGenres(genres) {
    var list = el("genre-list");
    if (!genres.length) {
      list.innerHTML = '<div class="empty">등록된 장르가 없습니다.</div>';
      return;
    }
    list.innerHTML = genres.map(function (g) {
      var settings = [g.story, g.visual, g.camera, g.transformation, g.narration, g.prompt]
        .map(function (v) { return v ? 1 : 0; }).reduce(function (a, b) { return a + b; }, 0);
      return '<div class="genre-row" data-id="' + g.id + '">' +
        '<div class="genre-info">' +
        '<strong>' + esc(g.name) + '</strong>' +
        '<span class="muted">' + (g.is_default ? "기본 · " : "") + '설정 ' + settings + '/6 · 순서 ' + g.sort_order + '</span>' +
        '</div>' +
        '<div class="genre-actions">' +
        '<button class="btn btn-outline btn-sm g-edit">편집</button>' +
        '<button class="btn btn-danger btn-sm g-del">삭제</button>' +
        '</div></div>';
    }).join("");

    list.querySelectorAll(".g-edit").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = Number(btn.closest(".genre-row").getAttribute("data-id"));
        openGenreEditor(genres.find(function (x) { return x.id === id; }));
      });
    });
    list.querySelectorAll(".g-del").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var row = btn.closest(".genre-row");
        var id = Number(row.getAttribute("data-id"));
        var g = genres.find(function (x) { return x.id === id; });
        if (!window.confirm("장르 '" + g.name + "'을 삭제하시겠습니까?")) return;
        Api.request("DELETE", "/api/genres/" + id).then(function (res) {
          if (res.ok) { loadGenres(); } else { window.alert(res.data.error || "삭제 실패"); }
        });
      });
    });
  }

  function loadGenres() {
    Api.request("GET", "/api/genres").then(function (res) {
      if (res.status === 401) { window.location.href = "/login"; return; }
      if (res.status === 403) { showMsg("genre-msg", "관리자 권한이 필요합니다."); return; }
      if (res.ok) renderGenres(res.data.genres || []);
      else showMsg("genre-msg", res.data.error || "조회 실패");
    });
  }

  function submitGenre(ev) {
    ev.preventDefault();
    var name = el("genre-name").value.trim();
    if (!name) { showMsg("genre-msg", "장르 이름을 입력하세요."); return; }
    var body = {
      name: name,
      sort_order: Number(el("genre-order").value || 0),
      story: el("genre-story").value,
      visual: el("genre-visual").value,
      camera: el("genre-camera").value,
      transformation: el("genre-transformation").value,
      narration: el("genre-narration").value,
      prompt: el("genre-prompt").value,
    };
    var req = editingGenreId
      ? Api.request("PUT", "/api/genres/" + editingGenreId, body)
      : Api.request("POST", "/api/genres", body);
    req.then(function (res) {
      if (res.ok) { resetGenreForm(); loadGenres(); }
      else showMsg("genre-msg", res.data.error || "저장 실패");
    });
  }

  /* ------------------------- AI Providers ------------------------- */
  function providerCard(p) {
    var defaultModel = p.default_model || "";
    var modelOptions = (p.models || []).map(function (m) {
      return '<option value="' + esc(m.name) + '" ' + (defaultModel === m.name ? "selected" : "") + '>' +
        esc(m.display_name || m.name) + '</option>';
    }).join("");
    var modelRows = (p.models || []).map(function (m) {
      return '<div class="ai-model-row" data-modelid="' + m.id + '">' +
        '<span>' + esc(m.display_name || m.name) + ' <span class="muted">(' + esc(m.name) + ')</span></span>' +
        '<span class="ai-model-toggle">' + (m.is_active ? "활성" : "비활성") + '</span>' +
        '<button class="btn btn-outline btn-sm m-default">기본</button>' +
        '<button class="btn btn-danger btn-sm m-del">삭제</button>' +
        '</div>';
    }).join("");

    return '<div class="ai-card" data-id="' + p.id + '">' +
      '<div class="ai-card-head">' +
      '<div><h3>' + esc(p.name) + ' <span class="muted">(' + esc(p.key) + ')</span></h3>' +
      '<div class="ai-toggles">' +
      '<label class="toggle"><input type="checkbox" class="ai-active" ' + (p.is_active ? "checked" : "") + '> 활성</label>' +
      '<label class="toggle"><input type="checkbox" class="ai-default" ' + (p.is_default ? "checked" : "") + '> 기본</label>' +
      '</div></div>' +
      '<div class="ai-card-actions">' +
      '<button class="btn btn-outline btn-sm ai-test">연결 테스트</button>' +
      '<span class="ai-test-result"></span>' +
      '</div></div>' +
      '<div class="ai-form">' +
      '<div class="field">' +
      '<label>API Key</label>' +
      // REQUIRED: ordinary text input, never type="password"
      '<input type="text" class="ai-key" placeholder="' + (p.has_api_key ? "•••••••• (저장됨)" : "API 키 입력") + '" value="' + esc(p.api_key) + '" />' +
      '<span class="hint">일반 텍스트로 표시됩니다.</span>' +
      '</div>' +
      '<div class="form-grid">' +
      '<div class="field">' +
      '<label>Base URL</label>' +
      '<input type="text" class="ai-base" value="' + esc(p.base_url) + '" />' +
      '</div>' +
      '<div class="field">' +
      '<label>기본 모델</label>' +
      '<select class="ai-model">' + modelOptions + '</select>' +
      '</div>' +
      '</div>' +
      '<div class="field field-actions">' +
      '<button class="btn btn-primary btn-sm ai-save">저장</button>' +
      '<button class="btn btn-outline btn-sm ai-add-model">+ 모델</button>' +
      '</div>' +
      '<div class="ai-models">' + modelRows + '</div>' +
      '</div></div>';
  }

  function renderProviders(providers) {
    var box = el("ai-providers");
    el("ai-count").textContent = providers.length + "개 provider";
    box.innerHTML = providers.map(providerCard).join("");
    box.querySelectorAll(".ai-card").forEach(bindProviderCard);
  }

  function bindProviderCard(card) {
    var id = Number(card.getAttribute("data-id"));
    var saveBtn = card.querySelector(".ai-save");
    var active = card.querySelector(".ai-active");
    var def = card.querySelector(".ai-default");

    saveBtn.addEventListener("click", function () {
      var body = {
        api_key: card.querySelector(".ai-key").value.trim(),
        base_url: card.querySelector(".ai-base").value.trim(),
        is_active: active.checked,
        is_default: def.checked,
      };
      Api.request("PUT", "/api/settings/providers/" + id, body).then(function (res) {
        if (res.ok) loadProviders();
        else window.alert(res.data.error || "저장 실패");
      });
    });

    // Test connection
    var testBtn = card.querySelector(".ai-test");
    testBtn.addEventListener("click", function () {
      var modelSel = card.querySelector(".ai-model");
      var model = modelSel ? modelSel.value : "";
      testBtn.disabled = true;
      var out = card.querySelector(".ai-test-result");
      if (out) { out.textContent = "테스트 중…"; out.className = "ai-test-result"; }
      Api.request("POST", "/api/settings/providers/" + id + "/test", { model: model }).then(function (res) {
        testBtn.disabled = false;
        if (out) {
          out.textContent = res.ok ? "연결 성공" : (res.data.error || "실패");
          out.className = "ai-test-result " + (res.ok ? "ok" : "err");
        }
      });
    });

    // Add model
    card.querySelector(".ai-add-model").addEventListener("click", function () {
      var name = window.prompt("모델 이름 (예: my-model)");
      if (!name) return;
      Api.request("POST", "/api/settings/models", { provider_id: id, name: name, display_name: name }).then(function (res) {
        if (res.ok) loadProviders(); else window.alert(res.data.error || "추가 실패");
      });
    });

    // Manage existing models
    card.querySelectorAll(".ai-model-row").forEach(function (row) {
      var modelId = Number(row.getAttribute("data-modelid"));
      var del = row.querySelector(".m-del");
      var defBtn = row.querySelector(".m-default");
      if (del) del.addEventListener("click", function () {
        if (!window.confirm("모델을 삭제하시겠습니까?")) return;
        Api.request("DELETE", "/api/settings/models/" + modelId).then(function (res) {
          if (res.ok) loadProviders(); else window.alert(res.data.error || "삭제 실패");
        });
      });
      if (defBtn) defBtn.addEventListener("click", function () {
        Api.request("PUT", "/api/settings/models/" + modelId, { is_default: true }).then(function (res) {
          if (res.ok) loadProviders();
        });
      });
    });
  }

  function loadProviders() {
    Api.request("GET", "/api/settings/providers").then(function (res) {
      if (res.status === 401) { window.location.href = "/login"; return; }
      if (res.status === 403) { el("ai-count").textContent = "관리자 권한이 필요합니다."; return; }
      if (res.ok) renderProviders(res.data.providers || []);
      else el("ai-count").textContent = res.data.error || "조회 실패";
    });
  }

  /* ------------------------- Boot ------------------------- */
  document.addEventListener("DOMContentLoaded", function () {
    if (!Api.requireLogin()) return;

    // Check admin role to gate management actions.
    Api.request("GET", "/api/auth/profile").then(function (res) {
      if (res.ok) {
        window.__isAdmin = (res.data.role === "ADMIN");
        if (!window.__isAdmin) {
          showMsg("genre-msg", "관리자 권한이 필요합니다.");
        }
      }
    });

    initTabs();

    el("genre-new-btn").addEventListener("click", function () { openGenreEditor(null); });
    el("genre-form").addEventListener("submit", submitGenre);
    el("genre-cancel").addEventListener("click", resetGenreForm);

    // Load the active tab's data.
    if (el("panel-genres").classList.contains("active")) loadGenres();
  });
})();
