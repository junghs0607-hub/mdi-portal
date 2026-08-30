/* Projects page: create / list / edit / delete via /api/projects. */
(function () {
  "use strict";

  var DURATIONS = [30, 60, 90, 120];

  function el(id) {
    return document.getElementById(id);
  }

  function escapeHtml(str) {
    var div = document.createElement("div");
    div.textContent = str === null || str === undefined ? "" : String(str);
    return div.innerHTML;
  }

  function fmtStatus(status) {
    var map = { draft: "초안", processing: "처리 중", completed: "완료", failed: "실패" };
    return map[status] || status;
  }

  function fmtDate(iso) {
    if (!iso) return "-";
    try {
      return new Date(iso).toLocaleString("ko-KR", { dateStyle: "short", timeStyle: "short" });
    } catch (e) {
      return iso;
    }
  }

  /* --- Rendering the list --- */
  function renderList(projects) {
    var listEl = el("project-list");
    var countEl = el("project-count");
    if (countEl) countEl.textContent = projects.length + "개";

    if (!projects.length) {
      listEl.innerHTML = '<div class="empty">아직 프로젝트가 없습니다.</div>';
      return;
    }

    listEl.innerHTML = projects
      .map(function (p) {
        var badges = DURATIONS.indexOf(p.duration_seconds) !== -1 ? p.duration_seconds + "초" : p.duration_seconds;
        return (
          '<div class="project-row" data-id="' + p.id + '">' +
          '<div class="project-main">' +
          '<div class="project-title">' +
          "<span class=\"badge ok\">" + escapeHtml(p.genre) + "</span>" +
          "<strong>" + escapeHtml(p.topic) + "</strong>" +
          "</div>" +
          '<div class="project-meta">' +
          "<span>" + escapeHtml(badges) + "</span>" +
          "<span>스토리: " + escapeHtml(p.story_style) + "</span>" +
          "<span>영상: " + escapeHtml(p.video_style) + "</span>" +
          "<span>상태: " + escapeHtml(fmtStatus(p.status)) + "</span>" +
          "<span>" + fmtDate(p.updated_at) + "</span>" +
          "</div>" +
          "</div>" +
        '<div class="project-actions">' +
        '<button class="btn btn-outline btn-sm btn-scenes">Scene</button>' +
        '<button class="btn btn-outline btn-sm btn-script">스크립트</button>' +
        '<button class="btn btn-outline btn-sm btn-edit">편집</button>' +
        '<button class="btn btn-danger btn-sm btn-delete">삭제</button>' +
        "</div>" +
        "</div>"
        );
      })
      .join("");

    listEl.querySelectorAll(".btn-edit").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = Number(btn.closest(".project-row").getAttribute("data-id"));
        var p = projects.find(function (x) { return x.id === id; });
        openEditor(p);
      });
    });
    listEl.querySelectorAll(".btn-delete").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = Number(btn.closest(".project-row").getAttribute("data-id"));
        deleteProject(id, btn.closest(".project-row"));
      });
    });
    listEl.querySelectorAll(".btn-script").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = Number(btn.closest(".project-row").getAttribute("data-id"));
        openPipeline(id, projects.find(function (x) { return x.id === id; }));
      });
    });
    listEl.querySelectorAll(".btn-scenes").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = Number(btn.closest(".project-row").getAttribute("data-id"));
        openScenes(id, projects.find(function (x) { return x.id === id; }));
      });
    });
  }

  function loadProjects() {
    Api.request("GET", "/api/projects").then(function (res) {
      if (res.status === 401) {
        window.location.href = "/login";
        return;
      }
      if (res.ok) {
        renderList(res.data.projects || []);
      } else {
        el("project-msg").textContent = res.data.error || "조회에 실패했습니다.";
      }
    });
  }

  /* --- Editor: create & edit --- */
  var editingId = null;

  function readForm() {
    return {
      genre: el("genre").value,
      topic: el("topic").value.trim(),
      duration_seconds: Number(el("duration_seconds").value),
      story_style: el("story_style").value.trim(),
      video_style: el("video_style").value.trim(),
      aspect_ratio: el("aspect_ratio").value,
    };
  }

  function resetForm() {
    el("project-form").reset();
    editingId = null;
    el("editor-title").textContent = "새 프로젝트";
    el("form-submit").textContent = "생성";
    el("form-cancel").hidden = true;
    el("project-msg").textContent = "";
  }

  function openEditor(p) {
    editingId = p.id;
    el("editor-title").textContent = "프로젝트 편집 #" + p.id;
    el("form-submit").textContent = "저장";
    el("form-cancel").hidden = false;
    el("genre").value = p.genre;
    el("topic").value = p.topic;
    el("duration_seconds").value = String(p.duration_seconds);
    el("story_style").value = p.story_style;
    el("video_style").value = p.video_style;
    el("aspect_ratio").value = p.aspect_ratio || "9:16";
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function submitForm(ev) {
    ev.preventDefault();
    var body = readForm();
    if (!body.duration_seconds) {
      el("project-msg").textContent = "길이를 선택하세요.";
      return;
    }
    var req = editingId
      ? Api.request("PUT", "/api/projects/" + editingId, body)
      : Api.request("POST", "/api/projects", body);

    req.then(function (res) {
      if (res.ok) {
        resetForm();
        loadProjects();
      } else {
        el("project-msg").textContent = res.data.error || "저장에 실패했습니다.";
      }
    });
  }

  function deleteProject(id, rowEl) {
    if (!window.confirm("이 프로젝트를 삭제하시겠습니까?")) return;
    Api.request("DELETE", "/api/projects/" + id).then(function (res) {
      if (res.ok) {
        if (rowEl) rowEl.remove();
        loadProjects();
      } else {
        window.alert(res.data.error || "삭제에 실패했습니다.");
      }
    });
  }

  /* --- Pipeline: Story + Script --- */
  var BEATS = [
    { key: "hook", label: "후크" },
    { key: "question", label: "질문" },
    { key: "problem", label: "문제" },
    { key: "twist", label: "반전" },
    { key: "transformation", label: "변환" },
    { key: "reveal", label: "폭로" },
    { key: "conclusion", label: "결론" },
  ];
  var currentPipelineProject = null;

  function openPipeline(id, project) {
    currentPipelineProject = project || { id: id };
    el("pipeline-panel").hidden = false;
    el("pipeline-project").textContent =
      "#" + currentPipelineProject.id + " · " + (currentPipelineProject.topic || "") +
      " · " + (currentPipelineProject.genre || "") + " · " +
      (currentPipelineProject.duration_seconds || "?") + "초";
    el("pipeline-msg").textContent = "불러오는 중…";
    ["pipeline-story", "pipeline-transformation", "pipeline-script"].forEach(function (id) {
      el(id).hidden = true;
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
    loadPipeline();
  }

  function loadPipeline() {
    var id = currentPipelineProject.id;
    Api.request("GET", "/api/projects/" + id + "/pipeline").then(function (res) {
      if (res.ok) {
        el("pipeline-msg").textContent = "";
        renderPipeline(res.data);
      } else if (res.status === 404) {
        // Project not found or not owned.
        el("pipeline-msg").textContent = res.data.error || "프로젝트를 찾을 수 없습니다.";
      } else {
        el("pipeline-msg").textContent = res.data.error || "조회 실패";
      }
    });
  }

  function renderPipeline(data) {
    var story = data.story_blueprint;
    var tb = data.transformation_blueprint;
    var script = data.narration_script;

    if (story) {
      var beats = BEATS.map(function (b) {
        var val = story[b.key] || "";
        return '<div class="beat"><span class="beat-label">' + b.label + '</span>' +
          '<span class="beat-text">' + escapeHtml(val) + '</span></div>';
      }).join("");
      el("beats-list").innerHTML = beats;
      el("pipeline-story").hidden = false;
    }

    if (tb) {
      var tbHtml = '<p class="tb-content">' + escapeHtml(tb.content) + '</p>' +
        '<div class="tb-grid">' +
        '<div class="tb-cell"><strong>From</strong><span>' + escapeHtml(tb.from_state) + '</span></div>' +
        '<div class="tb-cell"><strong>To</strong><span>' + escapeHtml(tb.to_state) + '</span></div>' +
        '<div class="tb-cell"><strong>Turning Point</strong><span>' + escapeHtml(tb.turning_point) + '</span></div>' +
        '<div class="tb-cell"><strong>Visual Turn</strong><span>' + escapeHtml(tb.visual_turn) + '</span></div>' +
        '</div>';
      el("transformation-box").innerHTML = tbHtml;
      el("pipeline-transformation").hidden = false;
    }

    if (script) {
      el("script-box").textContent = script.content;
      el("script-meta").textContent =
        script.duration_seconds + "초 · ≈" + script.estimated_seconds + "초 (" +
        script.estimated_syllables + "/" + script.target_syllables + "음절) · " +
        (script.provider || "template");
      el("pipeline-script").hidden = false;
    }

    if (!story && !tb && !script) {
      el("pipeline-msg").textContent = "아직 생성된 콘텐츠가 없습니다. '대본 생성'을 눌러 파이프라인을 실행하세요.";
    }

    var provider = story && story.provider;
    var genBtn = el("pipeline-generate");
    genBtn.textContent = (story || tb || script) ? "다시 생성" : "대본 생성";
  }

  function generatePipeline() {
    var id = currentPipelineProject.id;
    var btn = el("pipeline-generate");
    btn.disabled = true;
    el("pipeline-msg").textContent = "생성 중… (Story → Transformation → Script)";
    Api.request("POST", "/api/projects/" + id + "/pipeline").then(function (res) {
      btn.disabled = false;
      if (res.ok) {
        el("pipeline-msg").textContent = "";
        renderPipeline(res.data);
        loadProjects();
      } else {
        el("pipeline-msg").textContent = res.data.error || "생성 실패";
      }
    });
  }

  function copyScript() {
    var text = el("script-box").textContent;
    if (!text) return;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        el("pipeline-msg").textContent = "대본을 복사했습니다.";
      });
    } else {
      var ta = document.createElement("textarea");
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
      el("pipeline-msg").textContent = "대본을 복사했습니다.";
    }
  }

  /* --- Scene + Prompt --- */
  var WORLD_KEYS = [
    { key: "character", label: "Character (인물)" },
    { key: "location", label: "Location (장소)" },
    { key: "object", label: "Object (사물)" },
    { key: "material", label: "Material (재질)" },
    { key: "color", label: "Color (색)" },
    { key: "lighting", label: "Lighting (조명)" },
    { key: "camera", label: "Camera (카메라)" },
    { key: "visual_style", label: "Visual Style (영상 스타일)" },
  ];
  var PROMPT_KEYS = [
    "subject", "environment", "action", "transformation", "motion",
    "camera", "lighting", "material", "final_state", "consistency",
  ];
  var currentSceneProject = null;

  function openScenes(id, project) {
    currentSceneProject = project || { id: id };
    el("scene-panel").hidden = false;
    el("scene-project").textContent =
      "#" + currentSceneProject.id + " · " + (currentSceneProject.topic || "") +
      " · " + (currentSceneProject.genre || "") + " · " +
      (currentSceneProject.duration_seconds || "?") + "초 · " +
      (currentSceneProject.aspect_ratio || "9:16");
    el("scene-msg").textContent = "불러오는 중…";
    el("scene-world").hidden = true;
    el("scene-list").innerHTML = "";
    stopJobPolling();
    currentJobId = null;
    el("job-progress").hidden = true;
    window.scrollTo({ top: 0, behavior: "smooth" });
    loadScenes();
    loadLatestJob();
    loadLocales();
  }

  function loadScenes() {
    var id = currentSceneProject.id;
    Api.request("GET", "/api/projects/" + id + "/scenes").then(function (res) {
      if (res.status === 401) { window.location.href = "/login"; return; }
      if (res.ok) {
        el("scene-msg").textContent = "";
        renderScenes(res.data);
      } else {
        el("scene-msg").textContent = res.data.error || "조회 실패";
      }
    });
  }

  function renderWorld(world) {
    var grid = el("world-grid");
    grid.innerHTML = WORLD_KEYS.map(function (w) {
      return '<div class="field">' +
        '<label>' + w.label + '</label>' +
        '<input type="text" class="world-input" data-key="' + w.key + '" value="' + escapeHtml(world[w.key] || "") + '" />' +
        '</div>';
    }).join("");
    el("scene-world").hidden = false;
    el("world-save").addEventListener("click", saveWorld);
  }

  function saveWorld() {
    var id = currentSceneProject.id;
    var body = {};
    document.querySelectorAll(".world-input").forEach(function (inp) {
      body[inp.getAttribute("data-key")] = inp.value.trim();
    });
    Api.request("PUT", "/api/projects/" + id + "/world", body).then(function (res) {
      if (res.ok) {
        el("scene-msg").textContent = "공통 설정이 저장되었습니다.";
        loadScenes();
      } else {
        el("scene-msg").textContent = res.data.error || "저장 실패";
      }
    });
  }

  function renderScenes(data) {
    if (data.world) renderWorld(data.world);
    loadTTSSettings();
    loadVideoSettings();
    loadComposition();

    var listEl = el("scene-list");
    if (!data.scenes || !data.scenes.length) {
      listEl.innerHTML = '<div class="empty">아직 Scene이 없습니다. ' +
        '<button class="btn btn-primary btn-sm" id="scene-gen-empty">Scene 생성</button></div>';
      var emptyBtn = document.getElementById("scene-gen-empty");
      if (emptyBtn) emptyBtn.addEventListener("click", generateScenes);
      return;
    }

    listEl.innerHTML = data.scenes.map(function (s) {
      var prompt = s.video_prompt || {};
      var promptRows = PROMPT_KEYS.map(function (k) {
        return '<div class="pr-row"><span class="pr-k">' + k + '</span>' +
          '<span class="pr-v">' + escapeHtml(prompt[k] || "") + '</span></div>';
      }).join("");
      return '<div class="scene-card">' +
        '<div class="scene-head">' +
        '<h3>Scene ' + s.scene_number + ' <span class="muted">' + s.duration_seconds + '초</span></h3>' +
        '<span class="badge ok">' + escapeHtml(s.purpose) + '</span>' +
        '</div>' +
        '<div class="scene-grid">' +
        '<div class="scene-col">' +
        '<div class="s-label">Narration</div><div class="s-body">' + escapeHtml(s.narration) + '</div>' +
        ttsBlock(s.tts, s.id) +
        videoBlock(s.video, s.id) +
        '<div class="s-label">Visual</div><div class="s-body">' + escapeHtml(s.visual) + '</div>' +
        '<div class="s-label">Transformation</div><div class="s-body">' + escapeHtml(s.transformation) + '</div>' +
        '</div>' +
        '<div class="scene-col prompt-col">' +
        '<div class="s-label">Video Prompt</div>' +
        '<div class="prompt-box">' + promptRows + '</div>' +
        '</div>' +
        '</div></div>';
    }).join("");

    var genBtn = el("scene-generate");
    if (genBtn) genBtn.textContent = "다시 생성";
  }

  function generateScenes() {
    var id = currentSceneProject.id;
    var btn = el("scene-generate");
    btn.disabled = true;
    el("scene-msg").textContent = "Scene 생성 중…";
    Api.request("POST", "/api/projects/" + id + "/scenes").then(function (res) {
      btn.disabled = false;
      if (res.ok) {
        el("scene-msg").textContent = res.data.message || "";
        renderScenes({ world: res.data.world, scenes: res.data.scenes });
        loadProjects();
      } else {
        el("scene-msg").textContent = res.data.error || "생성 실패";
      }
    });
  }

  /* --- TTS --- */
  function readTTSSettings() {
    return {
      provider: el("tts-provider").value,
      model: el("tts-model").value.trim(),
      voice: el("tts-voice").value.trim(),
      language: el("tts-language").value.trim() || "ko",
      speed: Number(el("tts-speed").value),
      pitch: Number(el("tts-pitch").value),
    };
  }

  function writeTTSSettings(s) {
    if (!s) return;
    el("tts-provider").value = s.provider || "local";
    el("tts-model").value = s.model || "";
    el("tts-voice").value = s.voice || "";
    el("tts-language").value = s.language || "ko";
    el("tts-speed").value = s.speed || 1.0;
    el("tts-pitch").value = s.pitch || 1.0;
  }

  function loadTTSSettings() {
    var id = currentSceneProject.id;
    Api.request("GET", "/api/projects/" + id + "/tts/settings").then(function (res) {
      if (res.ok) {
        writeTTSSettings(res.data.settings);
        el("tts-settings").hidden = false;
      }
    });
  }

  function saveTTSSettings() {
    var id = currentSceneProject.id;
    Api.request("PUT", "/api/projects/" + id + "/tts/settings", readTTSSettings()).then(function (res) {
      if (res.ok) el("scene-msg").textContent = "TTS 설정이 저장되었습니다.";
      else el("scene-msg").textContent = res.data.error || "저장 실패";
    });
  }

  function generateTTS() {
    var id = currentSceneProject.id;
    var btn = el("tts-generate");
    btn.disabled = true;
    el("scene-msg").textContent = "TTS 생성 중… (Scene별 오디오)";
    Api.request("POST", "/api/projects/" + id + "/tts", readTTSSettings()).then(function (res) {
      btn.disabled = false;
      if (res.ok) {
        el("scene-msg").textContent = res.data.message || "TTS 생성 완료";
        renderScenes({ world: null, scenes: res.data.scenes });
        loadTTSSettings();
      } else {
        el("scene-msg").textContent = res.data.error || "생성 실패";
      }
    });
  }

  function ttsBlock(tts, sceneId) {
    if (!tts) return "";
    var dur = tts.duration_seconds ? tts.duration_seconds.toFixed(2) + "s" : "0s";
    var audioCtrl = tts.has_audio
      ? '<audio controls src="/api/projects/' + currentSceneProject.id + '/scenes/' + sceneId + '/audio"></audio>'
      : "";
    return '<div class="tts-block">' +
      '<div class="s-label">TTS (' + escapeHtml(tts.provider) + ' · ' + escapeHtml(tts.voice || "-") + ' · ' + dur + ')</div>' +
      '<div class="tts-meta">' + escapeHtml(tts.language) + ' · speed ' + tts.speed + ' · pitch ' + tts.pitch + '</div>' +
      audioCtrl +
      '</div>';
  }

  /* --- Video (STEP 8) --- */
  function readVideoSettings() {
    return {
      provider: el("video-provider").value,
      model: el("video-model").value.trim(),
      api_url: el("video-api-url").value.trim(),
      api_key: el("video-api-key").value.trim(),
      resolution: el("video-resolution").value.trim() || "1920x1080",
      fps: Number(el("video-fps").value) || 30,
      aspect_ratio: el("video-aspect-ratio").value,
    };
  }

  function writeVideoSettings(s) {
    if (!s) return;
    el("video-provider").value = s.provider || "local";
    el("video-model").value = s.model || "";
    el("video-api-url").value = s.api_url || "";
    el("video-api-key").value = s.api_key || "";
    el("video-resolution").value = s.resolution || "1920x1080";
    el("video-fps").value = s.fps || 30;
    el("video-aspect-ratio").value = s.aspect_ratio || "9:16";
  }

  function loadVideoSettings() {
    var id = currentSceneProject.id;
    Api.request("GET", "/api/projects/" + id + "/video/settings").then(function (res) {
      if (res.ok) {
        writeVideoSettings(res.data.settings);
        el("video-settings").hidden = false;
      }
    });
  }

  function saveVideoSettings() {
    var id = currentSceneProject.id;
    Api.request("PUT", "/api/projects/" + id + "/video/settings", readVideoSettings()).then(function (res) {
      if (res.ok) el("scene-msg").textContent = "Video 설정이 저장되었습니다.";
      else el("scene-msg").textContent = res.data.error || "저장 실패";
    });
  }

  function generateVideos() {
    var id = currentSceneProject.id;
    var btn = el("video-generate");
    btn.disabled = true;
    el("scene-msg").textContent = "비디오 생성 중… (Scene Prompt → AI Video → 저장)";
    Api.request("POST", "/api/projects/" + id + "/video", readVideoSettings()).then(function (res) {
      btn.disabled = false;
      if (res.ok) {
        el("scene-msg").textContent = res.data.message || "비디오 생성 완료";
        renderScenes({ world: null, scenes: res.data.scenes });
        loadVideoSettings();
      } else {
        el("scene-msg").textContent = res.data.error || "생성 실패";
      }
    });
  }

  function videoBlock(vid, sceneId) {
    if (!vid) return "";
    var dur = vid.duration_seconds ? vid.duration_seconds.toFixed(2) + "s" : "0s";
    var src = "/api/projects/" + currentSceneProject.id + "/scenes/" + sceneId + "/file";
    var media;
    if (vid.video_format === "mp4" || vid.video_format === "webm") {
      media = '<video controls src="' + src + '"></video>';
    } else if (vid.has_video) {
      media = '<img src="' + src + '" alt="Scene ' + sceneId + ' video" />';
    } else {
      media = "";
    }
    return '<div class="video-block">' +
      '<div class="s-label">Video (' + escapeHtml(vid.provider) + ' · ' + escapeHtml(vid.resolution || "-") + ' · ' + dur + ')</div>' +
      '<div class="video-meta">' + escapeHtml(vid.aspect_ratio) + ' · ' + vid.fps + ' fps · ' + escapeHtml(vid.model || "-") + '</div>' +
      media +
      '</div>';
  }

  /* --- Composition (STEP 9 Remotion) --- */
  function loadComposition() {
    var id = currentSceneProject.id;
    el("composition-panel").hidden = false;
    Api.request("GET", "/api/projects/" + id + "/composition").then(function (res) {
      if (!res.ok) return;
      renderComposition(res.data);
    });
  }

  function renderComposition(data) {
    if (!data) return;
    var manifest = data.manifest || {};
    var status = data.status || "none";
    var meta = "상태: " + escapeHtml(status) +
      (manifest.durationSeconds ? " · 총 " + manifest.durationSeconds.toFixed(1) + "초 (" + manifest.durationInFrames + "프레임 @ " + manifest.fps + "fps)" : "") +
      (data.has_output ? " · <a class='btn btn-outline btn-sm' href='/api/projects/" + currentSceneProject.id + "/final' target=\"_blank\">최종 MP4</a>" : "");
    el("compose-meta").innerHTML = meta;

    var timelineEl = el("compose-timeline");
    if (manifest.scenes && manifest.scenes.length) {
      timelineEl.innerHTML = '<div class="s-label">타임라인 (Scene ↔ Audio 동기화)</div>' +
        '<div class="compose-tl">' +
        manifest.scenes.map(function (s) {
          var start = (s.from / manifest.fps).toFixed(2);
          return '<div class="compose-tl-row">' +
            '<strong>Scene ' + s.scene_number + '</strong>' +
            '<span>' + start + 's → ' + (start + s.durationSeconds).toFixed(2) + 's</span>' +
            '<span>오디오 ' + s.audioDurationSeconds.toFixed(2) + 's</span>' +
            '<span>자막 ' + (s.captions || []).length + '</span>' +
            '</div>';
        }).join("") +
        '</div>';
    } else {
      timelineEl.innerHTML = "";
    }

    var finalEl = el("compose-final");
    if (data.has_output) {
      finalEl.innerHTML = '<video controls src="/api/projects/' + currentSceneProject.id + '/final"></video>';
    } else {
      finalEl.innerHTML = "";
    }

    if (data.error) {
      el("compose-msg").textContent = data.error;
      el("compose-msg").className = "form-msg error";
    } else if (status === "failed") {
      el("compose-msg").textContent = data.error || "렌더링 실패";
      el("compose-msg").className = "form-msg error";
    } else {
      el("compose-msg").textContent = "";
      el("compose-msg").className = "form-msg";
    }
  }

  function buildComposition() {
    var id = currentSceneProject.id;
    var btn = el("compose-build");
    btn.disabled = true;
    el("compose-msg").textContent = "타임라인 생성 중…";
    Api.request("POST", "/api/projects/" + id + "/composition").then(function (res) {
      btn.disabled = false;
      if (res.ok) {
        el("compose-msg").textContent = res.data.message || "";
        renderComposition(res.data.render);
      } else {
        el("compose-msg").textContent = res.data.error || "생성 실패";
      }
    });
  }

  function renderMp4() {
    var id = currentSceneProject.id;
    var btn = el("compose-render");
    btn.disabled = true;
    el("compose-msg").textContent = "MP4 렌더링 중… (Remotion)";
    Api.request("POST", "/api/projects/" + id + "/render").then(function (res) {
      btn.disabled = false;
      if (res.ok) {
        el("compose-msg").textContent = res.data.message || "렌더링 완료";
        renderComposition(res.data.render);
      } else if (res.data && res.data.render) {
        renderComposition(res.data.render);
      } else {
        el("compose-msg").textContent = res.data.error || "렌더링 실패";
      }
    });
  }

  /* --- Whole pipeline Job (STEP 10) --- */
  var JOB_STAGES = ["ANALYZING", "SCRIPT", "PROMPT", "TTS", "VIDEO", "RENDERING"];
  var JOB_LABELS = {
    ANALYZING: "분석", SCRIPT: "대본", PROMPT: "프롬프트",
    TTS: "TTS", VIDEO: "비디오", RENDERING: "렌더",
  };
  var currentJobId = null;
  var jobPollTimer = null;

  function isTerminal(status) {
    return status === "COMPLETED" || status === "FAILED" || status === "CANCELLED";
  }

  function runJob() {
    var id = currentSceneProject.id;
    var btn = el("job-run");
    btn.disabled = true;
    el("job-msg").textContent = "Job 실행 중…";
    Api.request("POST", "/api/projects/" + id + "/jobs").then(function (res) {
      if (res.ok) {
        startJobPolling(res.data.job.id);
        renderJob(res.data.job);
      } else {
        btn.disabled = false;
        el("job-msg").textContent = res.data.error || "Job 실행 실패";
      }
    });
  }

  function startJobPolling(jobId) {
    currentJobId = jobId;
    if (jobPollTimer) clearInterval(jobPollTimer);
    jobPollTimer = setInterval(function () { pollJob(jobId); }, 1000);
  }

  function stopJobPolling() {
    if (jobPollTimer) { clearInterval(jobPollTimer); jobPollTimer = null; }
  }

  function pollJob(jobId) {
    if (!currentSceneProject) return;
    Api.request("GET", "/api/projects/" + currentSceneProject.id + "/jobs/" + jobId).then(function (res) {
      if (res.ok && res.data.job) {
        renderJob(res.data.job);
        if (isTerminal(res.data.job.status)) stopJobPolling();
      }
    });
  }

  function renderJob(job) {
    if (!job) return;
    var pct = job.progress || 0;
    var fill = el("job-progress-fill");
    if (fill) fill.style.width = pct + "%";
    var meta = el("job-progress-meta");
    if (meta) meta.textContent = (job.stage_label || job.status) + " · " + pct + "%" + (job.detail ? " · " + job.detail : "");
    el("job-progress").hidden = false;

    var order = JOB_STAGES.indexOf(job.stage);
    if (job.status === "COMPLETED") order = 99;
    el("job-stages").innerHTML = JOB_STAGES.map(function (s, i) {
      var cls = "job-stage";
      if (order > i) cls += " done";
      else if (order === i) cls += " active";
      return '<span class="' + cls + '">' + JOB_LABELS[s] + '</span>';
    }).join("");

    el("job-run").disabled = false;
    el("job-cancel").hidden = isTerminal(job.status);
    el("job-retry").hidden = !isTerminal(job.status);

    if (job.status === "COMPLETED") {
      el("job-msg").textContent = "전체 파이프라인이 완료되었습니다.";
      el("job-msg").className = "form-msg success";
      loadComposition();
      loadScenes();
    } else if (job.status === "FAILED") {
      el("job-msg").textContent = "실패: " + (job.error || "오류가 발생했습니다.");
      el("job-msg").className = "form-msg error";
    } else if (job.status === "CANCELLED") {
      el("job-msg").textContent = "취소되었습니다.";
      el("job-msg").className = "form-msg";
    } else {
      el("job-msg").textContent = "진행 중…";
      el("job-msg").className = "form-msg";
    }
  }

  function cancelJob() {
    if (!currentJobId || !currentSceneProject) return;
    Api.request("POST", "/api/projects/" + currentSceneProject.id + "/jobs/" + currentJobId + "/cancel").then(function (res) {
      if (res.ok && res.data.job) renderJob(res.data.job);
      else el("job-msg").textContent = res.data.error || "취소 실패";
    });
  }

  function retryJob() {
    if (!currentJobId || !currentSceneProject) return;
    Api.request("POST", "/api/projects/" + currentSceneProject.id + "/jobs/" + currentJobId + "/retry").then(function (res) {
      if (res.ok && res.data.job) {
        startJobPolling(res.data.job.id);
        renderJob(res.data.job);
      } else {
        el("job-msg").textContent = res.data.error || "재시도 실패";
      }
    });
  }

  function loadLatestJob() {
    var id = currentSceneProject.id;
    Api.request("GET", "/api/projects/" + id + "/jobs").then(function (res) {
      if (res.ok && res.data.jobs && res.data.jobs.length) {
        var job = res.data.jobs[0];
        currentJobId = job.id;
        renderJob(job);
        if (!isTerminal(job.status)) startJobPolling(job.id);
      }
    });
  }

  /* --- Languages / locale versions (STEP 12) --- */
  var LOCALE_TERMINAL = ["COMPLETED", "FAILED", "CANCELLED"];
  var localePollTimers = {};

  function localeOpacity(status) {
    if (status === "COMPLETED") return "";
    if (status === "FAILED" || status === "CANCELLED") return "err";
    return "warn";
  }

  function runLocale(code, reuseVideo) {
    var id = currentSceneProject.id;
    el("locale-msg").textContent = code + " 로케일 실행 중…";
    Api.request("POST", "/api/projects/" + id + "/locales", { language: code, reuse_video: reuseVideo }).then(function (res) {
      if (res.ok && res.data.locale) {
        startLocalePolling(code);
        loadLocales();
      } else {
        el("locale-msg").textContent = res.data.error || "로케일 실행 실패";
      }
    });
  }

  function startLocalePolling(code) {
    if (localePollTimers[code]) clearInterval(localePollTimers[code]);
    localePollTimers[code] = setInterval(function () {
      if (!currentSceneProject) { stopLocalePolling(code); return; }
      Api.request("GET", "/api/projects/" + currentSceneProject.id + "/locales/" + code).then(function (res) {
        if (res.ok && res.data.locale) {
          renderLocaleStatus(code, res.data.locale);
          if (LOCALE_TERMINAL.indexOf(res.data.locale.status) !== -1) stopLocalePolling(code);
        } else {
          stopLocalePolling(code);
        }
      });
    }, 2000);
  }

  function stopLocalePolling(code) {
    if (localePollTimers[code]) { clearInterval(localePollTimers[code]); delete localePollTimers[code]; }
  }

  function stopAllLocalePolling() {
    Object.keys(localePollTimers).forEach(function (code) {
      clearInterval(localePollTimers[code]);
      delete localePollTimers[code];
    });
  }

  function cancelLocale(code) {
    var id = currentSceneProject.id;
    Api.request("POST", "/api/projects/" + id + "/locales/" + code + "/cancel").then(function (res) {
      if (res.ok) loadLocales();
      else el("locale-msg").textContent = res.data.error || "취소 실패";
    });
  }

  function retryLocale(code) {
    var id = currentSceneProject.id;
    Api.request("POST", "/api/projects/" + id + "/locales/" + code + "/retry").then(function (res) {
      if (res.ok && res.data.locale) {
        startLocalePolling(code);
        loadLocales();
      } else {
        el("locale-msg").textContent = res.data.error || "재시도 실패";
      }
    });
  }

  function regenerateLocaleVideo(code) {
    var id = currentSceneProject.id;
    Api.request("POST", "/api/projects/" + id + "/locales/" + code + "/video").then(function (res) {
      if (res.ok && res.data.locale) {
        startLocalePolling(code);
        loadLocales();
      } else {
        el("locale-msg").textContent = res.data.error || "비디오 재생성 실패";
      }
    });
  }

  function renderLocaleStatus(code, loc) {
    var row = el("locale-row-" + code);
    if (!row) return;
    var statusEl = row.querySelector(".locale-status");
    if (statusEl) {
      statusEl.className = "status-pill " + localeOpacity(loc.status);
      statusEl.textContent = loc.status + (loc.progress != null ? " · " + loc.progress + "%" : "");
    }
    var detail = row.querySelector(".locale-detail");
    if (detail) detail.textContent = loc.detail || (loc.stage_label || loc.status);
  }

  function renderLocaleList(langs) {
    var box = el("locale-list");
    if (!langs.length) { box.innerHTML = '<div class="empty">지원 언어가 없습니다.</div>'; return; }
    box.innerHTML = langs.map(function (lang) {
      var loc = lang.locale;
      var status = loc ? loc.status : "—";
      var progress = loc && loc.progress != null ? " · " + loc.progress + "%" : "";
      var isEnabled = !!loc;
      var code = lang.code;

      var action = "";
      if (!isEnabled) {
        action = '<button class="btn btn-primary btn-sm l-run" data-code="' + code + '">생성</button>';
      } else if (LOCALE_TERMINAL.indexOf(status) !== -1) {
        if (status === "COMPLETED") {
          action =
            '<a class="btn btn-outline btn-sm" href="/api/projects/' + currentSceneProject.id + '/locales/' + code + '/final" target="_blank">MP4</a>' +
            '<a class="btn btn-outline btn-sm" href="/api/projects/' + currentSceneProject.id + '/locales/' + code + '/subtitle" target="_blank">자막</a>';
        } else {
          action = '<button class="btn btn-outline btn-sm l-retry" data-code="' + code + '">재시도</button>';
        }
        if (status === "FAILED" || status === "CANCELLED") {
          action += '<button class="btn btn-outline btn-sm l-regen" data-code="' + code + '">영상 재생성</button>';
        }
      } else {
        action = '<button class="btn btn-outline btn-sm l-cancel" data-code="' + code + '">취소</button>';
      }

      return '<div class="admin-row locale-row" id="locale-row-' + code + '">' +
        '<div class="info">' +
        '<strong>' + escapeHtml(lang.native_name || lang.name) +
        (lang.is_default ? ' <span class="status-pill ok">기본</span>' : "") + '</strong>' +
        '<div class="meta">' + escapeHtml(lang.name) + ' · ' + escapeHtml(lang.locale || "") + '</div>' +
        '<div class="meta locale-detail">' + escapeHtml((loc && loc.detail) || (loc && loc.stage_label) || "—") + '</div>' +
        '</div>' +
        '<div class="actions">' +
        '<span class="status-pill ' + localeOpacity(status) + ' locale-status">' + escapeHtml(status) + progress + '</span>' +
        action +
        '</div></div>';
    }).join("");

    box.querySelectorAll(".l-run").forEach(function (btn) {
      btn.addEventListener("click", function () { runLocale(btn.getAttribute("data-code"), true); });
    });
    box.querySelectorAll(".l-cancel").forEach(function (btn) {
      btn.addEventListener("click", function () { cancelLocale(btn.getAttribute("data-code")); });
    });
    box.querySelectorAll(".l-retry").forEach(function (btn) {
      btn.addEventListener("click", function () { retryLocale(btn.getAttribute("data-code")); });
    });
    box.querySelectorAll(".l-regen").forEach(function (btn) {
      btn.addEventListener("click", function () { regenerateLocaleVideo(btn.getAttribute("data-code")); });
    });
  }

  function loadLocales() {
    var id = currentSceneProject.id;
    Api.request("GET", "/api/projects/" + id + "/languages").then(function (res) {
      if (res.status === 401) { window.location.href = "/login"; return; }
      if (res.ok) renderLocaleList(res.data.languages || []);
      else el("locale-msg").textContent = res.data.error || "언어 조회 실패";
    });
  }

  /* --- Load genres into the dropdown from the API --- */
  function loadGenresIntoSelect() {
    Api.request("GET", "/api/genres").then(function (res) {
      if (!res.ok) return;
      var select = el("genre");
      var current = select.value;
      var options = (res.data.genres || []).map(function (g) {
        return '<option value="' + escapeHtml(g.name) + '">' + escapeHtml(g.name) + '</option>';
      }).join("");
      select.innerHTML = '<option value="">선택하세요</option>' + options;
      if (current) select.value = current;
    });
  }

  /* --- Boot --- */
  document.addEventListener("DOMContentLoaded", function () {
    if (!Api.requireLogin()) return;
    el("project-form").addEventListener("submit", submitForm);
    el("form-cancel").addEventListener("click", resetForm);
    el("pipeline-generate").addEventListener("click", generatePipeline);
    el("pipeline-close").addEventListener("click", function () {
      el("pipeline-panel").hidden = true;
    });
    el("script-copy").addEventListener("click", copyScript);
    el("scene-close").addEventListener("click", function () {
      el("scene-panel").hidden = true;
    });
    el("scene-generate").addEventListener("click", generateScenes);
    el("tts-save").addEventListener("click", saveTTSSettings);
    el("tts-generate").addEventListener("click", generateTTS);
    el("video-save").addEventListener("click", saveVideoSettings);
    el("video-generate").addEventListener("click", generateVideos);
    el("compose-build").addEventListener("click", buildComposition);
    el("compose-render").addEventListener("click", renderMp4);
    el("job-run").addEventListener("click", runJob);
    el("job-cancel").addEventListener("click", cancelJob);
    el("job-retry").addEventListener("click", retryJob);
    loadGenresIntoSelect();
    loadProjects();
  });
})();
