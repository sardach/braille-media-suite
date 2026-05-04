(() => {
  const STORAGE_KEY = "braille_media_web_settings_v1";
  const PROFILE_KEY = "braille_media_web_profiles_v1";

  const els = {
    fileInput: document.getElementById("fileInput"),
    subtitleInput: document.getElementById("subtitleInput"),
    widthInput: document.getElementById("widthInput"),
    fontSizeInput: document.getElementById("fontSizeInput"),
    thresholdInput: document.getElementById("thresholdInput"),
    fpsInput: document.getElementById("fpsInput"),
    invertCheck: document.getElementById("invertCheck"),
    loopCheck: document.getElementById("loopCheck"),
    autoplayCheck: document.getElementById("autoplayCheck"),
    videoMuteCheck: document.getElementById("videoMuteCheck"),
    videoVolumeInput: document.getElementById("videoVolumeInput"),
    ttsEnableCheck: document.getElementById("ttsEnableCheck"),
    ttsSubtitleCheck: document.getElementById("ttsSubtitleCheck"),
    ttsStatusCheck: document.getElementById("ttsStatusCheck"),
    voiceSelect: document.getElementById("voiceSelect"),
    ttsRateInput: document.getElementById("ttsRateInput"),
    ttsPitchInput: document.getElementById("ttsPitchInput"),
    ttsVolumeInput: document.getElementById("ttsVolumeInput"),
    autoHdBtn: document.getElementById("autoHdBtn"),
    renderBtn: document.getElementById("renderBtn"),
    playBtn: document.getElementById("playBtn"),
    pauseBtn: document.getElementById("pauseBtn"),
    speakNowBtn: document.getElementById("speakNowBtn"),
    copyBtn: document.getElementById("copyBtn"),
    downloadTxtBtn: document.getElementById("downloadTxtBtn"),
    capturePngBtn: document.getElementById("capturePngBtn"),
    profileSelect: document.getElementById("profileSelect"),
    profileNameInput: document.getElementById("profileNameInput"),
    saveProfileBtn: document.getElementById("saveProfileBtn"),
    deleteProfileBtn: document.getElementById("deleteProfileBtn"),
    statusText: document.getElementById("statusText"),
    subtitleStatus: document.getElementById("subtitleStatus"),
    viewerWrap: document.getElementById("viewerWrap"),
    output: document.getElementById("output"),
    subtitleOverlay: document.getElementById("subtitleOverlay"),
    videoEl: document.getElementById("videoEl"),
    canvas: document.getElementById("workCanvas"),
  };

  const state = {
    sourceUrl: "",
    sourceKind: "none",
    image: null,
    playing: false,
    raf: 0,
    lastTick: 0,
    cues: [],
    lastCueText: "",
    voices: [],
    profiles: {},
  };

  const ctx = els.canvas.getContext("2d", { willReadFrequently: true });

  function clamp(v, min, max) {
    return Math.max(min, Math.min(max, v));
  }

  function setStatus(msg, speak = false) {
    els.statusText.textContent = msg;
    if (speak && els.ttsStatusCheck.checked) {
      speakText(msg);
    }
  }

  function setSubtitle(text, active = false) {
    els.subtitleOverlay.textContent = text || "";
    els.subtitleOverlay.classList.toggle("active", !!active);
  }

  function currentSettings() {
    return {
      width: clamp(parseInt(els.widthInput.value || "220", 10), 20, 800),
      fontSize: clamp(parseInt(els.fontSizeInput.value || "14", 10), 10, 32),
      threshold: clamp(parseInt(els.thresholdInput.value || "150", 10), 0, 255),
      fps: clamp(parseInt(els.fpsInput.value || "24", 10), 1, 60),
      invert: !!els.invertCheck.checked,
      loop: !!els.loopCheck.checked,
      autoplay: !!els.autoplayCheck.checked,
      videoMuted: !!els.videoMuteCheck.checked,
      videoVolume: clamp(parseFloat(els.videoVolumeInput.value || "1"), 0, 1),
      ttsEnabled: !!els.ttsEnableCheck.checked,
      ttsSubtitle: !!els.ttsSubtitleCheck.checked,
      ttsStatus: !!els.ttsStatusCheck.checked,
      ttsVoice: els.voiceSelect.value || "",
      ttsRate: clamp(parseFloat(els.ttsRateInput.value || "1"), 0.5, 2),
      ttsPitch: clamp(parseFloat(els.ttsPitchInput.value || "1"), 0, 2),
      ttsVolume: clamp(parseFloat(els.ttsVolumeInput.value || "1"), 0, 1),
    };
  }

  function applySettings(s) {
    if (!s) return;
    if (Number.isFinite(s.width)) els.widthInput.value = s.width;
    if (Number.isFinite(s.fontSize)) els.fontSizeInput.value = s.fontSize;
    if (Number.isFinite(s.threshold)) els.thresholdInput.value = s.threshold;
    if (Number.isFinite(s.fps)) els.fpsInput.value = s.fps;
    els.invertCheck.checked = !!s.invert;
    els.loopCheck.checked = !!s.loop;
    els.autoplayCheck.checked = !!s.autoplay;
    els.videoMuteCheck.checked = !!s.videoMuted;
    if (Number.isFinite(s.videoVolume)) els.videoVolumeInput.value = s.videoVolume;
    els.ttsEnableCheck.checked = !!s.ttsEnabled;
    els.ttsSubtitleCheck.checked = !!s.ttsSubtitle;
    els.ttsStatusCheck.checked = !!s.ttsStatus;
    if (Number.isFinite(s.ttsRate)) els.ttsRateInput.value = s.ttsRate;
    if (Number.isFinite(s.ttsPitch)) els.ttsPitchInput.value = s.ttsPitch;
    if (Number.isFinite(s.ttsVolume)) els.ttsVolumeInput.value = s.ttsVolume;
    applyFontSize();
  }

  function applyFontSize() {
    const s = currentSettings();
    els.output.style.fontSize = `${s.fontSize}px`;
    els.output.style.lineHeight = "1.05";
  }

  function loadSavedSettings() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      applySettings(JSON.parse(raw));
    } catch (_) {}
  }

  function persistSettings() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(currentSettings()));
    } catch (_) {}
  }

  function loadProfiles() {
    try {
      const raw = localStorage.getItem(PROFILE_KEY);
      state.profiles = raw ? JSON.parse(raw) : {};
    } catch (_) {
      state.profiles = {};
    }
    if (!state.profiles.default) {
      state.profiles.default = currentSettings();
    }
    renderProfiles();
  }

  function saveProfiles() {
    localStorage.setItem(PROFILE_KEY, JSON.stringify(state.profiles));
  }

  function renderProfiles() {
    const current = els.profileSelect.value;
    els.profileSelect.innerHTML = "";
    Object.keys(state.profiles)
      .sort()
      .forEach((name) => {
        const opt = document.createElement("option");
        opt.value = name;
        opt.textContent = name;
        els.profileSelect.appendChild(opt);
      });
    if (current && state.profiles[current]) {
      els.profileSelect.value = current;
    } else {
      els.profileSelect.value = "default";
    }
  }

  function saveCurrentAsProfile(name) {
    if (!name) return;
    state.profiles[name] = currentSettings();
    saveProfiles();
    renderProfiles();
    els.profileSelect.value = name;
    setStatus(`Perfil guardado: ${name}`, true);
  }

  function loadProfile(name) {
    const p = state.profiles[name];
    if (!p) return;
    applySettings(p);
    persistSettings();
    applyVideoAudioSettings();
    rerenderCurrent();
    setStatus(`Perfil cargado: ${name}`, true);
  }

  function removeProfile(name) {
    if (!name || name === "default") {
      setStatus("No puedes eliminar el perfil default", true);
      return;
    }
    delete state.profiles[name];
    saveProfiles();
    renderProfiles();
    loadProfile("default");
  }

  function calcTargetSize(srcW, srcH, brailleCols) {
    const pxW = Math.max(2, brailleCols * 2);
    let pxH = Math.round((srcH / Math.max(1, srcW)) * pxW * 0.5);
    pxH = Math.max(4, pxH);
    pxH -= pxH % 4;
    if (pxH < 4) pxH = 4;
    return { pxW, pxH };
  }

  function drawSourceToCanvas(source, settings) {
    const srcW = source.videoWidth || source.naturalWidth || source.width;
    const srcH = source.videoHeight || source.naturalHeight || source.height;
    if (!srcW || !srcH) return false;

    const { pxW, pxH } = calcTargetSize(srcW, srcH, settings.width);
    els.canvas.width = pxW;
    els.canvas.height = pxH;
    ctx.drawImage(source, 0, 0, pxW, pxH);
    return true;
  }

  function canvasToBraille(settings) {
    const img = ctx.getImageData(0, 0, els.canvas.width, els.canvas.height).data;
    const w = els.canvas.width;
    const h = els.canvas.height;
    const lines = [];

    const on = (x, y) => {
      const i = (y * w + x) * 4;
      const r = img[i + 0];
      const g = img[i + 1];
      const b = img[i + 2];
      const lum = 0.2126 * r + 0.7152 * g + 0.0722 * b;
      const dark = lum < settings.threshold;
      return settings.invert ? !dark : dark;
    };

    for (let y = 0; y < h; y += 4) {
      let line = "";
      for (let x = 0; x < w; x += 2) {
        let bits = 0;
        if (on(x, y)) bits |= 0x01;
        if (on(x, y + 1)) bits |= 0x02;
        if (on(x, y + 2)) bits |= 0x04;
        if (on(x + 1, y)) bits |= 0x08;
        if (on(x + 1, y + 1)) bits |= 0x10;
        if (on(x + 1, y + 2)) bits |= 0x20;
        if (on(x, y + 3)) bits |= 0x40;
        if (on(x + 1, y + 3)) bits |= 0x80;
        line += bits ? String.fromCharCode(0x2800 + bits) : " ";
      }
      lines.push(line.replace(/\s+$/u, ""));
    }

    return lines.join("\n");
  }

  function renderFrameFrom(source, statusLabel) {
    const settings = currentSettings();
    applyFontSize();
    if (!drawSourceToCanvas(source, settings)) {
      return;
    }
    els.output.textContent = canvasToBraille(settings);
    if (statusLabel) {
      setStatus(statusLabel, false);
    }
  }

  function speakText(text) {
    const s = currentSettings();
    if (!s.ttsEnabled || !window.speechSynthesis || !text) {
      return;
    }
    const u = new SpeechSynthesisUtterance(text);
    u.rate = s.ttsRate;
    u.pitch = s.ttsPitch;
    u.volume = s.ttsVolume;
    if (s.ttsVoice) {
      const v = state.voices.find((x) => x.voiceURI === s.ttsVoice);
      if (v) u.voice = v;
    }
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(u);
  }

  function applyVideoAudioSettings() {
    const s = currentSettings();
    els.videoEl.muted = s.videoMuted;
    els.videoEl.volume = s.videoVolume;
    els.videoEl.loop = s.loop;
  }

  function cueAt(timeSec) {
    for (const cue of state.cues) {
      if (cue.start <= timeSec && timeSec <= cue.end) return cue;
    }
    return null;
  }

  function updateSubtitleTrack() {
    if (state.sourceKind !== "video" || !state.cues.length) {
      setSubtitle("", false);
      return;
    }
    const t = els.videoEl.currentTime || 0;
    const cue = cueAt(t);
    if (!cue) {
      setSubtitle("", false);
      return;
    }
    setSubtitle(cue.text, true);

    const s = currentSettings();
    if (s.ttsEnabled && s.ttsSubtitle && cue.text !== state.lastCueText) {
      state.lastCueText = cue.text;
      speakText(cue.text);
    }
  }

  function stopLoop() {
    state.playing = false;
    if (state.raf) {
      cancelAnimationFrame(state.raf);
      state.raf = 0;
    }
  }

  function loop(ts) {
    if (!state.playing || state.sourceKind !== "video") return;
    const frameMs = 1000 / currentSettings().fps;
    if (!state.lastTick || ts - state.lastTick >= frameMs) {
      state.lastTick = ts;
      renderFrameFrom(els.videoEl, "Video reproduciendo");
      updateSubtitleTrack();
    }
    state.raf = requestAnimationFrame(loop);
  }

  async function playVideo() {
    if (state.sourceKind !== "video") {
      setStatus("Carga un video primero", true);
      return;
    }
    applyVideoAudioSettings();
    try {
      await els.videoEl.play();
    } catch (_) {
      setStatus("No se pudo iniciar reproducción (interacción requerida)", true);
      return;
    }
    stopLoop();
    state.playing = true;
    state.lastTick = 0;
    state.raf = requestAnimationFrame(loop);
    setStatus(`Video en reproducción @${currentSettings().fps} FPS`, true);
  }

  function pauseVideo() {
    stopLoop();
    if (state.sourceKind === "video") {
      els.videoEl.pause();
      setStatus("Video pausado", true);
    }
  }

  function releaseCurrentSource() {
    pauseVideo();
    state.image = null;
    state.sourceKind = "none";
    state.lastCueText = "";
    if (state.sourceUrl) {
      URL.revokeObjectURL(state.sourceUrl);
      state.sourceUrl = "";
    }
    els.videoEl.removeAttribute("src");
    els.videoEl.load();
  }

  function readTextFile(file) {
    return new Promise((resolve, reject) => {
      const fr = new FileReader();
      fr.onload = () => resolve(String(fr.result || ""));
      fr.onerror = () => reject(fr.error || new Error("read failed"));
      fr.readAsText(file, "utf-8");
    });
  }

  function parseTimeToken(tok) {
    const t = tok.trim();
    let m = t.match(/^(\d{2}):(\d{2}):(\d{2}),(\d{3})$/);
    if (m) return Number(m[1]) * 3600 + Number(m[2]) * 60 + Number(m[3]) + Number(m[4]) / 1000;
    m = t.match(/^(?:(\d{2}):)?(\d{2}):(\d{2})\.(\d{3})$/);
    if (m) return Number(m[1] || 0) * 3600 + Number(m[2]) * 60 + Number(m[3]) + Number(m[4]) / 1000;
    return NaN;
  }

  function parseSubtitleText(raw) {
    const text = raw.replace(/\r\n/g, "\n");
    const lines = text.startsWith("WEBVTT") ? text.split("\n").slice(1).join("\n") : text;
    const chunks = lines.split("\n\n").map((s) => s.trim()).filter(Boolean);
    const cues = [];

    for (const ch of chunks) {
      const row = ch.split("\n");
      if (!row.length) continue;

      let idx = 0;
      if (!row[idx].includes("-->") && row.length > 1) idx = 1;
      if (!row[idx] || !row[idx].includes("-->")) continue;

      const [a, b] = row[idx].split("-->").map((s) => s.trim());
      const start = parseTimeToken(a.split(/\s+/)[0]);
      const end = parseTimeToken(b.split(/\s+/)[0]);
      if (!Number.isFinite(start) || !Number.isFinite(end)) continue;

      const body = row.slice(idx + 1).join("\n").trim();
      if (!body) continue;
      cues.push({ start, end, text: body });
    }

    cues.sort((x, y) => x.start - y.start);
    return cues;
  }

  async function loadSubtitleFile(file) {
    try {
      const raw = await readTextFile(file);
      state.cues = parseSubtitleText(raw);
      els.subtitleStatus.textContent = `${file.name} (${state.cues.length} cues)`;
      setStatus("Subtítulos cargados", true);
    } catch (_) {
      state.cues = [];
      els.subtitleStatus.textContent = "Error al cargar subtítulos";
      setStatus("Error leyendo subtítulos", true);
    }
  }

  function handleMediaFile(file) {
    if (!file) return;

    if (file.type.startsWith("image/")) {
      const url = URL.createObjectURL(file);
      const img = new Image();
      img.onload = () => {
        releaseCurrentSource();
        state.sourceUrl = url;
        state.image = img;
        state.sourceKind = "image";
        renderFrameFrom(img, `Imagen cargada: ${file.name}`);
      };
      img.onerror = () => {
        URL.revokeObjectURL(url);
        setStatus("No se pudo cargar imagen", true);
      };
      img.src = url;
      return;
    }

    if (file.type.startsWith("video/")) {
      const url = URL.createObjectURL(file);
      releaseCurrentSource();
      state.sourceUrl = url;
      state.sourceKind = "video";
      els.videoEl.src = url;

      els.videoEl.onloadeddata = async () => {
        applyVideoAudioSettings();
        renderFrameFrom(els.videoEl, `Video cargado: ${file.name}`);
        if (currentSettings().autoplay) {
          await playVideo();
        }
      };

      els.videoEl.onerror = () => {
        setStatus("No se pudo cargar video", true);
      };

      els.videoEl.load();
      return;
    }

    setStatus("Formato no soportado", true);
  }

  function rerenderCurrent() {
    persistSettings();
    applyFontSize();
    if (state.sourceKind === "image" && state.image) {
      renderFrameFrom(state.image, "Frame de imagen renderizado");
    } else if (state.sourceKind === "video") {
      renderFrameFrom(els.videoEl, "Frame de video renderizado");
      updateSubtitleTrack();
    }
  }

  function downloadTextFile(filename, content) {
    const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  }

  function renderOutputToCanvas() {
    const text = els.output.textContent || "";
    if (!text) return null;

    const lines = text.split("\n");
    const s = currentSettings();
    const fontSize = s.fontSize;
    const lineHeight = Math.max(12, Math.round(fontSize * 1.1));
    const charW = Math.max(6, Math.round(fontSize * 0.62));
    const pad = 10;

    const w = Math.max(...lines.map((l) => l.length), 1) * charW + pad * 2;
    const h = Math.max(lines.length, 1) * lineHeight + pad * 2;

    const out = document.createElement("canvas");
    out.width = w;
    out.height = h;
    const c = out.getContext("2d");
    c.fillStyle = els.invertCheck.checked ? "#000" : "#fff";
    c.fillRect(0, 0, w, h);
    c.fillStyle = els.invertCheck.checked ? "#fff" : "#000";
    c.font = `${fontSize}px "Iosevka Term", "Cascadia Mono", monospace`;

    let y = pad + lineHeight - 3;
    for (const line of lines) {
      c.fillText(line, pad, y);
      y += lineHeight;
    }
    return out;
  }

  function capturePng() {
    const c = renderOutputToCanvas();
    if (!c) {
      setStatus("No hay salida para capturar", true);
      return;
    }
    c.toBlob((blob) => {
      if (!blob) return;
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `braille_capture_${Date.now()}.png`;
      a.click();
      URL.revokeObjectURL(url);
      setStatus("PNG capturado", true);
    }, "image/png");
  }

  function copyOutput() {
    const text = els.output.textContent || "";
    if (!text) {
      setStatus("No hay salida para copiar", true);
      return;
    }
    navigator.clipboard.writeText(text).then(
      () => setStatus("Braille copiado al portapapeles", true),
      () => setStatus("No se pudo copiar", true)
    );
  }

  function saveOutputTxt() {
    const text = els.output.textContent || "";
    if (!text) {
      setStatus("No hay salida para guardar", true);
      return;
    }
    downloadTextFile(`braille_output_${Date.now()}.txt`, text + "\n");
    setStatus("TXT guardado", true);
  }

  function autoHd() {
    const wrapW = Math.max(320, els.viewerWrap.clientWidth || 0);
    const fs = clamp(parseInt(els.fontSizeInput.value || "14", 10), 10, 32);
    const charW = Math.max(6, Math.round(fs * 0.62));
    const suggested = clamp(Math.floor((wrapW - 24) / charW), 40, 800);
    els.widthInput.value = suggested;
    persistSettings();
    rerenderCurrent();
    setStatus(`Resolución ajustada a ${suggested} celdas`, true);
  }

  function initVoices() {
    const update = () => {
      state.voices = window.speechSynthesis ? window.speechSynthesis.getVoices() : [];
      const prev = els.voiceSelect.value;
      els.voiceSelect.innerHTML = "";
      const none = document.createElement("option");
      none.value = "";
      none.textContent = "Voz por defecto";
      els.voiceSelect.appendChild(none);

      state.voices.forEach((v) => {
        const opt = document.createElement("option");
        opt.value = v.voiceURI;
        opt.textContent = `${v.name} (${v.lang})`;
        els.voiceSelect.appendChild(opt);
      });

      if (prev) {
        els.voiceSelect.value = prev;
      }
    };

    update();
    if (window.speechSynthesis) {
      window.speechSynthesis.onvoiceschanged = update;
    }
  }

  function bind() {
    els.fileInput.addEventListener("change", () => {
      const f = els.fileInput.files && els.fileInput.files[0];
      handleMediaFile(f);
    });

    els.subtitleInput.addEventListener("change", () => {
      const f = els.subtitleInput.files && els.subtitleInput.files[0];
      if (f) loadSubtitleFile(f);
    });

    [
      els.widthInput,
      els.fontSizeInput,
      els.thresholdInput,
      els.invertCheck,
      els.fpsInput,
      els.loopCheck,
      els.autoplayCheck,
      els.videoMuteCheck,
      els.videoVolumeInput,
      els.ttsEnableCheck,
      els.ttsSubtitleCheck,
      els.ttsStatusCheck,
      els.voiceSelect,
      els.ttsRateInput,
      els.ttsPitchInput,
      els.ttsVolumeInput,
    ].forEach((el) => {
      el.addEventListener("change", () => {
        persistSettings();
        applyVideoAudioSettings();
        if (el !== els.fpsInput) rerenderCurrent();
      });
    });

    els.renderBtn.addEventListener("click", rerenderCurrent);
    els.autoHdBtn.addEventListener("click", autoHd);
    els.playBtn.addEventListener("click", playVideo);
    els.pauseBtn.addEventListener("click", pauseVideo);
    els.speakNowBtn.addEventListener("click", () => speakText("Braille Media listo"));

    els.copyBtn.addEventListener("click", copyOutput);
    els.downloadTxtBtn.addEventListener("click", saveOutputTxt);
    els.capturePngBtn.addEventListener("click", capturePng);

    els.saveProfileBtn.addEventListener("click", () => {
      const name = (els.profileNameInput.value || "").trim();
      if (!name) {
        setStatus("Escribe nombre de perfil", true);
        return;
      }
      saveCurrentAsProfile(name);
    });

    els.profileSelect.addEventListener("change", () => {
      loadProfile(els.profileSelect.value);
    });

    els.deleteProfileBtn.addEventListener("click", () => {
      removeProfile(els.profileSelect.value);
    });

    document.addEventListener("keydown", (e) => {
      if (e.target && ["INPUT", "SELECT", "TEXTAREA"].includes(e.target.tagName)) {
        return;
      }

      if (e.code === "Space") {
        e.preventDefault();
        if (state.playing) pauseVideo();
        else playVideo();
      } else if (e.key === "p" || e.key === "P") {
        capturePng();
      } else if ((e.key === "v" || e.key === "V") && els.subtitleOverlay.textContent) {
        speakText(els.subtitleOverlay.textContent);
      } else if ((e.key === "ArrowRight" || e.key === "ArrowLeft") && state.sourceKind === "video") {
        e.preventDefault();
        const delta = e.key === "ArrowRight" ? 5 : -5;
        els.videoEl.currentTime = Math.max(0, els.videoEl.currentTime + delta);
        rerenderCurrent();
      }
    });
  }

  function init() {
    loadSavedSettings();
    applyFontSize();
    initVoices();
    loadProfiles();
    applyVideoAudioSettings();
    bind();
  }

  init();
})();
