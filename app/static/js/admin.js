/* Admin dashboard (STEP 11). Admin-only; server enforces 403 for non-admin. */
(function () {
  "use strict";

  function el(id) { return document.getElementById(id); }
  function esc(s) {
    var d = document.createElement("div");
    d.textContent = s === null || s === undefined ? "" : String(s);
    return d.innerHTML;
  }
  function showMsg(id, text) { if (el(id)) el(id).textContent = text || ""; }

  /* ------------------------- Tabs ------------------------- */
  function initTabs() {
    var tabs = document.querySelectorAll("#admin-tabs .tab");
    var loaders = {
      users: loadUsers,
      genres: loadGenres,
      ai: loadAIProviders,
      models: loadAIModels,
      prompts: loadPrompts,
      tts: loadTTS,
      video: loadVideo,
      jobs: loadJobs,
      logs: loadLogs,
      settings: loadSystemSettings,
    };
    tabs.forEach(function (tab) {
      tab.addEventListener("click", function () {
        tabs.forEach(function (t) { t.classList.remove("active"); });
        tab.classList.add("active");
        var name = tab.getAttribute("data-tab");
        document.querySelectorAll(".tab-panel").forEach(function (p) {
          p.classList.remove("active");
          p.hidden = true;
        });
        var panel = el("panel-" + name);
        if (panel) { panel.hidden = false; panel.classList.add("active"); }
        if (loaders[name]) loaders[name]();
      });
    });
  }

  /* ------------------------- Users ------------------------- */
  function renderUsers(users) {
    var box = el("users-list");
    el("users-count").textContent = users.length + "명";
    var rows = users.map(function (u) {
      return '<tr>' +
        '<td><strong>' + esc(u.full_name || "—") + '</strong></td>' +
        '<td>' + esc(u.email) + '</td>' +
        '<td>' + (u.is_active ? '<span class="status-pill ok">활성</span>' : '<span class="status-pill err">비활성</span>') + '</td>' +
        '<td><select class="admin-select user-role" data-id="' + u.id + '">' +
          '<option value="USER"' + (u.role === "USER" ? " selected" : "") + '>USER</option>' +
          '<option value="ADMIN"' + (u.role === "ADMIN" ? " selected" : "") + '>ADMIN</option>' +
        '</select></td>' +
        '<td><button class="btn btn-outline btn-sm user-toggle" data-id="' + u.id + '" data-active="' + u.is_active + '">' + (u.is_active ? "비활성화" : "활성화") + '</button></td>' +
        '</tr>';
    }).join("");
    box.innerHTML = '<table class="admin-table"><thead><tr>' +
      '<th>이름</th><th>이메일</th><th>상태</th><th>역할</th><th>작업</th>' +
      '</tr></thead><tbody>' + rows + '</tbody></table>';

    box.querySelectorAll(".user-role").forEach(function (sel) {
      sel.addEventListener("change", function () {
        Api.request("PUT", "/api/admin/users/" + sel.getAttribute("data-id") + "/role", { role: sel.value })
          .then(function (res) {
            if (res.ok) loadUsers();
            else window.alert(res.data.error || "역할 변경 실패");
          });
      });
    });
    box.querySelectorAll(".user-toggle").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = btn.getAttribute("data-id");
        var active = btn.getAttribute("data-active") === "true";
        Api.request("PUT", "/api/admin/users/" + id + "/active", { is_active: !active })
          .then(function (res) {
            if (res.ok) loadUsers();
            else window.alert(res.data.error || "상태 변경 실패");
          });
      });
    });
  }

  function loadUsers() {
    Api.request("GET", "/api/admin/users").then(function (res) {
      if (res.status === 401) { window.location.href = "/login"; return; }
      if (res.status === 403) { el("users-list").innerHTML = '<div class="empty">관리자 권한이 필요합니다.</div>'; return; }
      if (res.ok) renderUsers(res.data.users || []);
      else el("users-list").innerHTML = '<div class="empty">' + esc(res.data.error || "조회 실패") + '</div>';
    });
  }

  /* ------------------------- Genres ------------------------- */
  var editingGenreId = null;

  function genreForm(g) {
    editingGenreId = g ? g.id : null;
    var title = g ? "장르 편집: " + g.name : "새 장르";
    var html =
      '<div class="admin-form" id="genre-editor">' +
      '<h3>' + esc(title) + '</h3>' +
      '<div class="form-grid">' +
      '<div class="field"><label>장르 이름</label><input type="text" id="g-name" value="' + esc(g ? g.name : "") + '" /></div>' +
      '<div class="field"><label>정렬 순서</label><input type="number" id="g-order" value="' + (g ? g.sort_order : 0) + '" /></div>' +
      '</div>' +
      '<div class="form-grid admin-grid-2">' +
      '<div class="field"><label>Story</label><textarea id="g-story" rows="2">' + esc(g ? g.story : "") + '</textarea></div>' +
      '<div class="field"><label>Visual</label><textarea id="g-visual" rows="2">' + esc(g ? g.visual : "") + '</textarea></div>' +
      '<div class="field"><label>Camera</label><textarea id="g-camera" rows="2">' + esc(g ? g.camera : "") + '</textarea></div>' +
      '<div class="field"><label>Transformation</label><textarea id="g-transformation" rows="2">' + esc(g ? g.transformation : "") + '</textarea></div>' +
      '<div class="field"><label>Narration</label><textarea id="g-narration" rows="2">' + esc(g ? g.narration : "") + '</textarea></div>' +
      '<div class="field"><label>Prompt</label><textarea id="g-prompt" rows="2">' + esc(g ? g.prompt : "") + '</textarea></div>' +
      '</div>' +
      '<div class="field field-actions">' +
      '<button class="btn btn-primary btn-sm g-save">저장</button>' +
      '<button class="btn btn-outline btn-sm g-cancel">취소</button>' +
      '</div></div>';
    var box = el("genres-list");
    box.insertAdjacentHTML("beforebegin", html);
    el("g-save").addEventListener("click", saveGenre);
    el("g-cancel").addEventListener("click", function () { var f = el("genre-editor"); if (f) f.remove(); });
  }

  function saveGenre() {
    var body = {
      name: el("g-name").value.trim(),
      sort_order: Number(el("g-order").value || 0),
      story: el("g-story").value,
      visual: el("g-visual").value,
      camera: el("g-camera").value,
      transformation: el("g-transformation").value,
      narration: el("g-narration").value,
      prompt: el("g-prompt").value,
    };
    if (!body.name) { window.alert("장르 이름을 입력하세요."); return; }
    var req = editingGenreId
      ? Api.request("PUT", "/api/genres/" + editingGenreId, body)
      : Api.request("POST", "/api/genres", body);
    req.then(function (res) {
      if (res.ok) loadGenres();
      else window.alert(res.data.error || "저장 실패");
    });
  }

  function renderGenres(genres) {
    var box = el("genres-list");
    if (!genres.length) { box.innerHTML = '<div class="empty">등록된 장르가 없습니다.</div>'; return; }
    box.innerHTML = genres.map(function (g) {
      return '<div class="admin-row" data-id="' + g.id + '">' +
        '<div class="info">' +
        '<strong>' + esc(g.name) + '</strong>' +
        '<div class="meta">' + (g.is_default ? "기본 · " : "") + '설정 순서 ' + g.sort_order + '</div>' +
        '</div>' +
        '<div class="actions">' +
        '<button class="btn btn-outline btn-sm g-edit">편집</button>' +
        '<button class="btn btn-danger btn-sm g-del">삭제</button>' +
        '</div></div>';
    }).join("");
    box.querySelectorAll(".g-edit").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = Number(btn.closest(".admin-row").getAttribute("data-id"));
        genreForm(genres.find(function (x) { return x.id === id; }));
      });
    });
    box.querySelectorAll(".g-del").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = Number(btn.closest(".admin-row").getAttribute("data-id"));
        var g = genres.find(function (x) { return x.id === id; });
        if (!window.confirm("장르 '" + g.name + "'을 삭제하시겠습니까?")) return;
        Api.request("DELETE", "/api/genres/" + id).then(function (res) {
          if (res.ok) loadGenres();
          else window.alert(res.data.error || "삭제 실패");
        });
      });
    });
  }

  function loadGenres() {
    Api.request("GET", "/api/genres").then(function (res) {
      if (res.status === 401) { window.location.href = "/login"; return; }
      if (res.ok) renderGenres(res.data.genres || []);
      else el("genres-list").innerHTML = '<div class="empty">' + esc(res.data.error || "조회 실패") + '</div>';
    });
  }

  /* ------------------------- AI Providers ------------------------- */
  function providerCard(p) {
    var modelOptions = (p.models || []).map(function (m) {
      return '<option value="' + esc(m.name) + '"' + (p.default_model === m.name ? " selected" : "") + '>' +
        esc(m.display_name || m.name) + '</option>';
    }).join("");
    var models = (p.models || []).map(function (m) {
      return '<div class="meta">' + esc(m.display_name || m.name) + ' <span class="muted">(' + esc(m.name) + ')' + (m.is_active ? "" : " · 비활성") + '</span></div>';
    }).join("");
    return '<div class="admin-card" data-id="' + p.id + '">' +
      '<div class="row"><div><h3>' + esc(p.name) + ' <span class="muted">(' + esc(p.key) + ')</span></h3></div>' +
      '<div class="actions">' +
      '<button class="btn btn-outline btn-sm ai-test">연결 테스트</button>' +
      '<span class="ai-test-result"></span>' +
      '</div></div>' +
      '<div class="admin-grid-2">' +
      '<div class="field"><label>Base URL</label><input type="text" class="ai-base" value="' + esc(p.base_url) + '" /></div>' +
      '<div class="field"><label>API Key</label><input type="text" class="ai-key" value="' + esc(p.api_key) + '" placeholder="' + (p.has_api_key ? "•••••••• (저장됨)" : "API 키 입력") + '" /></div>' +
      '</div>' +
      '<div class="row"><div class="toggle-field">' +
      '<label class="toggle"><input type="checkbox" class="ai-active"' + (p.is_active ? " checked" : "") + '> 활성</label> ' +
      '<label class="toggle"><input type="checkbox" class="ai-default"' + (p.is_default ? " checked" : "") + '> 기본</label>' +
      '</div>' +
      '<button class="btn btn-primary btn-sm ai-save">저장</button></div>' +
      (models ? '<div class="admin-hint">모델: ' + models + '</div>' : '') +
      '</div>';
  }

  function renderAIProviders(providers) {
    var box = el("ai-providers-list");
    el("ai-providers-count").textContent = providers.length + "개";
    box.innerHTML = providers.map(providerCard).join("");
    box.querySelectorAll(".admin-card").forEach(function (card) {
      var id = Number(card.getAttribute("data-id"));
      card.querySelector(".ai-save").addEventListener("click", function () {
        var body = {
          api_key: card.querySelector(".ai-key").value.trim(),
          base_url: card.querySelector(".ai-base").value.trim(),
          is_active: card.querySelector(".ai-active").checked,
          is_default: card.querySelector(".ai-default").checked,
        };
        Api.request("PUT", "/api/settings/providers/" + id, body).then(function (res) {
          if (res.ok) loadAIProviders();
          else window.alert(res.data.error || "저장 실패");
        });
      });
      card.querySelector(".ai-test").addEventListener("click", function () {
        var btn = card.querySelector(".ai-test");
        var out = card.querySelector(".ai-test-result");
        btn.disabled = true;
        out.textContent = "테스트 중…";
        Api.request("POST", "/api/settings/providers/" + id + "/test", {}).then(function (res) {
          btn.disabled = false;
          out.textContent = res.ok ? "연결 성공" : (res.data.error || "실패");
        });
      });
    });
  }

  function loadAIProviders() {
    Api.request("GET", "/api/settings/providers").then(function (res) {
      if (res.status === 401) { window.location.href = "/login"; return; }
      if (res.status === 403) { el("ai-providers-list").innerHTML = '<div class="empty">관리자 권한이 필요합니다.</div>'; return; }
      if (res.ok) renderAIProviders(res.data.providers || []);
      else el("ai-providers-list").innerHTML = '<div class="empty">' + esc(res.data.error || "조회 실패") + '</div>';
    });
  }

  /* ------------------------- AI Models ------------------------- */
  var providerMap = {};

  function renderAIModels(models) {
    var box = el("ai-models-list");
    el("ai-models-count").textContent = models.length + "개";
    if (!models.length) { box.innerHTML = '<div class="empty">등록된 모델이 없습니다.</div>'; return; }
    box.innerHTML = models.map(function (m) {
      return '<div class="admin-row" data-id="' + m.id + '">' +
        '<div class="info">' +
        '<strong>' + esc(m.display_name || m.name) + '</strong>' +
        '<div class="meta">' + esc(m.name) + ' · ' + esc(m.provider_key || m.provider_id) + '</div>' +
        '</div>' +
        '<div class="actions">' +
        '<label class="toggle"><input type="checkbox" class="m-active"' + (m.is_active ? " checked" : "") + '> 활성</label>' +
        '<button class="btn btn-outline btn-sm m-default">기본</button>' +
        '<button class="btn btn-danger btn-sm m-del">삭제</button>' +
        '</div></div>';
    }).join("");
    box.querySelectorAll(".admin-row").forEach(function (row) {
      var id = Number(row.getAttribute("data-id"));
      row.querySelector(".m-active").addEventListener("change", function (ev) {
        Api.request("PUT", "/api/settings/models/" + id, { is_active: ev.target.checked }).then(function (res) {
          if (!res.ok) window.alert(res.data.error || "변경 실패");
        });
      });
      row.querySelector(".m-default").addEventListener("click", function () {
        Api.request("PUT", "/api/settings/models/" + id, { is_default: true }).then(function (res) {
          if (res.ok) loadAIModels();
        });
      });
      row.querySelector(".m-del").addEventListener("click", function () {
        if (!window.confirm("모델을 삭제하시겠습니까?")) return;
        Api.request("DELETE", "/api/settings/models/" + id).then(function (res) {
          if (res.ok) loadAIModels();
          else window.alert(res.data.error || "삭제 실패");
        });
      });
    });
  }

  function loadAIModels() {
    Api.request("GET", "/api/settings/providers").then(function (pres) {
      if (pres.ok) {
        providerMap = {};
        (pres.data.providers || []).forEach(function (p) { providerMap[p.id] = p; });
        var sel = el("model-provider");
        sel.innerHTML = (pres.data.providers || []).map(function (p) {
          return '<option value="' + p.id + '">' + esc(p.name) + '</option>';
        }).join("");
      }
    });
    Api.request("GET", "/api/settings/models").then(function (res) {
      if (res.status === 401) { window.location.href = "/login"; return; }
      if (res.status === 403) { el("ai-models-list").innerHTML = '<div class="empty">관리자 권한이 필요합니다.</div>'; return; }
      if (res.ok) renderAIModels(res.data.models || []);
      else el("ai-models-list").innerHTML = '<div class="empty">' + esc(res.data.error || "조회 실패") + '</div>';
    });
  }

  function initModelForm() {
    var newBtn = el("ai-models-new");
    if (newBtn) newBtn.addEventListener("click", function () { el("admin-model-form").hidden = false; });
    el("model-cancel").addEventListener("click", function () { el("admin-model-form").hidden = true; });
    el("admin-model-form").addEventListener("submit", function (ev) {
      ev.preventDefault();
      var body = {
        provider_id: Number(el("model-provider").value),
        name: el("model-name").value.trim(),
        display_name: el("model-display").value.trim() || el("model-name").value.trim(),
      };
      if (!body.name) { window.alert("모델 이름을 입력하세요."); return; }
      Api.request("POST", "/api/settings/models", body).then(function (res) {
        if (res.ok) { el("admin-model-form").hidden = true; el("model-name").value = ""; el("model-display").value = ""; loadAIModels(); }
        else window.alert(res.data.error || "등록 실패");
      });
    });
  }

  /* ------------------------- Prompt Templates ------------------------- */
  var editingPromptId = null;

  function openPromptForm(t) {
    editingPromptId = t ? t.id : null;
    el("admin-prompt-form").hidden = false;
    el("prompt-name").value = t ? t.name : "";
    el("prompt-key").value = t ? t.key : "";
    el("prompt-category").value = t ? t.category : "video";
    el("prompt-desc").value = t ? t.description : "";
    el("prompt-content").value = t ? t.content : "";
    el("prompt-active").checked = t ? t.is_active : true;
    el("prompt-default").checked = t ? t.is_default : false;
    updatePromptVars();
    el("prompt-name").focus();
  }

  function updatePromptVars() {
    var content = el("prompt-content").value || "";
    var names = ["genre", "topic", "style", "duration", "language", "blueprint", "scene", "consistencyLock"];
    var used = names.filter(function (n) { return content.indexOf("{{" + n + "}}") !== -1; });
    var unknown = [];
    var re = /\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}/g;
    var m;
    while ((m = re.exec(content)) !== null) {
      if (names.indexOf(m[1]) === -1 && unknown.indexOf(m[1]) === -1) unknown.push(m[1]);
    }
    var msg = "사용 변수: " + (used.length ? used.join(", ") : "없음");
    if (unknown.length) msg += " · 미지원: " + unknown.join(", ");
    showMsg("prompt-vars-used", msg);
  }

  function renderPrompts(templates) {
    var box = el("prompts-list");
    el("prompts-count").textContent = templates.length + "개";
    if (!templates.length) { box.innerHTML = '<div class="empty">등록된 템플릿이 없습니다.</div>'; return; }
    box.innerHTML = templates.map(function (t) {
      return '<div class="admin-row" data-id="' + t.id + '">' +
        '<div class="info">' +
        '<strong>' + esc(t.name) + (t.is_default ? ' <span class="status-pill ok">기본</span>' : "") + '</strong>' +
        '<div class="meta"><code>' + esc(t.key) + '</code> · ' + esc(t.category) + ' · ' + (t.is_active ? "활성" : "비활성") + '</div>' +
        '<div class="json-view">' + esc((t.content || "").slice(0, 140)) + '</div>' +
        '</div>' +
        '<div class="actions">' +
        '<button class="btn btn-outline btn-sm p-edit">편집</button>' +
        '<button class="btn btn-outline btn-sm p-render">미리보기</button>' +
        '<button class="btn btn-danger btn-sm p-del">삭제</button>' +
        '</div></div>';
    }).join("");
    box.querySelectorAll(".admin-row").forEach(function (row) {
      var id = Number(row.getAttribute("data-id"));
      var t = templates.find(function (x) { return x.id === id; });
      row.querySelector(".p-edit").addEventListener("click", function () { openPromptForm(t); });
      row.querySelector(".p-render").addEventListener("click", function () { renderPreview(t); });
      row.querySelector(".p-del").addEventListener("click", function () {
        if (!window.confirm("템플릿 '" + t.name + "'을 삭제하시겠습니까?")) return;
        Api.request("DELETE", "/api/admin/prompt-templates/" + id).then(function (res) {
          if (res.ok) loadPrompts();
          else window.alert(res.data.error || "삭제 실패");
        });
      });
    });
  }

  function renderPreview(t) {
    var vars = {
      genre: "다큐멘터리",
      topic: "도시의 미래",
      style: "시네마틱",
      duration: 30,
      language: "ko",
      blueprint: "Hook→Question→Problem→Twist→Transformation→Reveal→Conclusion",
      scene: "1. 오프닝 (0-5초): 도시 스카이라인",
      consistencyLock: "공통 월드: 네온 시티, 9:16",
    };
    Api.request("POST", "/api/admin/prompt-templates/render", { template_id: t.id, variables: vars })
      .then(function (res) {
        if (!res.ok) { window.alert(res.data.error || "미리보기 실패"); return; }
        var out = el("prompt-preview");
        if (!out) {
          var d = document.createElement("div");
          d.id = "prompt-preview";
          d.className = "admin-form";
          el("prompts-list").insertAdjacentElement("beforebegin", d);
        }
        el("prompt-preview").innerHTML = '<h3>미리보기: ' + esc(t.name) + '</h3><pre style="white-space:pre-wrap;font-family:inherit;">' + esc(res.data.rendered) + '</pre>';
      });
  }

  function loadPrompts() {
    Api.request("GET", "/api/admin/prompt-templates").then(function (res) {
      if (res.status === 401) { window.location.href = "/login"; return; }
      if (res.status === 403) { el("prompts-list").innerHTML = '<div class="empty">관리자 권한이 필요합니다.</div>'; return; }
      if (res.ok) renderPrompts(res.data.templates || []);
      else el("prompts-list").innerHTML = '<div class="empty">' + esc(res.data.error || "조회 실패") + '</div>';
    });
  }

  function initPromptForm() {
    el("admin-prompt-new").addEventListener("click", function () { openPromptForm(null); });
    el("prompt-cancel").addEventListener("click", function () { el("admin-prompt-form").hidden = true; });
    el("prompt-content").addEventListener("input", updatePromptVars);
    el("admin-prompt-form").addEventListener("submit", function (ev) {
      ev.preventDefault();
      var name = el("prompt-name").value.trim();
      if (!name) { window.alert("템플릿 이름을 입력하세요."); return; }
      var body = {
        name: name,
        key: el("prompt-key").value.trim(),
        category: el("prompt-category").value,
        description: el("prompt-desc").value.trim(),
        content: el("prompt-content").value,
        is_active: el("prompt-active").checked,
        is_default: el("prompt-default").checked,
      };
      var req = editingPromptId
        ? Api.request("PUT", "/api/admin/prompt-templates/" + editingPromptId, body)
        : Api.request("POST", "/api/admin/prompt-templates", body);
      req.then(function (res) {
        if (res.ok) { el("admin-prompt-form").hidden = true; loadPrompts(); }
        else window.alert(res.data.error || "저장 실패");
      });
    });
  }

  /* ------------------------- TTS ------------------------- */
  function renderTTS(d) {
    var adapters = (d.adapters || []).map(function (a) { return a.key; });
    el("tts-adapters-info").textContent = "지원: " + adapters.join(", ");
    var s = d.settings || {};
    var val = function (key) { return s[key] === undefined || s[key] === null ? "" : s[key]; };
    el("tts-layout").innerHTML =
      '<div class="admin-card">' +
      '<h3>기본 TTS 설정</h3>' +
      '<div class="admin-grid-2">' +
      '<div class="field"><label>Provider</label><select id="tts-provider">' + adapters.map(function (a) { return '<option value="' + esc(a) + '"' + (val("tts.default.provider") === a ? " selected" : "") + '>' + esc(a) + '</option>'; }).join("") + '</select></div>' +
      '<div class="field"><label>Model</label><input type="text" id="tts-model" value="' + esc(val("tts.default.model")) + '" /></div>' +
      '<div class="field"><label>Voice</label><input type="text" id="tts-voice" value="' + esc(val("tts.default.voice")) + '" /></div>' +
      '<div class="field"><label>Language</label><input type="text" id="tts-language" value="' + esc(val("tts.default.language")) + '" /></div>' +
      '<div class="field"><label>Speed</label><input type="number" step="0.05" id="tts-speed" value="' + esc(val("tts.default.speed")) + '" /></div>' +
      '<div class="field"><label>Pitch</label><input type="number" step="0.05" id="tts-pitch" value="' + esc(val("tts.default.pitch")) + '" /></div>' +
      '</div>' +
      '<div class="field field-actions"><button class="btn btn-primary btn-sm" id="tts-save">저장</button></div>' +
      '</div>';
    el("tts-save").addEventListener("click", function () {
      var body = {
        provider: el("tts-provider").value,
        model: el("tts-model").value,
        voice: el("tts-voice").value,
        language: el("tts-language").value,
        speed: Number(el("tts-speed").value || 1.0),
        pitch: Number(el("tts-pitch").value || 1.0),
      };
      Api.request("PUT", "/api/admin/tts/settings", body).then(function (res) {
        if (res.ok) loadTTS();
        else window.alert(res.data.error || "저장 실패");
      });
    });
  }

  function loadTTS() {
    Api.request("GET", "/api/admin/tts").then(function (res) {
      if (res.status === 401) { window.location.href = "/login"; return; }
      if (res.status === 403) { el("tts-layout").innerHTML = '<div class="empty">관리자 권한이 필요합니다.</div>'; return; }
      if (res.ok) renderTTS(res.data);
      else el("tts-layout").innerHTML = '<div class="empty">' + esc(res.data.error || "조회 실패") + '</div>';
    });
  }

  /* ------------------------- Video Providers ------------------------- */
  function renderVideo(d) {
    var adapters = d.adapters || [];
    el("video-adapters-info").textContent = "지원: " + adapters.map(function (a) { return a.key; }).join(", ");
    var s = d.settings || {};
    var val = function (key) { return s[key] === undefined || s[key] === null ? "" : s[key]; };
    var ratioOptions = (d.aspect_ratio_choices || []).map(function (r) {
      return '<option value="' + esc(r) + '"' + (val("video.default.aspect_ratio") === r ? " selected" : "") + '>' + esc(r) + '</option>';
    }).join("");

    var providerSections = adapters.map(function (a) {
      return '<div class="admin-card" data-key="' + esc(a.key) + '">' +
        '<h3>' + esc(a.key) + '</h3>' +
        '<div class="admin-grid-2">' +
        '<div class="field"><label>API URL / Base URL</label><input type="text" class="v-base" value="' + esc(a.base_url || "") + '" /></div>' +
        '<div class="field"><label>API Key</label><input type="text" class="v-key" value="' + esc(a.api_key || "") + '" placeholder="' + (a.api_key ? "저장됨" : "API 키 입력") + '" /></div>' +
        '</div></div>';
    }).join("");

    el("video-layout").innerHTML =
      '<div class="admin-card">' +
      '<h3>기본 비디오 설정</h3>' +
      '<div class="admin-grid-2">' +
      '<div class="field"><label>Provider</label><select id="vid-provider">' + adapters.map(function (a) { return '<option value="' + esc(a.key) + '"' + (val("video.default.provider") === a.key ? " selected" : "") + '>' + esc(a.key) + '</option>'; }).join("") + '</select></div>' +
      '<div class="field"><label>Model</label><input type="text" id="vid-model" value="' + esc(val("video.default.model")) + '" /></div>' +
      '<div class="field"><label>API URL</label><input type="text" id="vid-api-url" value="' + esc(val("video.default.api_url")) + '" /></div>' +
      '<div class="field"><label>API Key</label><input type="text" id="vid-api-key" value="' + esc(val("video.default.api_key")) + '" /></div>' +
      '<div class="field"><label>Resolution</label><input type="text" id="vid-resolution" value="' + esc(val("video.default.resolution")) + '" /></div>' +
      '<div class="field"><label>FPS</label><input type="number" step="1" id="vid-fps" value="' + esc(val("video.default.fps")) + '" /></div>' +
      '<div class="field"><label>Aspect Ratio</label><select id="vid-ratio">' + ratioOptions + '</select></div>' +
      '</div>' +
      '<div class="field field-actions"><button class="btn btn-primary btn-sm" id="vid-save">저장</button></div>' +
      '</div>' +
      providerSections;
    el("vid-save").addEventListener("click", function () {
      var providers = [];
      el("video-layout").querySelectorAll(".admin-card[data-key]").forEach(function (card) {
        providers.push({
          key: card.getAttribute("data-key"),
          api_key: card.querySelector(".v-key").value.trim(),
          base_url: card.querySelector(".v-base").value.trim(),
        });
      });
      var body = {
        providers: providers,
        provider: el("vid-provider").value,
        model: el("vid-model").value,
        api_url: el("vid-api-url").value,
        api_key: el("vid-api-key").value,
        resolution: el("vid-resolution").value,
        fps: Number(el("vid-fps").value || 30),
        aspect_ratio: el("vid-ratio").value,
      };
      Api.request("PUT", "/api/admin/video/providers", body).then(function (res) {
        if (res.ok) loadVideo();
        else window.alert(res.data.error || "저장 실패");
      });
    });
  }

  function loadVideo() {
    Api.request("GET", "/api/admin/video/providers").then(function (res) {
      if (res.status === 401) { window.location.href = "/login"; return; }
      if (res.status === 403) { el("video-layout").innerHTML = '<div class="empty">관리자 권한이 필요합니다.</div>'; return; }
      if (res.ok) renderVideo(res.data);
      else el("video-layout").innerHTML = '<div class="empty">' + esc(res.data.error || "조회 실패") + '</div>';
    });
  }

  /* ------------------------- Jobs ------------------------- */
  var statusClass = function (status) {
    if (status === "COMPLETED") return "ok";
    if (status === "FAILED" || status === "CANCELLED") return "err";
    if (status === "QUEUED") return "warn";
    return "";
  };

  function renderJobs(data) {
    var box = el("jobs-list");
    el("jobs-count").textContent = data.total + "개 (표시 " + data.count + ")";
    if (!data.jobs.length) { box.innerHTML = '<div class="empty">Job이 없습니다.</div>'; return; }
    box.innerHTML = data.jobs.map(function (j) {
      var terminal = ["COMPLETED", "FAILED", "CANCELLED"].indexOf(j.status) !== -1;
      return '<div class="admin-row" data-id="' + j.id + '">' +
        '<div class="info">' +
        '<strong>#' + j.id + ' · ' + esc(j.project_title || ("프로젝트 " + j.project_id)) + '</strong>' +
        '<div class="meta">' + esc(j.owner_email || ("사용자 " + j.owner_id)) + ' · ' + esc(j.stage_label || j.stage || "—") + ' · ' + j.progress + '%' + (j.attempt > 1 ? " · 시도 " + j.attempt : "") + '</div>' +
        (j.detail ? '<div class="meta">' + esc(j.detail) + '</div>' : '') +
        (j.error ? '<div class="meta">오류: ' + esc(j.error) + '</div>' : '') +
        '</div>' +
        '<div class="actions">' +
        '<span class="status-pill ' + statusClass(j.status) + '">' + esc(j.status) + '</span>' +
        (j.status !== "CANCELLED" && !terminal ? '<button class="btn btn-outline btn-sm j-cancel">취소</button>' : '') +
        (terminal ? '<button class="btn btn-outline btn-sm j-retry">재시도</button>' : '') +
        '</div></div>';
    }).join("");
    box.querySelectorAll(".admin-row").forEach(function (row) {
      var id = Number(row.getAttribute("data-id"));
      var c = row.querySelector(".j-cancel");
      if (c) c.addEventListener("click", function () {
        Api.request("POST", "/api/admin/jobs/" + id + "/cancel").then(function (res) {
          if (res.ok) loadJobs();
          else window.alert(res.data.error || "취소 실패");
        });
      });
      var r = row.querySelector(".j-retry");
      if (r) r.addEventListener("click", function () {
        Api.request("POST", "/api/admin/jobs/" + id + "/retry").then(function (res) {
          if (res.ok) loadJobs();
          else window.alert(res.data.error || "재시도 실패");
        });
      });
    });
  }

  function loadJobs() {
    var status = el("jobs-status-filter").value;
    var url = "/api/admin/jobs?limit=100";
    if (status) url += "&status=" + encodeURIComponent(status);
    Api.request("GET", url).then(function (res) {
      if (res.status === 401) { window.location.href = "/login"; return; }
      if (res.status === 403) { el("jobs-list").innerHTML = '<div class="empty">관리자 권한이 필요합니다.</div>'; return; }
      if (res.ok) renderJobs(res.data);
      else el("jobs-list").innerHTML = '<div class="empty">' + esc(res.data.error || "조회 실패") + '</div>';
    });
  }

  /* ------------------------- Logs ------------------------- */
  function renderLogs(data) {
    var box = el("logs-list");
    el("logs-count").textContent = data.total + "개 (표시 " + data.count + ")";
    if (!data.logs.length) { box.innerHTML = '<div class="empty">로그가 없습니다.</div>'; return; }
    box.innerHTML = data.logs.map(function (l) {
      return '<div class="admin-row">' +
        '<div class="info">' +
        '<div><span class="log-level ' + esc(l.level) + '">' + esc(l.level) + '</span> <span class="muted">' + esc(l.scope) + '</span> · ' + esc(l.created_at || "—") + '</div>' +
        '<div>' + esc(l.message) + '</div>' +
        (l.actor_email ? '<div class="meta">by ' + esc(l.actor_email) + '</div>' : '') +
        '</div></div>';
    }).join("");
  }

  function loadLogs() {
    var level = el("logs-level-filter").value;
    var url = "/api/admin/logs?limit=100";
    if (level) url += "&level=" + encodeURIComponent(level);
    Api.request("GET", url).then(function (res) {
      if (res.status === 401) { window.location.href = "/login"; return; }
      if (res.status === 403) { el("logs-list").innerHTML = '<div class="empty">관리자 권한이 필요합니다.</div>'; return; }
      if (res.ok) renderLogs(res.data);
      else el("logs-list").innerHTML = '<div class="empty">' + esc(res.data.error || "조회 실패") + '</div>';
    });
  }

  /* ------------------------- System Settings ------------------------- */
  var editingSysKey = null;

  function renderSystemSettings(rows) {
    var box = el("sys-settings-list");
    el("sys-settings-count").textContent = rows.length + "개";
    if (!rows.length) { box.innerHTML = '<div class="empty">설정이 없습니다.</div>'; return; }
    box.innerHTML = rows.map(function (s) {
      return '<div class="admin-row" data-key="' + esc(s.key) + '">' +
        '<div class="info">' +
        '<strong><code>' + esc(s.key) + '</code></strong>' +
        '<div class="json-view">' + esc(typeof s.value === "string" ? s.value : JSON.stringify(s.value)) + '</div>' +
        (s.description ? '<div class="meta">' + esc(s.description) + '</div>' : '') +
        '</div>' +
        '<div class="actions">' +
        '<button class="btn btn-outline btn-sm s-edit">편집</button>' +
        '<button class="btn btn-danger btn-sm s-del">삭제</button>' +
        '</div></div>';
    }).join("");
    box.querySelectorAll(".admin-row").forEach(function (row) {
      var key = row.getAttribute("data-key");
      var s = rows.find(function (x) { return x.key === key; });
      row.querySelector(".s-edit").addEventListener("click", function () { openSysSettingForm(s); });
      row.querySelector(".s-del").addEventListener("click", function () {
        if (!window.confirm("설정 '" + key + "'을 삭제하시겠습니까?")) return;
        Api.request("DELETE", "/api/admin/system-settings/" + encodeURIComponent(key)).then(function (res) {
          if (res.ok) loadSystemSettings();
          else window.alert(res.data.error || "삭제 실패");
        });
      });
    });
  }

  function openSysSettingForm(s) {
    editingSysKey = s ? s.key : null;
    el("sys-setting-form").hidden = false;
    el("sys-key").value = s ? s.key : "";
    el("sys-desc").value = s ? s.description || "" : "";
    el("sys-value").value = s ? (typeof s.value === "string" ? s.value : JSON.stringify(s.value)) : "";
    showMsg("sys-msg", "");
    el("sys-key").focus();
  }

  function loadSystemSettings() {
    Api.request("GET", "/api/admin/system-settings").then(function (res) {
      if (res.status === 401) { window.location.href = "/login"; return; }
      if (res.status === 403) { el("sys-settings-list").innerHTML = '<div class="empty">관리자 권한이 필요합니다.</div>'; return; }
      if (res.ok) renderSystemSettings(res.data.settings || []);
      else el("sys-settings-list").innerHTML = '<div class="empty">' + esc(res.data.error || "조회 실패") + '</div>';
    });
  }

  function initSysSettingForm() {
    function parseValue(raw) {
      if (raw === "") return "";
      try {
        var v = JSON.parse(raw);
        if (typeof v === "object" && v !== null) return v;
        return v;
      } catch (e) {
        return raw;
      }
    }
    el("sys-setting-new").addEventListener("click", function () { openSysSettingForm(null); });
    el("sys-setting-cancel").addEventListener("click", function () { el("sys-setting-form").hidden = true; });
    el("sys-setting-form").addEventListener("submit", function (ev) {
      ev.preventDefault();
      var key = el("sys-key").value.trim();
      if (!key) { showMsg("sys-msg", "key를 입력하세요."); return; }
      var body = {
        value: parseValue(el("sys-value").value),
        description: el("sys-desc").value.trim(),
      };
      var req = editingSysKey
        ? Api.request("PUT", "/api/admin/system-settings/" + encodeURIComponent(key), body)
        : Api.request("POST", "/api/admin/system-settings", { key: key, value: body.value, description: body.description });
      req.then(function (res) {
        if (res.ok) { el("sys-setting-form").hidden = true; loadSystemSettings(); }
        else showMsg("sys-msg", res.data.error || "저장 실패");
      });
    });
  }

  /* ------------------------- Boot ------------------------- */
  document.addEventListener("DOMContentLoaded", function () {
    if (!Api.requireLogin()) return;

    // Verify admin role via profile; redirect non-admins.
    Api.request("GET", "/api/auth/profile").then(function (res) {
      if (!res.ok) { window.location.href = "/login"; return; }
      if (res.data.role !== "ADMIN") {
        el("admin-tabs").innerHTML = '<div class="empty">관리자 권한이 필요합니다.</div>';
        document.querySelectorAll(".tab-panel").forEach(function (p) { p.hidden = true; });
        el("panel-users").hidden = false;
        el("panel-users").querySelector(".list-head").innerHTML = '<h2>관리자 권한이 필요합니다.</h2>';
        return;
      }
      initTabs();
      initModelForm();
      initPromptForm();
      initSysSettingForm();

      el("admin-genre-new").addEventListener("click", function () { genreForm(null); });
      el("jobs-status-filter").addEventListener("change", loadJobs);
      el("logs-level-filter").addEventListener("change", loadLogs);
      el("admin-refresh").addEventListener("click", function () { loadUsers(); });

      // Load the active tab's data.
      if (el("panel-users").classList.contains("active")) loadUsers();
    });
  });
})();
