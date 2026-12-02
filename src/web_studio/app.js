"use strict";

(function () {
  const MAX_POINTS = 250; // 5 detik pada 50 Hz

  const SHORT_NAMES = {
    sos_wrist_twist: "Triple Wrist Twist",
    adl_idle: "Diam Santai",
    adl_walking: "Jalan Cepat",
    adl_typing: "Main HP",
    adl_eating: "Makan / Minum",
    adl_reaching: "Ambil Barang",
    adl_waving: "Melambai",
    adl_clapping: "Tepuk Tangan",
    adl_writing: "Gagang Pintu",
  };

  const state = {
    connectedStatus: "disconnected",
    mode: "wifi",
    wifiSsid: "",
    onEsp32Wifi: false,
    serialPort: "",
    serialPorts: [],
    host: "192.168.4.1",
    port: 5000,
    httpPort: 8765,
    lanIps: [],
    activities: [],
    subjectId: localStorage.getItem("sos_subject") || "S01",
    hand: localStorage.getItem("sos_hand") || "left",
    activeView: "all",
    chartPaused: false,
    lastSaveSeq: -1,
    lastCalPhase: "",
    prevCapturePhase: "",
    lastCountdownInt: -1,
    captureActive: false,
    activeActivity: "",
    perActivity: {},
    burstRemaining: 0,
    burstTotal: 0,
    burstTimer: null,
    pendingDeleteFilename: "",
    eventSource: null,
    audioCtx: null,
  };

  const ring = {
    count: 0,
    head: 0,
    ax: new Float32Array(MAX_POINTS),
    ay: new Float32Array(MAX_POINTS),
    az: new Float32Array(MAX_POINTS),
    gx: new Float32Array(MAX_POINTS),
    gy: new Float32Array(MAX_POINTS),
    gz: new Float32Array(MAX_POINTS),
    omega: new Float32Array(MAX_POINTS),
    dirty: false,
  };

  // Cache warna & ukuran canvas agar drawScope nol forced-reflow (anti-lag)
  const chartCache = {
    bg: "#141417",
    grid: "#2F2F35",
    fill: "rgba(201, 201, 210, 0.13)",
    muted: "#9A9AA6",
    colors: ["#F2F2F5", "#9A9AA6", "#FF847A"],
    accW: 0,
    accH: 0,
    gyroW: 0,
    gyroH: 0,
    omegaW: 0,
    omegaH: 0,
  };

  function refreshChartThemeCache() {
    const styles = getComputedStyle(document.documentElement);
    chartCache.bg = styles.getPropertyValue("--chart-bg").trim() || "#141417";
    chartCache.grid = styles.getPropertyValue("--chart-grid").trim() || "#2F2F35";
    chartCache.fill = styles.getPropertyValue("--chart-fill").trim() || "rgba(201, 201, 210, 0.13)";
    chartCache.muted = styles.getPropertyValue("--muted").trim() || "#9A9AA6";
    chartCache.colors = [
      styles.getPropertyValue("--chart-x").trim() || "#F2F2F5",
      styles.getPropertyValue("--chart-y").trim() || "#9A9AA6",
      styles.getPropertyValue("--chart-z").trim() || "#FF847A",
    ];
    ring.dirty = true;
  }

  function refreshCanvasSizes() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const rAcc = el.canvasAcc.getBoundingClientRect();
    if (rAcc.width >= 20 && rAcc.height >= 20) {
      chartCache.accW = rAcc.width;
      chartCache.accH = rAcc.height;
      el.canvasAcc.width = Math.round(rAcc.width * dpr);
      el.canvasAcc.height = Math.round(rAcc.height * dpr);
    }
    const rGyro = el.canvasGyro.getBoundingClientRect();
    if (rGyro.width >= 20 && rGyro.height >= 20) {
      chartCache.gyroW = rGyro.width;
      chartCache.gyroH = rGyro.height;
      el.canvasGyro.width = Math.round(rGyro.width * dpr);
      el.canvasGyro.height = Math.round(rGyro.height * dpr);
    }
    if (el.canvasOmega) {
      const rOmega = el.canvasOmega.getBoundingClientRect();
      if (rOmega.width >= 20 && rOmega.height >= 20) {
        chartCache.omegaW = rOmega.width;
        chartCache.omegaH = rOmega.height;
        el.canvasOmega.width = Math.round(rOmega.width * dpr);
        el.canvasOmega.height = Math.round(rOmega.height * dpr);
      }
    }
    ring.dirty = true;
  }

  const el = {
    connBadge: document.getElementById("conn-badge"),
    connBadgeText: document.getElementById("conn-badge-text"),
    hzReadout: document.getElementById("hz-readout"),
    gapReadout: document.getElementById("gap-readout"),
    btnNetworkInfo: document.getElementById("btn-network-info"),
    btnTheme: document.getElementById("btn-theme"),
    iconMoon: document.getElementById("icon-moon"),
    iconSun: document.getElementById("icon-sun"),

    railWifi: document.getElementById("rail-wifi"),
    railRecal: document.getElementById("rail-recal"),
    railNet: document.getElementById("rail-net"),
    railTheme: document.getElementById("rail-theme"),
    railIconMoon: document.getElementById("rail-icon-moon"),
    railIconSun: document.getElementById("rail-icon-sun"),

    heroSubjectAccent: document.getElementById("hero-subject-accent"),
    btnConnectWifi: document.getElementById("btn-connect-wifi"),
    btnConnectLabel: document.getElementById("btn-connect-label"),
    btnConnectUsb: document.getElementById("btn-connect-usb"),
    btnRecalibrate: document.getElementById("btn-recalibrate"),
    btnDisconnect: document.getElementById("btn-disconnect"),
    btnSimMode: document.getElementById("btn-sim-mode"),

    statusBanner: document.getElementById("status-banner"),
    bannerTitle: document.getElementById("banner-title"),
    bannerDesc: document.getElementById("banner-desc"),
    calSteps: document.getElementById("cal-steps"),
    stepStill: document.getElementById("step-still"),
    stepMag: document.getElementById("step-mag"),
    stepLive: document.getElementById("step-live"),

    inputSubject: document.getElementById("input-subject"),
    btnSubjPrev: document.getElementById("btn-subj-prev"),
    btnSubjNext: document.getElementById("btn-subj-next"),
    subjectError: document.getElementById("subject-error"),
    btnHandLeft: document.getElementById("btn-hand-left"),
    btnHandRight: document.getElementById("btn-hand-right"),

    chkCountdown: document.getElementById("chk-countdown"),
    chkBeep: document.getElementById("chk-beep"),
    chkManual: document.getElementById("chk-manual"),
    btnQuickOptions: document.getElementById("btn-quick-options"),
    optionsSummaryPill: document.getElementById("options-summary-pill"),

    capturePanel: document.getElementById("active-capture-panel"),
    capturePhaseTag: document.getElementById("capture-phase-tag"),
    captureTitle: document.getElementById("capture-title"),
    captureInstruction: document.getElementById("capture-instruction"),
    captureBigTime: document.getElementById("capture-big-time"),
    captureRowsMeta: document.getElementById("capture-rows-meta"),
    captureProgressBar: document.getElementById("capture-progress-bar"),
    captureProgressFill: document.getElementById("capture-progress-fill"),
    btnStopSave: document.getElementById("btn-stop-save"),
    btnCancelCapture: document.getElementById("btn-cancel-capture"),

    sosClipCount: document.getElementById("sos-clip-count"),
    btnSosClip: document.getElementById("btn-sos-clip"),
    btnSosBurst: document.getElementById("btn-sos-burst"),
    burstBar: document.getElementById("burst-bar"),
    burstStatus: document.getElementById("burst-status"),
    btnBurstStop: document.getElementById("btn-burst-stop"),

    sessionDoneNum: document.getElementById("session-done-num"),
    sessionProgressBar: document.getElementById("session-progress-bar"),
    sessionProgressFill: document.getElementById("session-progress-fill"),

    adlDoneCount: document.getElementById("adl-done-count"),
    adlGrid: document.getElementById("adl-grid"),
    hnDoneCount: document.getElementById("hn-done-count"),
    hnGrid: document.getElementById("hn-grid"),
    guideList: document.getElementById("guide-list"),

    btnPauseChart: document.getElementById("btn-pause-chart"),
    chartEmpty: document.getElementById("chart-empty"),
    chartWrap: document.getElementById("chart-wrap"),
    canvasAcc: document.getElementById("canvas-acc"),
    canvasGyro: document.getElementById("canvas-gyro"),
    canvasOmega: document.getElementById("canvas-omega"),
    valOmega: document.getElementById("val-omega"),
    valAccMag: document.getElementById("val-accmag"),
    valRoll: document.getElementById("val-roll"),
    valPitch: document.getElementById("val-pitch"),
    valHeading: document.getElementById("val-heading"),

    filesSubjectLabel: document.getElementById("files-subject-label"),
    filesDirLabel: document.getElementById("files-dir-label"),
    btnRefreshFiles: document.getElementById("btn-refresh-files"),
    sumLeft: document.getElementById("sum-left"),
    sumRight: document.getElementById("sum-right"),
    sumFiles: document.getElementById("sum-files"),
    filesEmpty: document.getElementById("files-empty"),
    filesTableWrap: document.getElementById("files-table-wrap"),
    filesTbody: document.getElementById("files-tbody"),

    deviceMetaLabel: document.getElementById("device-meta-label"),
    eventLog: document.getElementById("event-log"),
    toast: document.getElementById("toast"),

    networkDialog: document.getElementById("network-dialog"),
    btnCloseNet: document.getElementById("btn-close-net"),
    inputHost: document.getElementById("input-host"),
    inputPort: document.getElementById("input-port"),
    selectUsbPort: document.getElementById("select-usb-port"),
    btnModalUsb: document.getElementById("btn-modal-usb"),
    lanUrls: document.getElementById("lan-urls"),
    btnSaveNet: document.getElementById("btn-save-net"),

    deleteDialog: document.getElementById("delete-dialog"),
    delFilename: document.getElementById("del-filename"),
    btnDelCancel: document.getElementById("btn-del-cancel"),
    btnDelConfirm: document.getElementById("btn-del-confirm"),
  };

  let toastTimer = null;

  function shortName(code, fallback) {
    return SHORT_NAMES[code] || fallback || code;
  }

  function showToast(message, isError) {
    el.toast.textContent = message;
    el.toast.classList.toggle("toast-error", Boolean(isError));
    el.toast.hidden = false;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      el.toast.hidden = true;
    }, isError ? 4800 : 2800);
  }

  function playTone(freq, durationMs, delayMs) {
    if (!el.chkBeep.checked) return;
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      if (!state.audioCtx) state.audioCtx = new AudioCtx();
      if (state.audioCtx.state === "suspended") state.audioCtx.resume();
      const start = state.audioCtx.currentTime + (delayMs || 0) / 1000;
      const osc = state.audioCtx.createOscillator();
      const gain = state.audioCtx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, start);
      gain.gain.setValueAtTime(0.001, start);
      gain.gain.exponentialRampToValueAtTime(0.14, start + 0.015);
      gain.gain.exponentialRampToValueAtTime(0.001, start + durationMs / 1000);
      osc.connect(gain);
      gain.connect(state.audioCtx.destination);
      osc.start(start);
      osc.stop(start + durationMs / 1000 + 0.02);
    } catch (_) {
      // Abaikan jika audio diblokir browser
    }
  }

  function playSaveChime() {
    playTone(784, 110, 0);
    playTone(1046, 150, 120);
  }

  async function apiJson(url, options) {
    const resp = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
    return data;
  }

  function updateOptionsPill() {
    const parts = [];
    parts.push(el.chkCountdown.checked ? "3 dtk" : "Instan");
    if (el.chkBeep.checked) parts.push("Suara");
    if (el.chkManual.checked) parts.push("Manual");
    el.optionsSummaryPill.textContent = parts.join(" · ");
  }

  function setView(viewName) {
    const valid = ["all", "capture", "monitor", "history"].includes(viewName) ? viewName : "all";
    state.activeView = valid;
    document.body.setAttribute("data-view", valid);
    document.querySelectorAll("[data-view]").forEach((btn) => {
      btn.setAttribute("aria-pressed", String(btn.dataset.view === valid));
    });
    requestAnimationFrame(refreshCanvasSizes);
  }

  function applyTheme(theme) {
    const isDark = theme === "dark";
    document.documentElement.setAttribute("data-theme", isDark ? "dark" : "light");
    localStorage.setItem("sos_theme_v2", isDark ? "dark" : "light");
    el.btnTheme.setAttribute("aria-pressed", String(isDark));
    el.btnTheme.setAttribute("aria-label", isDark ? "Tema terang" : "Tema gelap");
    el.iconMoon.hidden = isDark;
    el.iconSun.hidden = !isDark;
    if (el.railTheme) {
      el.railTheme.setAttribute("aria-pressed", String(isDark));
      el.railTheme.setAttribute("aria-label", isDark ? "Tema terang" : "Tema gelap");
      el.railIconMoon.hidden = isDark;
      el.railIconSun.hidden = !isDark;
    }
    refreshChartThemeCache();
  }

  function initTheme() {
    const saved = localStorage.getItem("sos_theme_v2");
    applyTheme(saved === "light" ? "light" : "dark");
  }

  function updateSubjectLabels() {
    const handText = state.hand === "left" ? "Kiri" : "Kanan";
    const label = `${state.subjectId} · ${handText}`;
    el.heroSubjectAccent.textContent = label;
    el.filesSubjectLabel.textContent = label;
    el.filesDirLabel.textContent = state.mode === "sim" ? "sim_test" : "data/raw";
  }

  function setHand(hand) {
    state.hand = hand === "right" ? "right" : "left";
    localStorage.setItem("sos_hand", state.hand);
    el.btnHandLeft.setAttribute("aria-pressed", String(state.hand === "left"));
    el.btnHandRight.setAttribute("aria-pressed", String(state.hand === "right"));
    updateSubjectLabels();
    refreshRecordings();
  }

  function validateSubject(raw) {
    const clean = raw.trim().toUpperCase();
    if (!/^[A-Z0-9_-]{2,20}$/.test(clean)) {
      el.subjectError.textContent = "ID subjek 2-20 karakter (contoh: S01).";
      el.subjectError.hidden = false;
      return null;
    }
    el.subjectError.hidden = true;
    return clean;
  }

  function setSubject(raw) {
    const clean = validateSubject(raw);
    if (!clean) return;
    state.subjectId = clean;
    el.inputSubject.value = clean;
    localStorage.setItem("sos_subject", clean);
    updateSubjectLabels();
    refreshRecordings();
  }

  function stepSubject(delta) {
    const current = el.inputSubject.value.trim().toUpperCase();
    const match = current.match(/^([A-Z_-]*)(\d+)$/);
    if (match) {
      const prefix = match[1] || "S";
      const num = Math.max(1, parseInt(match[2], 10) + delta);
      const padded = String(num).padStart(Math.max(2, match[2].length), "0");
      setSubject(prefix + padded);
    } else {
      setSubject(delta > 0 ? "S02" : "S01");
    }
  }

  function buildActivityButtons() {
    el.adlGrid.innerHTML = "";
    el.hnGrid.innerHTML = "";
    el.guideList.innerHTML = "";

    for (const act of state.activities) {
      const title = shortName(act.code, act.name);

      // Isi panduan lipat (collapsible) agar kartu utama tetap bersih
      const gLi = document.createElement("li");
      gLi.className = "guide-item";
      gLi.innerHTML = `<strong>[${act.key}] ${title} (${act.duration_s} dtk)</strong><span>${act.instruction}</span>`;
      el.guideList.appendChild(gLi);

      if (act.category === "sos") continue;

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "act-pad";
      btn.dataset.activity = act.code;
      btn.title = act.instruction;
      btn.setAttribute("aria-disabled", String(state.connectedStatus !== "streaming" || state.captureActive));
      btn.classList.toggle("is-locked", state.connectedStatus !== "streaming" || state.captureActive);

      // Maksimal 3 info inti per kartu: [tombol + durasi], [nama], [status]
      btn.innerHTML = `
        <div class="pad-top">
          <span class="pad-key">${act.key}</span>
          <span class="pad-dur">${act.duration_s} dtk</span>
        </div>
        <div class="pad-name">${title}</div>
        <div class="pad-state">
          <span class="pad-status-text">Belum</span>
          <span class="pad-action-cue">Rekam</span>
        </div>
      `;

      btn.addEventListener("click", () => startActivityCapture(act.code));
      if (act.category === "hard_negative") el.hnGrid.appendChild(btn);
      else el.adlGrid.appendChild(btn);
    }
    syncActivityButtonStates();
  }

  function syncActivityButtonStates() {
    const canStart = state.connectedStatus === "streaming" && !state.captureActive;
    el.btnSosClip.setAttribute("aria-disabled", String(!canStart));
    el.btnSosClip.classList.toggle("is-locked", !canStart);
    const burstLocked = !canStart || state.burstRemaining > 0;
    el.btnSosBurst.setAttribute("aria-disabled", String(burstLocked));
    el.btnSosBurst.classList.toggle("is-locked", burstLocked);

    const sosInfo = state.perActivity.sos_wrist_twist || { files: 0, rows: 0 };
    el.sosClipCount.textContent = `${sosInfo.files} / 20`;

    let adlDone = 0;
    let hnDone = 0;

    document.querySelectorAll(".act-pad").forEach((btn) => {
      const code = btn.dataset.activity;
      const info = state.perActivity[code] || { files: 0, rows: 0 };
      const isRec = state.captureActive && state.activeActivity === code;
      const isDone = info.files > 0;
      const act = state.activities.find((a) => a.code === code);

      if (act && act.category === "adl" && isDone) adlDone += 1;
      if (act && act.category === "hard_negative" && isDone) hnDone += 1;

      btn.setAttribute("aria-disabled", String(!canStart));
      btn.classList.toggle("is-locked", !canStart);
      btn.classList.toggle("is-done", isDone);
      btn.classList.toggle("is-recording", isRec);

      const statusEl = btn.querySelector(".pad-status-text");
      const cueEl = btn.querySelector(".pad-action-cue");
      if (isRec) {
        statusEl.textContent = "Merekam...";
        cueEl.textContent = "Aktif";
      } else if (isDone) {
        statusEl.textContent = `Tersimpan ${info.files}x`;
        cueEl.textContent = "Ulang";
      } else {
        statusEl.textContent = "Belum";
        cueEl.textContent = "Rekam";
      }
    });

    el.adlDoneCount.textContent = `${adlDone}/5 Harian`;
    el.hnDoneCount.textContent = `${hnDone}/3 Penjebak`;

    const totalDone = (sosInfo.files > 0 ? 1 : 0) + adlDone + hnDone;
    el.sessionDoneNum.textContent = `${totalDone} / 9`;
    el.sessionProgressBar.setAttribute("aria-valuenow", String(totalDone));
    el.sessionProgressFill.style.width = `${Math.round((totalDone / 9) * 100)}%`;
  }

  function updateConnectionUI(data) {
    const status = data.status || "disconnected";
    state.connectedStatus = status;
    state.mode = data.mode || "wifi";
    if (typeof data.wifi_ssid === "string") state.wifiSsid = data.wifi_ssid;
    if (typeof data.on_esp32_wifi === "boolean") state.onEsp32Wifi = data.on_esp32_wifi;

    el.connBadge.className = "status-tag";
    el.statusBanner.className = "status-banner";

    const isStreaming = status === "streaming";
    const isSim = state.mode === "sim";
    const isUsb = state.mode === "usb";
    if (typeof data.serial_port === "string" && data.serial_port) state.serialPort = data.serial_port;
    el.railWifi.classList.toggle("rail-active", isStreaming && !isSim);
    el.railRecal.disabled = !(isStreaming && state.mode === "wifi");

    if (isStreaming && !isSim) {
      el.connBadge.classList.add("status-live");
      el.connBadgeText.textContent = isUsb ? `USB ${state.serialPort || "Aktif"}` : "ESP32-S3 Aktif";
      el.statusBanner.hidden = true;
      el.btnConnectWifi.hidden = true;
      el.btnConnectUsb.hidden = true;
      el.btnDisconnect.hidden = false;
      el.btnRecalibrate.hidden = isUsb;
      el.calSteps.hidden = true;
      el.chartEmpty.hidden = true;
      el.chartWrap.hidden = false;
      el.btnPauseChart.disabled = false;
    } else if (isStreaming && isSim) {
      el.connBadge.classList.add("status-calibrating");
      el.connBadgeText.textContent = "Simulasi (Non-ESP32)";
      el.statusBanner.hidden = false;
      el.statusBanner.classList.add("banner-cal");
      el.bannerTitle.textContent = "Mode Simulasi (ESP32-S3 belum terhubung)";
      el.bannerDesc.innerHTML = "Data uji tersimpan di <code>sim_test</code>, bukan dari gelang asli. Klik Putuskan untuk pakai ESP32-S3.";
      el.btnConnectWifi.hidden = true;
      el.btnConnectUsb.hidden = true;
      el.btnDisconnect.hidden = false;
      el.btnRecalibrate.hidden = true;
      el.calSteps.hidden = true;
      el.chartEmpty.hidden = true;
      el.chartWrap.hidden = false;
      el.btnPauseChart.disabled = false;
    } else if (status === "connecting" || status === "calibrating" || status === "ready") {
      el.connBadge.classList.add("status-calibrating");
      el.connBadgeText.textContent = status === "calibrating" ? "Kalibrasi" : "Menghubungkan";
      el.statusBanner.hidden = false;
      el.statusBanner.classList.add("banner-cal");
      el.bannerTitle.textContent = status === "calibrating" ? "Kalibrasi gelang" : "Menghubungkan...";
      el.bannerDesc.textContent = status === "calibrating"
        ? "Ikuti getar gelang: diam (3x), putar pelan (1x), lalu rekam."
        : (data.status_message || "Menunggu respons dari ESP32-S3.");
      el.btnConnectWifi.hidden = true;
      el.btnConnectUsb.hidden = true;
      el.btnDisconnect.hidden = false;
      el.btnRecalibrate.hidden = true;
      el.calSteps.hidden = status !== "calibrating";

      const phase = data.cal_phase || "";
      el.stepStill.className = "cal-step" + (phase === "still" ? " step-active" : (phase === "mag" || phase === "ok" ? " step-done" : ""));
      el.stepMag.className = "cal-step" + (phase === "mag" ? " step-active" : (phase === "ok" ? " step-done" : ""));
      el.stepLive.className = "cal-step" + (phase === "ok" ? " step-active" : "");
    } else if (status === "error") {
      el.connBadge.classList.add("status-error");
      el.connBadgeText.textContent = "Belum Terhubung";
      el.statusBanner.hidden = false;
      el.statusBanner.classList.add("banner-error");
      el.bannerTitle.textContent = "ESP32-S3 belum terhubung";
      el.bannerDesc.textContent = data.status_message || "Pindahkan Wi-Fi ke SOS-Collector, lalu klik Sambung Ulang.";
      el.btnConnectWifi.hidden = false;
      el.btnConnectUsb.hidden = false;
      el.btnConnectLabel.textContent = "Sambung Ulang";
      el.btnDisconnect.hidden = true;
      el.btnRecalibrate.hidden = true;
      el.calSteps.hidden = true;
      el.chartEmpty.hidden = false;
      el.chartWrap.hidden = true;
      el.btnPauseChart.disabled = true;
    } else {
      el.connBadge.classList.add("status-error");
      el.connBadgeText.textContent = "Belum Terhubung";
      el.statusBanner.hidden = false;
      if (state.onEsp32Wifi) {
        el.statusBanner.classList.add("banner-live");
        el.bannerTitle.textContent = "Wi-Fi SOS-Collector terdeteksi";
        el.bannerDesc.textContent = "Klik Sambungkan untuk mulai aliran 50 Hz dari ESP32-S3.";
      } else {
        el.statusBanner.classList.add("banner-cal");
        el.bannerTitle.textContent = "ESP32-S3 belum terhubung";
        if (state.wifiSsid) {
          el.bannerDesc.innerHTML = `Wi-Fi laptop masih di <code>${state.wifiSsid}</code>. Pindah ke <code>SOS-Collector</code> atau klik Kabel USB.`;
        } else {
          el.bannerDesc.innerHTML = "Sambungkan Wi-Fi ke <code>SOS-Collector</code> atau colok Kabel USB.";
        }
      }
      el.btnConnectWifi.hidden = false;
      el.btnConnectUsb.hidden = false;
      el.btnConnectLabel.textContent = "Sambungkan";
      el.btnDisconnect.hidden = true;
      el.btnRecalibrate.hidden = true;
      el.calSteps.hidden = true;
      el.chartEmpty.hidden = false;
      el.chartWrap.hidden = true;
      el.btnPauseChart.disabled = true;
    }

    el.hzReadout.textContent = data.measured_hz > 0 ? `${data.measured_hz.toFixed(1)} Hz` : "-- Hz";
    el.gapReadout.textContent = `${data.stream_gaps_total || 0} celah`;

    if (data.device_info && data.device_info.device) {
      el.deviceMetaLabel.textContent = data.device_info.mag || data.device_info.device;
    } else if (status === "disconnected") {
      el.deviceMetaLabel.textContent = "Offline";
    }

    updateSubjectLabels();
    syncActivityButtonStates();
  }

  function updateCaptureUI(cap) {
    if (!cap || !cap.active) {
      if (state.captureActive) {
        state.captureActive = false;
        state.activeActivity = "";
        state.prevCapturePhase = "";
        state.lastCountdownInt = -1;
        el.capturePanel.hidden = true;
        syncActivityButtonStates();
      }
      return;
    }

    state.captureActive = true;
    state.activeActivity = cap.activity;
    el.capturePanel.hidden = false;
    const isCountdown = cap.phase === "countdown";
    el.capturePanel.classList.toggle("phase-countdown", isCountdown);

    el.capturePhaseTag.textContent = isCountdown ? "BERSIAP" : "MEREKAM";
    const handTxt = cap.hand === "left" ? "Kiri" : "Kanan";
    el.captureTitle.textContent = `${shortName(cap.activity, cap.activity_name)} · ${cap.subject_id} ${handTxt}`;
    el.captureInstruction.textContent = cap.instruction || "";

    if (isCountdown) {
      const sec = Math.ceil(cap.countdown_remaining);
      el.captureBigTime.textContent = `${sec} dtk`;
      el.captureRowsMeta.textContent = "Bersiap mulai";
      const pct = Math.max(0, Math.min(100, (1 - cap.countdown_remaining / 3.0) * 100));
      el.captureProgressFill.style.width = `${pct.toFixed(1)}%`;
      el.captureProgressBar.setAttribute("aria-valuenow", String(Math.round(pct)));
      if (sec !== state.lastCountdownInt && sec > 0) {
        state.lastCountdownInt = sec;
        playTone(460, 75, 0);
      }
    } else {
      if (state.prevCapturePhase !== "recording") playTone(880, 150, 0);
      if (cap.manual_stop) {
        el.captureBigTime.textContent = `${cap.elapsed_s.toFixed(1)} dtk`;
        el.captureRowsMeta.textContent = `${cap.rows} baris`;
        el.captureProgressFill.style.width = "100%";
        el.captureProgressBar.setAttribute("aria-valuenow", "100");
      } else {
        const rem = Math.max(0, cap.duration_s - cap.elapsed_s);
        el.captureBigTime.textContent = `${rem.toFixed(1)} dtk`;
        el.captureRowsMeta.textContent = `${cap.rows} / ${cap.target_rows} baris`;
        const pct = Math.round(cap.progress * 100);
        el.captureProgressFill.style.width = `${pct}%`;
        el.captureProgressBar.setAttribute("aria-valuenow", String(pct));
      }
    }

    state.prevCapturePhase = cap.phase;
    syncActivityButtonStates();
  }

  function renderEventLog(items) {
    if (!Array.isArray(items) || items.length === 0) return;
    el.eventLog.innerHTML = "";
    for (const item of items) {
      const li = document.createElement("li");
      li.className = `log-item log-${item.level || "info"}`;
      li.textContent = `[${item.time}] ${item.text}`;
      el.eventLog.appendChild(li);
    }
  }

  function renderLanUrls() {
    el.lanUrls.innerHTML = "";
    const urls = [`http://127.0.0.1:${state.httpPort}`];
    for (const ip of state.lanIps) urls.push(`http://${ip}:${state.httpPort}`);
    for (const u of urls) {
      const row = document.createElement("div");
      row.className = "lan-url-row";
      const codeEl = document.createElement("span");
      codeEl.textContent = u;
      const copyBtn = document.createElement("button");
      copyBtn.type = "button";
      copyBtn.className = "btn btn-soft btn-compact";
      copyBtn.textContent = "Salin";
      copyBtn.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(u);
          showToast(`Disalin: ${u}`);
        } catch (_) {
          showToast(`Salin manual: ${u}`);
        }
      });
      row.appendChild(codeEl);
      row.appendChild(copyBtn);
      el.lanUrls.appendChild(row);
    }
  }

  async function refreshRecordings() {
    const cleanSubj = validateSubject(el.inputSubject.value);
    if (!cleanSubj) return;
    try {
      const url = `/api/recordings?subject_id=${encodeURIComponent(cleanSubj)}&hand=${encodeURIComponent(state.hand)}&mode=${encodeURIComponent(state.mode)}`;
      const data = await apiJson(url);
      state.perActivity = data.per_activity || {};
      el.sumLeft.textContent = String(data.summary.subjects_left || 0);
      el.sumRight.textContent = String(data.summary.subjects_right || 0);
      el.sumFiles.textContent = String(data.summary.total_real_files || 0);

      const files = data.files || [];
      if (files.length === 0) {
        el.filesEmpty.hidden = false;
        el.filesTableWrap.hidden = true;
        el.filesTbody.innerHTML = "";
      } else {
        el.filesEmpty.hidden = true;
        el.filesTableWrap.hidden = false;
        el.filesTbody.innerHTML = "";
        for (const f of files) {
          const tr = document.createElement("tr");
          tr.innerHTML = `
            <td>
              <span class="cell-title">${shortName(f.activity, f.activity_name)}</span>
              <span class="cell-sub">${f.filename}</span>
            </td>
            <td class="cell-mono">${f.rows}</td>
            <td class="cell-mono">${f.duration_s} dtk</td>
            <td class="cell-mono">${f.modified.slice(0, 5)}</td>
            <td><span class="status-saved">Tersimpan</span></td>
            <td class="col-right"></td>
          `;
          const delBtn = document.createElement("button");
          delBtn.type = "button";
          delBtn.className = "btn-delete-file";
          delBtn.textContent = "Hapus";
          delBtn.setAttribute("aria-label", `Hapus file ${f.filename}`);
          delBtn.addEventListener("click", () => openDeleteDialog(f.filename));
          tr.lastElementChild.appendChild(delBtn);
          el.filesTbody.appendChild(tr);
        }
      }
      syncActivityButtonStates();
    } catch (err) {
      showToast(`Gagal memuat file: ${err.message}`, true);
    }
  }

  function openDeleteDialog(filename) {
    state.pendingDeleteFilename = filename;
    el.delFilename.textContent = filename;
    el.deleteDialog.showModal();
  }

  async function confirmDeleteFile() {
    const filename = state.pendingDeleteFilename;
    if (!filename) return;
    el.deleteDialog.close();
    try {
      await apiJson("/api/recordings", {
        method: "DELETE",
        body: JSON.stringify({ filename, mode: state.mode }),
      });
      showToast(`File dihapus: ${filename}`);
      await refreshRecordings();
      await fetchFullState();
    } catch (err) {
      showToast(`Gagal menghapus file: ${err.message}`, true);
    }
  }

  function stopBurst(silent) {
    if (state.burstTimer) {
      clearTimeout(state.burstTimer);
      state.burstTimer = null;
    }
    state.burstRemaining = 0;
    state.burstTotal = 0;
    el.burstBar.hidden = true;
    syncActivityButtonStates();
    if (!silent) showToast("Mode beruntun dihentikan.");
  }

  function notifyNotConnected() {
    playTone(260, 120, 0);
    playTone(200, 140, 140);
    el.statusBanner.hidden = false;
    el.statusBanner.classList.add("banner-attention");
    setTimeout(() => el.statusBanner.classList.remove("banner-attention"), 900);

    if (state.connectedStatus === "calibrating" || state.connectedStatus === "connecting") {
      showToast("Tunggu kalibrasi ESP32-S3 selesai sebelum merekam.", true);
      return;
    }
    if (state.wifiSsid && !state.onEsp32Wifi) {
      showToast(`Belum terhubung ke ESP32-S3. Wi-Fi masih di "${state.wifiSsid}", pindah ke SOS-Collector dulu.`, true);
      return;
    }
    if (state.onEsp32Wifi) {
      showToast("Wi-Fi SOS-Collector aktif, klik Sambungkan dulu sebelum merekam.", true);
      return;
    }
    showToast("Belum terhubung ke Wi-Fi ESP32-S3 (SOS-Collector).", true);
  }

  async function startActivityCapture(activityCode, overrideCountdown) {
    if (state.connectedStatus !== "streaming") {
      notifyNotConnected();
      return;
    }
    if (state.captureActive) {
      showToast("Masih ada rekaman berjalan. Hentikan dulu.", true);
      return;
    }
    const cleanSubj = validateSubject(el.inputSubject.value);
    if (!cleanSubj) {
      el.inputSubject.focus();
      return;
    }
    state.subjectId = cleanSubj;
    const isSos = activityCode === "sos_wrist_twist";
    const countdown = overrideCountdown !== undefined
      ? overrideCountdown
      : (el.chkCountdown.checked ? 3.0 : 0.0);
    const manualStop = !isSos && el.chkManual.checked;

    try {
      const res = await apiJson("/api/record/start", {
        method: "POST",
        body: JSON.stringify({
          subject_id: cleanSubj,
          hand: state.hand,
          activity: activityCode,
          countdown_s: countdown,
          manual_stop: manualStop,
        }),
      });
      updateCaptureUI(res.capture);
      renderEventLog(res.event_log);
    } catch (err) {
      stopBurst(true);
      showToast(err.message, true);
    }
  }

  function startSosBurst(count) {
    if (state.connectedStatus !== "streaming") {
      notifyNotConnected();
      return;
    }
    if (state.captureActive || state.burstRemaining > 0) return;
    state.burstTotal = count;
    state.burstRemaining = count;
    el.burstBar.hidden = false;
    el.burstStatus.textContent = `Klip 1 / ${count}`;
    startActivityCapture("sos_wrist_twist", 2.5);
  }

  async function stopActiveCapture(save) {
    if (!save) stopBurst(true);
    try {
      const res = await apiJson("/api/record/stop", {
        method: "POST",
        body: JSON.stringify({ save }),
      });
      updateCaptureUI(res.state.capture);
      renderEventLog(res.state.event_log);
      if (res.saved) {
        playSaveChime();
        showToast(`Tersimpan: ${shortName(res.saved.activity, res.saved.activity_name)} (${res.saved.rows} baris)`);
        refreshRecordings();
      } else if (!save) {
        showToast("Rekaman dibatalkan.");
      }
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function renderUsbPorts() {
    if (!el.selectUsbPort) return;
    el.selectUsbPort.innerHTML = "";
    if (!state.serialPorts || state.serialPorts.length === 0) {
      const opt = document.createElement("option");
      opt.value = "";
      opt.textContent = "Tidak ada port COM";
      el.selectUsbPort.appendChild(opt);
      return;
    }
    for (const p of state.serialPorts) {
      const opt = document.createElement("option");
      opt.value = p.device;
      opt.textContent = `${p.device} (${p.description})`;
      if (p.device === state.serialPort) opt.selected = true;
      el.selectUsbPort.appendChild(opt);
    }
  }

  async function refreshUsbPorts() {
    try {
      const data = await apiJson("/api/ports");
      state.serialPorts = data.ports || [];
      if (!state.serialPort && state.serialPorts.length > 0) {
        state.serialPort = state.serialPorts[0].device;
      }
      renderUsbPorts();
    } catch (_) {
      // Abaikan jika server sedang restart
    }
  }

  async function connectDevice(mode) {
    try {
      const host = el.inputHost.value.trim() || state.host;
      const port = parseInt(el.inputPort.value, 10) || state.port;
      const serialPort = (el.selectUsbPort && el.selectUsbPort.value) || state.serialPort || "";
      state.host = host;
      state.port = port;
      state.serialPort = serialPort;
      ring.count = 0;
      ring.head = 0;
      const res = await apiJson("/api/connect", {
        method: "POST",
        body: JSON.stringify({ mode, host, port, auto_start: true, serial_port: serialPort, baud: 115200 }),
      });
      updateConnectionUI(res);
      renderEventLog(res.event_log);
      refreshRecordings();
    } catch (err) {
      showToast(`Gagal menghubungkan: ${err.message}`, true);
    }
  }

  async function recalibrateDevice() {
    stopBurst(true);
    try {
      const res = await apiJson("/api/recalibrate", { method: "POST" });
      updateConnectionUI(res);
      renderEventLog(res.event_log);
      showToast("Kalibrasi dimulai.");
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function disconnectDevice() {
    stopBurst(true);
    try {
      const res = await apiJson("/api/disconnect", { method: "POST" });
      updateConnectionUI(res);
      renderEventLog(res.event_log);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function fetchFullState() {
    const data = await apiJson("/api/state");
    state.host = data.host || "192.168.4.1";
    state.port = data.port || 5000;
    state.httpPort = data.http_port || 8765;
    state.lanIps = data.lan_ips || [];
    state.serialPorts = data.serial_ports || [];
    if (data.serial_port) state.serialPort = data.serial_port;
    else if (!state.serialPort && state.serialPorts.length > 0) state.serialPort = state.serialPorts[0].device;
    el.inputHost.value = state.host;
    el.inputPort.value = String(state.port);
    renderUsbPorts();
    if (state.activities.length === 0 && Array.isArray(data.activities)) {
      state.activities = data.activities;
      buildActivityButtons();
    }
    state.lastSaveSeq = data.save_seq || 0;
    updateConnectionUI(data);
    updateCaptureUI(data.capture);
    renderEventLog(data.event_log);
    renderLanUrls();
  }

  function pushSampleToRing(vec) {
    const idx = ring.head;
    ring.ax[idx] = vec[1];
    ring.ay[idx] = vec[2];
    ring.az[idx] = vec[3];
    ring.gx[idx] = vec[5];
    ring.gy[idx] = vec[6];
    ring.gz[idx] = vec[7];
    ring.omega[idx] = Math.hypot(vec[5], vec[6], vec[7]);
    ring.head = (idx + 1) % MAX_POINTS;
    if (ring.count < MAX_POINTS) ring.count += 1;
    ring.dirty = true;
  }

  function drawScope(canvas, seriesList, yMin, yMax, cssW, cssH, thresholdY) {
    if (cssW < 20 || cssH < 20) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const ctx = canvas.getContext("2d");

    ctx.save();
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const w = cssW;
    const h = cssH;

    ctx.fillStyle = chartCache.bg;
    ctx.fillRect(0, 0, w, h);

    ctx.strokeStyle = chartCache.grid;
    ctx.lineWidth = 1;
    ctx.setLineDash([4, 4]);
    ctx.beginPath();
    const midY = h * 0.5;
    ctx.moveTo(0, midY);
    ctx.lineTo(w, midY);
    ctx.moveTo(0, h * 0.25);
    ctx.lineTo(w, h * 0.25);
    ctx.moveTo(0, h * 0.75);
    ctx.lineTo(w, h * 0.75);
    ctx.stroke();
    ctx.setLineDash([]);

    if (typeof thresholdY === "number" && thresholdY > yMin && thresholdY < yMax) {
      const thY = h - ((thresholdY - yMin) / (yMax - yMin)) * h;
      ctx.strokeStyle = chartCache.colors[2] || "#FF847A";
      ctx.globalAlpha = 0.55;
      ctx.lineWidth = 1.2;
      ctx.setLineDash([6, 4]);
      ctx.beginPath();
      ctx.moveTo(0, thY);
      ctx.lineTo(w, thY);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.globalAlpha = 1;
    }

    ctx.fillStyle = chartCache.muted;
    ctx.font = "11px Consolas, monospace";
    ctx.fillText(String(yMax), 8, 14);
    ctx.fillText(String(Math.round((yMin + yMax) * 0.5)), 8, midY - 4);
    ctx.fillText(String(yMin), 8, h - 6);

    const n = ring.count;
    if (n >= 2) {
      const span = yMax - yMin;
      const dx = w / (MAX_POINTS - 1);
      const startIdx = (ring.head - n + MAX_POINTS) % MAX_POINTS;
      const xOffset = (MAX_POINTS - n) * dx;

      const primary = seriesList[0];
      const grad = ctx.createLinearGradient(0, 0, 0, h);
      grad.addColorStop(0, chartCache.fill);
      grad.addColorStop(1, "rgba(201, 201, 210, 0.0)");
      ctx.beginPath();
      for (let i = 0; i < n; i += 1) {
        const val = Math.max(yMin, Math.min(yMax, primary[(startIdx + i) % MAX_POINTS]));
        const x = xOffset + i * dx;
        const y = h - ((val - yMin) / span) * h;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.lineTo(xOffset + (n - 1) * dx, h);
      ctx.lineTo(xOffset, h);
      ctx.closePath();
      ctx.fillStyle = grad;
      ctx.fill();

      for (let s = 0; s < seriesList.length; s += 1) {
        const arr = seriesList[s];
        ctx.strokeStyle = chartCache.colors[s];
        ctx.lineWidth = s === 0 ? 1.9 : 1.5;
        ctx.beginPath();
        for (let i = 0; i < n; i += 1) {
          const val = Math.max(yMin, Math.min(yMax, arr[(startIdx + i) % MAX_POINTS]));
          const x = xOffset + i * dx;
          const y = h - ((val - yMin) / span) * h;
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();
      }
    }
    ctx.restore();
  }

  function renderLoop() {
    if (ring.dirty && !state.chartPaused && !el.chartWrap.hidden) {
      if (chartCache.accW < 20) refreshCanvasSizes();
      ring.dirty = false;
      drawScope(el.canvasAcc, [ring.ax, ring.ay, ring.az], -4, 4, chartCache.accW, chartCache.accH);
      drawScope(el.canvasGyro, [ring.gx, ring.gy, ring.gz], -450, 450, chartCache.gyroW, chartCache.gyroH);
      if (el.canvasOmega) {
        drawScope(el.canvasOmega, [ring.omega], 0, 600, chartCache.omegaW, chartCache.omegaH, 250);
      }
    }
    requestAnimationFrame(renderLoop);
  }

  function connectEventStream() {
    if (state.eventSource) state.eventSource.close();
    const es = new EventSource("/api/events");
    state.eventSource = es;

    es.onmessage = (evt) => {
      let data;
      try {
        data = JSON.parse(evt.data);
      } catch (_) {
        return;
      }

      const statusChanged = data.status !== state.connectedStatus;
      if (
        statusChanged ||
        data.cal_phase !== state.lastCalPhase ||
        data.mode !== state.mode ||
        data.wifi_ssid !== state.wifiSsid
      ) {
        state.lastCalPhase = data.cal_phase;
        updateConnectionUI(data);
        if (statusChanged) fetchFullState().catch(() => {});
      } else {
        el.hzReadout.textContent = data.measured_hz > 0 ? `${data.measured_hz.toFixed(1)} Hz` : "-- Hz";
        el.gapReadout.textContent = `${data.stream_gaps_total || 0} celah`;
      }

      if (Array.isArray(data.samples) && data.samples.length > 0) {
        for (const vec of data.samples) pushSampleToRing(vec);
        if (el.valOmega && data.status === "streaming") {
          const last = data.samples[data.samples.length - 1];
          const omega = Math.hypot(last[5], last[6], last[7]);
          el.valOmega.textContent = `${omega.toFixed(0)} deg/s`;
        }
      }

      if (data.orientation && data.status === "streaming") {
        el.valAccMag.textContent = `${data.orientation.acc_mag.toFixed(2)} g`;
        el.valRoll.textContent = `${data.orientation.roll.toFixed(1)} deg`;
        el.valPitch.textContent = `${data.orientation.pitch.toFixed(1)} deg`;
        el.valHeading.textContent = `${data.orientation.heading.toFixed(0)} deg`;
      }

      updateCaptureUI(data.capture);

      if (typeof data.save_seq === "number" && data.save_seq > state.lastSaveSeq) {
        state.lastSaveSeq = data.save_seq;
        if (data.last_saved) {
          playSaveChime();
          const saved = data.last_saved;
          const tag = saved.missed > 0 ? ` (${saved.missed} celah)` : "";
          showToast(`Tersimpan: ${shortName(saved.activity, saved.activity_name)} · ${saved.rows} baris${tag}`);
        }
        refreshRecordings();
        fetchFullState().catch(() => {});

        if (state.burstRemaining > 1) {
          state.burstRemaining -= 1;
          const currentNum = state.burstTotal - state.burstRemaining + 1;
          el.burstStatus.textContent = `Klip ${currentNum} / ${state.burstTotal}`;
          state.burstTimer = setTimeout(() => {
            if (state.burstRemaining > 0 && state.connectedStatus === "streaming") {
              startActivityCapture("sos_wrist_twist", 2.5);
            }
          }, 500);
        } else if (state.burstRemaining === 1) {
          stopBurst(true);
          showToast(`Selesai ${state.burstTotal || 5} klip SOS.`);
        }
      }
    };
  }

  function openSettingsDialog() {
    renderLanUrls();
    refreshUsbPorts();
    el.btnNetworkInfo.setAttribute("aria-expanded", "true");
    el.networkDialog.showModal();
  }

  function bindEvents() {
    document.querySelectorAll("[data-view]").forEach((btn) => {
      btn.addEventListener("click", () => setView(btn.dataset.view));
    });

    el.btnTheme.addEventListener("click", () => {
      const cur = document.documentElement.getAttribute("data-theme");
      applyTheme(cur === "dark" ? "light" : "dark");
    });
    if (el.railTheme) {
      el.railTheme.addEventListener("click", () => {
        const cur = document.documentElement.getAttribute("data-theme");
        applyTheme(cur === "dark" ? "light" : "dark");
      });
    }

    el.btnConnectWifi.addEventListener("click", () => connectDevice("wifi"));
    if (el.btnConnectUsb) {
      el.btnConnectUsb.addEventListener("click", async () => {
        await refreshUsbPorts();
        connectDevice("usb");
      });
    }
    if (el.btnModalUsb) {
      el.btnModalUsb.addEventListener("click", () => {
        if (el.networkDialog.open) el.networkDialog.close();
        connectDevice("usb");
      });
    }
    el.btnSimMode.addEventListener("click", () => {
      if (el.networkDialog.open) el.networkDialog.close();
      connectDevice("sim");
    });
    el.btnRecalibrate.addEventListener("click", recalibrateDevice);
    el.btnDisconnect.addEventListener("click", disconnectDevice);

    el.railWifi.addEventListener("click", () => {
      if (state.connectedStatus === "streaming" && state.mode === "wifi") disconnectDevice();
      else connectDevice("wifi");
    });
    el.railRecal.addEventListener("click", recalibrateDevice);
    el.railNet.addEventListener("click", openSettingsDialog);
    el.btnNetworkInfo.addEventListener("click", openSettingsDialog);
    el.btnQuickOptions.addEventListener("click", openSettingsDialog);

    el.chkCountdown.addEventListener("change", updateOptionsPill);
    el.chkBeep.addEventListener("change", updateOptionsPill);
    el.chkManual.addEventListener("change", updateOptionsPill);

    el.btnSubjPrev.addEventListener("click", () => stepSubject(-1));
    el.btnSubjNext.addEventListener("click", () => stepSubject(1));
    el.inputSubject.addEventListener("change", () => setSubject(el.inputSubject.value));
    el.inputSubject.addEventListener("blur", () => setSubject(el.inputSubject.value));

    el.btnHandLeft.addEventListener("click", () => setHand("left"));
    el.btnHandRight.addEventListener("click", () => setHand("right"));

    el.btnSosClip.addEventListener("click", () => startActivityCapture("sos_wrist_twist"));
    el.btnSosBurst.addEventListener("click", () => startSosBurst(5));
    el.btnBurstStop.addEventListener("click", () => stopBurst(false));

    el.btnStopSave.addEventListener("click", () => stopActiveCapture(true));
    el.btnCancelCapture.addEventListener("click", () => stopActiveCapture(false));

    el.btnPauseChart.addEventListener("click", () => {
      state.chartPaused = !state.chartPaused;
      el.btnPauseChart.setAttribute("aria-pressed", String(state.chartPaused));
      el.btnPauseChart.textContent = state.chartPaused ? "Lanjut" : "Jeda";
      if (!state.chartPaused) ring.dirty = true;
    });

    el.btnRefreshFiles.addEventListener("click", refreshRecordings);

    el.btnCloseNet.addEventListener("click", () => el.networkDialog.close());
    el.networkDialog.addEventListener("close", () => {
      el.btnNetworkInfo.setAttribute("aria-expanded", "false");
    });
    el.btnSaveNet.addEventListener("click", () => {
      el.networkDialog.close();
      connectDevice("wifi");
    });

    el.btnDelCancel.addEventListener("click", () => el.deleteDialog.close());
    el.btnDelConfirm.addEventListener("click", confirmDeleteFile);

    document.addEventListener("keydown", (evt) => {
      if (el.networkDialog.open || el.deleteDialog.open) return;
      const tag = document.activeElement ? document.activeElement.tagName : "";
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

      if (evt.key === "Escape" && state.captureActive) {
        evt.preventDefault();
        stopActiveCapture(false);
        return;
      }
      if (evt.code === "Space" && state.captureActive && tag !== "BUTTON") {
        evt.preventDefault();
        stopActiveCapture(true);
        return;
      }
      if (!evt.ctrlKey && !evt.altKey && !evt.metaKey && /^[1-9]$/.test(evt.key)) {
        const match = state.activities.find((a) => a.key === evt.key);
        if (match) {
          evt.preventDefault();
          startActivityCapture(match.code);
        }
      }
    });

    window.addEventListener("resize", () => {
      refreshCanvasSizes();
    });
  }

  function initBackgroundDots() {
    const svgNs = "http://www.w3.org/2000/svg";
    const topGroup = document.getElementById("bg-dots-top");
    const botGroup = document.getElementById("bg-dots-bot");
    if (topGroup && topGroup.childElementCount === 0) {
      const xs = [374, 392, 410, 428, 446];
      const ys = [72, 90, 108, 126, 144, 162, 180, 198, 216];
      for (const x of xs) {
        for (const y of ys) {
          if (x < 400 && y > 180) continue;
          const c = document.createElementNS(svgNs, "circle");
          c.setAttribute("cx", String(x));
          c.setAttribute("cy", String(y));
          c.setAttribute("r", "3.5");
          topGroup.appendChild(c);
        }
      }
    }
    if (botGroup && botGroup.childElementCount === 0) {
      const xs = [506, 524, 542, 560, 576];
      for (const x of xs) {
        for (let i = 0; i < 19; i += 1) {
          const c = document.createElementNS(svgNs, "circle");
          c.setAttribute("cx", String(x));
          c.setAttribute("cy", String(660 + i * 19));
          c.setAttribute("r", "3.5");
          botGroup.appendChild(c);
        }
      }
    }
  }

  async function init() {
    initBackgroundDots();
    initTheme();
    setView("all");
    updateOptionsPill();
    el.inputSubject.value = state.subjectId;
    el.btnHandLeft.setAttribute("aria-pressed", String(state.hand === "left"));
    el.btnHandRight.setAttribute("aria-pressed", String(state.hand === "right"));
    updateSubjectLabels();
    bindEvents();
    try {
      await fetchFullState();
      await refreshRecordings();
    } catch (err) {
      showToast(`Server tidak merespons: ${err.message}`, true);
    }
    connectEventStream();
    requestAnimationFrame(renderLoop);
  }

  init();
})();
