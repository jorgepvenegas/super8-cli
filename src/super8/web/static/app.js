const DEBOUNCE_MS = 140;
const JOB_POLL_INTERVAL_MS = 400;

const SWATCH_COLOR_PATTERN = /^#[0-9a-fA-F]{6}$/;

const FALLBACK_DEFAULTS = {
  stock: "kodachrome",
  fps: 18,
  grain: 1.0,
  wear: 0.0,
  splice_flash: "none",
  border: true,
  audio: "vintage",
  resolution: "720p",
  aspect: "crop",
  crf: 18,
};

const state = {
  presets: [],
  decades: [],
  activeDecade: "all",
  defaults: { ...FALLBACK_DEFAULTS },
  clip: null,
  settings: { ...FALLBACK_DEFAULTS },
  timestamp: 0,
  previewStart: 0,
  previewDuration: 4.0,
  includePreviewCommand: false,
  splitPercent: 50,
  activeTab: "still",
  originalCacheKey: null,
  originalObjectUrl: null,
  styledObjectUrl: null,
  frameDebounceTimer: null,
  commandDebounceTimer: null,
  frameAbortController: null,
  commandAbortController: null,
  previewClipAbortController: null,
  frameRequestSeq: 0,
  commandRequestSeq: 0,
  activeJobId: null,
  jobPollTimer: null,
  isUploading: false,
  isRenderingPreview: false,
  isRenderingFull: false,
};

const el = {
  clipSummary: document.getElementById("clip-summary"),
  clipFilename: document.getElementById("clip-filename"),
  clipResolution: document.getElementById("clip-resolution"),
  clipFps: document.getElementById("clip-fps"),
  clipDuration: document.getElementById("clip-duration"),
  clipAudio: document.getElementById("clip-audio"),
  outputDimensions: document.getElementById("output-dimensions"),
  replaceClipBtn: document.getElementById("replace-clip-btn"),
  clearClipBtn: document.getElementById("clear-clip-btn"),

  errorBanner: document.getElementById("error-banner"),
  errorMessage: document.getElementById("error-message"),
  errorDismiss: document.getElementById("error-dismiss"),

  fileInput: document.getElementById("file-input"),
  uploadSection: document.getElementById("upload-section"),
  uploadDropzone: document.getElementById("upload-dropzone"),
  chooseFileBtn: document.getElementById("choose-file-btn"),
  uploadStatus: document.getElementById("upload-status"),

  studioWorkspace: document.getElementById("studio-workspace"),
  tabStill: document.getElementById("tab-still"),
  tabClip: document.getElementById("tab-clip"),
  panelStill: document.getElementById("panel-still"),
  panelClip: document.getElementById("panel-clip"),
  stillLoading: document.getElementById("still-loading"),
  stillStage: document.getElementById("still-stage"),
  stillEmptyNote: document.getElementById("still-empty-note"),
  originalFrame: document.getElementById("original-frame"),
  styledFrame: document.getElementById("styled-frame"),
  timestampSlider: document.getElementById("timestamp-slider"),
  timestampReadout: document.getElementById("timestamp-readout"),
  splitSlider: document.getElementById("split-slider"),
  splitReadout: document.getElementById("split-readout"),

  previewVideo: document.getElementById("preview-video"),
  previewClipEmpty: document.getElementById("preview-clip-empty"),
  previewStart: document.getElementById("preview-start"),
  syncPreviewStartBtn: document.getElementById("sync-preview-start-btn"),
  previewDuration: document.getElementById("preview-duration"),
  previewDurationReadout: document.getElementById("preview-duration-readout"),
  renderPreviewBtn: document.getElementById("render-preview-btn"),
  previewClipMeta: document.getElementById("preview-clip-meta"),

  commandOutputInfo: document.getElementById("command-output-info"),
  commandPreviewToggle: document.getElementById("command-preview-toggle"),
  cliCommand: document.getElementById("cli-command"),
  ffmpegCommand: document.getElementById("ffmpeg-command"),
  copyCliBtn: document.getElementById("copy-cli-btn"),
  copyFfmpegBtn: document.getElementById("copy-ffmpeg-btn"),

  decadeFilter: document.getElementById("decade-filter"),
  stockCards: document.getElementById("stock-cards"),
  resetDefaultsBtn: document.getElementById("reset-defaults-btn"),
  fpsInput: document.getElementById("fps-input"),
  fpsPresetBtns: Array.from(document.querySelectorAll("[data-fps-preset]")),
  grainSlider: document.getElementById("grain-slider"),
  grainValue: document.getElementById("grain-value"),
  wearSlider: document.getElementById("wear-slider"),
  wearValue: document.getElementById("wear-value"),
  spliceFlashSelect: document.getElementById("splice-flash-select"),
  resolutionSelect: document.getElementById("resolution-select"),
  aspectSelect: document.getElementById("aspect-select"),
  borderToggle: document.getElementById("border-toggle"),
  audioSelect: document.getElementById("audio-select"),
  audioHint: document.getElementById("audio-hint"),
  crfSlider: document.getElementById("crf-slider"),
  crfValue: document.getElementById("crf-value"),

  renderStatusBadge: document.getElementById("render-status-badge"),
  renderStatusText: document.getElementById("render-status-text"),
  exportFilename: document.getElementById("export-filename"),
  renderFullBtn: document.getElementById("render-full-btn"),
  downloadMp4Btn: document.getElementById("download-mp4-btn"),
};

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

function formatTime(seconds) {
  const safe = Number.isFinite(seconds) && seconds > 0 ? seconds : 0;
  const mins = Math.floor(safe / 60);
  const secs = safe - mins * 60;
  return `${String(mins).padStart(2, "0")}:${secs.toFixed(2).padStart(5, "0")}`;
}

function showError(message) {
  el.errorMessage.textContent = message;
  el.errorBanner.hidden = false;
}

function clearError() {
  el.errorMessage.textContent = "";
  el.errorBanner.hidden = true;
}

async function extractApiError(response, fallbackMessage) {
  try {
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      const payload = await response.json();
      if (typeof payload.detail === "string" && payload.detail.trim()) {
        return payload.detail;
      }
      if (Array.isArray(payload.detail) && payload.detail.length > 0) {
        return payload.detail
          .map((item) => {
            const loc = Array.isArray(item.loc) ? item.loc.slice(1).join(".") : "";
            return loc ? `${loc}: ${item.msg}` : String(item.msg || "Invalid input");
          })
          .join("; ");
      }
    }
    const text = await response.text();
    if (text.trim()) {
      return text.trim();
    }
  } catch {
    // Fall through to status-based fallback message.
  }
  return `${fallbackMessage} (HTTP ${response.status})`;
}

function setRenderStatus(kind, badgeText, statusText) {
  el.renderStatusBadge.className = `status-badge status-${kind}`;
  el.renderStatusBadge.textContent = badgeText;
  el.renderStatusText.textContent = statusText;
}

function stopJobPolling() {
  if (state.jobPollTimer !== null) {
    window.clearTimeout(state.jobPollTimer);
    state.jobPollTimer = null;
  }
  state.activeJobId = null;
}

function resetExportState(message = "Ready to render full Super 8 MP4.") {
  stopJobPolling();
  state.isRenderingFull = false;
  el.renderFullBtn.disabled = !state.clip;
  el.renderFullBtn.textContent = "Render Full MP4";
  el.downloadMp4Btn.hidden = true;
  el.downloadMp4Btn.removeAttribute("href");
  setRenderStatus("idle", "Idle", message);
}

function revokeObjectUrls() {
  if (state.originalObjectUrl) {
    URL.revokeObjectURL(state.originalObjectUrl);
    state.originalObjectUrl = null;
  }
  if (state.styledObjectUrl) {
    URL.revokeObjectURL(state.styledObjectUrl);
    state.styledObjectUrl = null;
  }
  state.originalCacheKey = null;
  el.originalFrame.removeAttribute("src");
  el.styledFrame.removeAttribute("src");
  el.stillStage.classList.remove("is-ready");
  el.stillEmptyNote.hidden = false;
}

function buildRenderSettingsPayload() {
  return {
    stock: state.settings.stock,
    fps: state.settings.fps,
    grain: state.settings.grain,
    wear: state.settings.wear,
    splice_flash: state.settings.splice_flash,
    border: state.settings.border,
    audio: state.settings.audio,
    resolution: state.settings.resolution,
    aspect: state.settings.aspect,
    crf: state.settings.crf,
  };
}

function renderStockCards() {
  const fragment = document.createDocumentFragment();
  for (const preset of state.presets) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "stock-card";
    button.setAttribute("role", "radio");
    button.dataset.stock = preset.stock;
    button.dataset.decade = preset.decade;

    const swatch = document.createElement("span");
    swatch.className = "stock-swatch";
    const swatchColors = Array.isArray(preset.swatch_colors) ? preset.swatch_colors : [];
    if (swatchColors.length === 3 && swatchColors.every((color) => SWATCH_COLOR_PATTERN.test(color))) {
      const [top, middle, bottom] = swatchColors;
      swatch.style.background = `linear-gradient(180deg, ${top} 0%, ${middle} 55%, ${bottom} 100%)`;
    }
    swatch.setAttribute("aria-hidden", "true");

    const body = document.createElement("span");
    body.className = "stock-card-body";

    const header = document.createElement("span");
    header.className = "stock-card-header";

    const name = document.createElement("span");
    name.className = "stock-card-name";
    name.textContent = preset.name;

    const tag = document.createElement("span");
    tag.className = "stock-card-tag";
    tag.textContent = preset.monochrome ? "B&W" : "Color";

    const desc = document.createElement("span");
    desc.className = "stock-card-desc";
    desc.textContent = preset.description;

    const decadeBadge = document.createElement("span");
    decadeBadge.className = "stock-card-decade";
    decadeBadge.textContent = preset.decade;

    header.append(name, tag, decadeBadge);
    body.append(header, desc);
    button.append(swatch, body);

    button.addEventListener("click", () => {
      if (state.settings.stock === preset.stock) {
        return;
      }
      state.settings.stock = preset.stock;
      syncStockSelection();
      onSettingsChanged({ visualFrame: true });
    });

    fragment.append(button);
  }
  el.stockCards.replaceChildren(fragment);
  syncStockSelection();
  syncDecadeFilter();
}

function renderDecadeFilter() {
  const fragment = document.createDocumentFragment();
  for (const decade of ["all", ...state.decades]) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "pill-btn";
    button.setAttribute("role", "radio");
    button.dataset.decade = decade;
    button.textContent = decade === "all" ? "All" : decade;
    button.addEventListener("click", () => {
      state.activeDecade = decade;
      syncDecadeFilter();
    });
    fragment.append(button);
  }
  el.decadeFilter.replaceChildren(fragment);
  syncDecadeFilter();
}

function syncDecadeFilter() {
  for (const pill of el.decadeFilter.querySelectorAll(".pill-btn")) {
    const active = pill.dataset.decade === state.activeDecade;
    pill.classList.toggle("is-active", active);
    pill.setAttribute("aria-checked", String(active));
  }
  for (const card of el.stockCards.querySelectorAll(".stock-card")) {
    card.hidden = state.activeDecade !== "all" && card.dataset.decade !== state.activeDecade;
  }
}

function syncStockSelection() {
  const cards = el.stockCards.querySelectorAll(".stock-card");
  for (const card of cards) {
    const selected = card.dataset.stock === state.settings.stock;
    card.classList.toggle("is-selected", selected);
    card.setAttribute("aria-checked", String(selected));
  }
}

function syncControlsFromState() {
  syncStockSelection();
  el.fpsInput.value = String(state.settings.fps);
  for (const btn of el.fpsPresetBtns) {
    btn.classList.toggle("is-active", Number(btn.dataset.fpsPreset) === state.settings.fps);
  }
  el.grainSlider.value = String(state.settings.grain);
  el.grainValue.textContent = state.settings.grain.toFixed(2);
  el.wearSlider.value = String(state.settings.wear);
  el.wearValue.textContent = state.settings.wear.toFixed(2);
  el.spliceFlashSelect.value = state.settings.splice_flash;
  el.resolutionSelect.value = state.settings.resolution;
  el.aspectSelect.value = state.settings.aspect;
  el.borderToggle.checked = state.settings.border;
  el.audioSelect.value = state.settings.audio;
  el.crfSlider.value = String(state.settings.crf);
  el.crfValue.textContent = String(state.settings.crf);
  el.previewDuration.value = String(state.previewDuration);
  el.previewDurationReadout.textContent = `${state.previewDuration.toFixed(1)}s`;
  el.previewStart.value = state.previewStart.toFixed(1);
}

function updateTimestampReadout() {
  const duration = state.clip ? state.clip.media_info.duration : 0;
  el.timestampReadout.textContent = `${formatTime(state.timestamp)} / ${formatTime(duration)}`;
}

function updateSplitPosition(percent) {
  const clamped = Math.round(clamp(percent, 0, 100));
  state.splitPercent = clamped;
  el.stillStage.style.setProperty("--split", `${clamped}%`);
  el.splitSlider.value = String(clamped);
  el.splitReadout.textContent = `${clamped}%`;
}

function switchTab(tabName) {
  state.activeTab = tabName;
  const isStill = tabName === "still";
  el.tabStill.classList.toggle("is-active", isStill);
  el.tabStill.setAttribute("aria-selected", String(isStill));
  el.panelStill.hidden = !isStill;

  el.tabClip.classList.toggle("is-active", !isStill);
  el.tabClip.setAttribute("aria-selected", String(!isStill));
  el.panelClip.hidden = isStill;
}

function populateClipSummary(clip) {
  const info = clip.media_info;
  el.clipFilename.textContent = clip.filename;
  el.clipFilename.title = clip.filename;
  el.clipResolution.textContent = `${info.width}×${info.height}`;
  el.clipFps.textContent = `${info.fps.toFixed(info.fps % 1 === 0 ? 0 : 2)} fps`;
  el.clipDuration.textContent = formatTime(info.duration);
  el.clipAudio.textContent = info.has_audio ? "Audio" : "No audio";
  el.audioHint.hidden = Boolean(info.has_audio);
  el.clipSummary.hidden = false;
}

async function deleteClipBestEffort(clipId) {
  if (!clipId) {
    return;
  }
  try {
    await fetch(`/api/clips/${encodeURIComponent(clipId)}`, { method: "DELETE" });
  } catch {
    // Best-effort cleanup when replacing or clearing a local clip.
  }
}

async function fetchFrameBlob(variant, signal) {
  const response = await fetch("/api/preview-frame", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      clip_id: state.clip.clip_id,
      timestamp: state.timestamp,
      variant,
      ...buildRenderSettingsPayload(),
    }),
    signal,
  });
  if (!response.ok) {
    throw new Error(await extractApiError(response, `Failed to render ${variant} preview frame`));
  }
  return response.blob();
}

async function refreshPreviewFrames() {
  if (!state.clip) {
    return;
  }

  if (state.frameAbortController) {
    state.frameAbortController.abort();
  }
  const controller = new AbortController();
  state.frameAbortController = controller;
  const requestSeq = ++state.frameRequestSeq;

  const nextOriginalKey = `${state.clip.clip_id}|${state.timestamp.toFixed(3)}|${state.settings.aspect}|${state.settings.resolution}`;
  const needOriginal = state.originalCacheKey !== nextOriginalKey || !state.originalObjectUrl;

  el.stillLoading.hidden = false;

  try {
    const requests = [fetchFrameBlob("styled", controller.signal)];
    if (needOriginal) {
      requests.push(fetchFrameBlob("original", controller.signal));
    }
    const [styledBlob, originalBlob] = await Promise.all(requests);

    const newStyledUrl = URL.createObjectURL(styledBlob);
    const newOriginalUrl = originalBlob ? URL.createObjectURL(originalBlob) : null;

    if (requestSeq !== state.frameRequestSeq || controller.signal.aborted) {
      URL.revokeObjectURL(newStyledUrl);
      if (newOriginalUrl) {
        URL.revokeObjectURL(newOriginalUrl);
      }
      return;
    }

    if (newOriginalUrl) {
      const previousOriginalUrl = state.originalObjectUrl;
      state.originalObjectUrl = newOriginalUrl;
      state.originalCacheKey = nextOriginalKey;
      el.originalFrame.src = newOriginalUrl;
      if (previousOriginalUrl) {
        URL.revokeObjectURL(previousOriginalUrl);
      }
    }

    const previousStyledUrl = state.styledObjectUrl;
    state.styledObjectUrl = newStyledUrl;
    el.styledFrame.src = newStyledUrl;
    if (previousStyledUrl) {
      URL.revokeObjectURL(previousStyledUrl);
    }

    el.stillStage.classList.add("is-ready");
    el.stillEmptyNote.hidden = true;
    clearError();
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      return;
    }
    showError(err instanceof Error ? err.message : "Failed to render preview frame.");
  } finally {
    if (requestSeq === state.frameRequestSeq) {
      el.stillLoading.hidden = true;
    }
  }
}

function schedulePreviewFrames() {
  if (!state.clip) {
    return;
  }
  if (state.frameDebounceTimer !== null) {
    window.clearTimeout(state.frameDebounceTimer);
  }
  state.frameDebounceTimer = window.setTimeout(() => {
    state.frameDebounceTimer = null;
    void refreshPreviewFrames();
  }, DEBOUNCE_MS);
}

async function refreshCommands() {
  if (!state.clip) {
    return;
  }

  if (state.commandAbortController) {
    state.commandAbortController.abort();
  }
  const controller = new AbortController();
  state.commandAbortController = controller;
  const requestSeq = ++state.commandRequestSeq;

  const payload = {
    clip_id: state.clip.clip_id,
    preview: state.includePreviewCommand,
    preview_start: state.includePreviewCommand ? state.previewStart : 0,
    preview_seconds: state.includePreviewCommand ? state.previewDuration : null,
    ...buildRenderSettingsPayload(),
  };

  try {
    const response = await fetch("/api/command", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: controller.signal,
    });
    if (!response.ok) {
      throw new Error(await extractApiError(response, "Failed to build Super 8 command"));
    }
    const data = await response.json();
    if (requestSeq !== state.commandRequestSeq || controller.signal.aborted) {
      return;
    }

    el.cliCommand.textContent = data.cli_command;
    el.ffmpegCommand.textContent = data.ffmpeg_command;
    const [outW, outH] = data.output_dimensions;
    el.outputDimensions.textContent = `Out ${outW}×${outH}`;
    el.commandOutputInfo.textContent = `${data.output_filename} (${outW}×${outH})`;
    if (!state.includePreviewCommand) {
      el.exportFilename.textContent = `Output: ${data.output_filename}`;
    }
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      return;
    }
    showError(err instanceof Error ? err.message : "Failed to refresh commands.");
  }
}

function scheduleCommands() {
  if (!state.clip) {
    return;
  }
  if (state.commandDebounceTimer !== null) {
    window.clearTimeout(state.commandDebounceTimer);
  }
  state.commandDebounceTimer = window.setTimeout(() => {
    state.commandDebounceTimer = null;
    void refreshCommands();
  }, DEBOUNCE_MS);
}

function onSettingsChanged({ visualFrame }) {
  if (!state.clip) {
    return;
  }
  if (!state.isRenderingFull && !el.downloadMp4Btn.hidden) {
    resetExportState("Settings updated — render again for a new MP4.");
  }
  if (visualFrame) {
    schedulePreviewFrames();
  }
  scheduleCommands();
}

async function handleFileSelected(file) {
  if (!file || state.isUploading) {
    return;
  }
  clearError();
  state.isUploading = true;
  el.uploadStatus.textContent = `Probing ${file.name}…`;
  el.uploadStatus.hidden = false;
  el.chooseFileBtn.disabled = true;
  el.replaceClipBtn.disabled = true;

  const formData = new FormData();
  formData.append("file", file, file.name);

  try {
    const response = await fetch("/api/probe", {
      method: "POST",
      body: formData,
    });
    if (!response.ok) {
      throw new Error(await extractApiError(response, "Could not load video clip"));
    }
    const probed = await response.json();

    const previousClipId = state.clip ? state.clip.clip_id : null;
    if (state.frameAbortController) {
      state.frameAbortController.abort();
    }
    if (state.commandAbortController) {
      state.commandAbortController.abort();
    }
    if (state.previewClipAbortController) {
      state.previewClipAbortController.abort();
    }
    revokeObjectUrls();

    state.clip = probed;
    state.timestamp = 0;
    state.previewStart = 0;

    const duration = Math.max(0, Number(probed.media_info.duration) || 0);
    el.timestampSlider.min = "0";
    el.timestampSlider.max = duration.toFixed(2);
    el.timestampSlider.step = duration < 10 ? "0.05" : "0.1";
    el.timestampSlider.value = "0";
    el.timestampSlider.disabled = duration <= 0;
    el.previewStart.max = duration.toFixed(1);
    el.previewStart.value = "0.0";
    updateTimestampReadout();

    el.previewVideo.pause();
    el.previewVideo.removeAttribute("src");
    el.previewVideo.hidden = true;
    el.previewClipEmpty.hidden = false;
    el.previewClipMeta.textContent = "";

    populateClipSummary(probed);
    const defaultStem = probed.filename.replace(/\.[^.]+$/, "") || "video";
    el.exportFilename.textContent = `Output: ${defaultStem}_super8.mp4`;
    el.uploadSection.hidden = true;
    el.studioWorkspace.hidden = false;
    resetExportState();

    if (previousClipId) {
      void deleteClipBestEffort(previousClipId);
    }

    await Promise.all([refreshPreviewFrames(), refreshCommands()]);
  } catch (err) {
    showError(err instanceof Error ? err.message : "Failed to upload video clip.");
  } finally {
    state.isUploading = false;
    el.uploadStatus.hidden = true;
    el.uploadStatus.textContent = "";
    el.chooseFileBtn.disabled = false;
    el.replaceClipBtn.disabled = false;
    el.fileInput.value = "";
  }
}

async function clearCurrentClip() {
  const clipId = state.clip ? state.clip.clip_id : null;
  if (state.frameAbortController) {
    state.frameAbortController.abort();
  }
  state.frameRequestSeq += 1;
  el.stillLoading.hidden = true;
  if (state.commandAbortController) {
    state.commandAbortController.abort();
  }
  if (state.previewClipAbortController) {
    state.previewClipAbortController.abort();
  }
  stopJobPolling();
  revokeObjectUrls();

  state.clip = null;
  state.timestamp = 0;
  state.previewStart = 0;
  el.timestampSlider.value = "0";
  el.timestampSlider.max = "0";
  el.timestampSlider.disabled = true;
  updateTimestampReadout();

  el.previewVideo.pause();
  el.previewVideo.removeAttribute("src");
  el.previewVideo.hidden = true;
  el.previewClipEmpty.hidden = false;
  el.previewClipMeta.textContent = "";

  el.clipSummary.hidden = true;
  el.studioWorkspace.hidden = true;
  el.uploadSection.hidden = false;
  el.exportFilename.textContent = "Output: —";
  resetExportState();
  clearError();

  if (clipId) {
    await deleteClipBestEffort(clipId);
  }
}

async function renderPreviewClip() {
  if (!state.clip || state.isRenderingPreview) {
    return;
  }
  clearError();
  if (state.previewClipAbortController) {
    state.previewClipAbortController.abort();
  }
  const controller = new AbortController();
  state.previewClipAbortController = controller;

  state.isRenderingPreview = true;
  el.renderPreviewBtn.disabled = true;
  el.renderPreviewBtn.textContent = "Rendering Preview…";
  el.previewClipMeta.textContent = "Encoding short Super 8 preview clip…";

  try {
    const response = await fetch("/api/preview-clip", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        clip_id: state.clip.clip_id,
        start: state.previewStart,
        duration: state.previewDuration,
        ...buildRenderSettingsPayload(),
      }),
      signal: controller.signal,
    });
    if (!response.ok) {
      throw new Error(await extractApiError(response, "Failed to render preview clip"));
    }
    const data = await response.json();
    el.previewVideo.src = data.preview_url;
    el.previewVideo.hidden = false;
    el.previewClipEmpty.hidden = true;
    el.previewVideo.load();

    const [outW, outH] = data.output_dimensions;
    el.previewClipMeta.textContent = `Preview ready: ${data.media_info.duration.toFixed(2)}s at ${outW}×${outH}, ${data.media_info.fps.toFixed(1)} fps (start ${data.start.toFixed(1)}s).`;
    if (state.includePreviewCommand) {
      el.cliCommand.textContent = data.cli_command;
      el.ffmpegCommand.textContent = data.ffmpeg_command;
    }
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      return;
    }
    el.previewClipMeta.textContent = "";
    showError(err instanceof Error ? err.message : "Failed to render preview clip.");
  } finally {
    state.isRenderingPreview = false;
    el.renderPreviewBtn.disabled = false;
    el.renderPreviewBtn.textContent = "Render Preview Clip";
  }
}

async function pollRenderJob(jobId) {
  if (state.activeJobId !== jobId) {
    return;
  }
  try {
    const response = await fetch(`/api/jobs/${encodeURIComponent(jobId)}`);
    if (!response.ok) {
      throw new Error(await extractApiError(response, "Failed to check render job status"));
    }
    const job = await response.json();
    if (state.activeJobId !== jobId) {
      return;
    }

    el.exportFilename.textContent = `Output: ${job.output_filename}`;

    if (job.status === "completed") {
      stopJobPolling();
      state.isRenderingFull = false;
      el.renderFullBtn.disabled = false;
      el.renderFullBtn.textContent = "Render Full MP4";
      setRenderStatus("completed", "Completed", `Ready to download ${job.output_filename}.`);
      el.downloadMp4Btn.href =
        job.download_url || `/api/jobs/${encodeURIComponent(job.job_id)}/download`;
      el.downloadMp4Btn.download = job.output_filename;
      el.downloadMp4Btn.hidden = false;
      return;
    }

    if (job.status === "failed") {
      stopJobPolling();
      state.isRenderingFull = false;
      el.renderFullBtn.disabled = false;
      el.renderFullBtn.textContent = "Render Full MP4";
      setRenderStatus("failed", "Failed", "Render failed. Check the error banner above.");
      showError(job.error || "FFmpeg render job failed.");
      return;
    }

    const label = job.status === "running" ? "Rendering" : "Queued";
    setRenderStatus("running", label, `FFmpeg is rendering ${job.output_filename}…`);
    state.jobPollTimer = window.setTimeout(() => {
      void pollRenderJob(jobId);
    }, JOB_POLL_INTERVAL_MS);
  } catch (err) {
    stopJobPolling();
    state.isRenderingFull = false;
    el.renderFullBtn.disabled = !state.clip;
    el.renderFullBtn.textContent = "Render Full MP4";
    setRenderStatus("failed", "Error", "Could not retrieve render status.");
    showError(err instanceof Error ? err.message : "Failed to poll render status.");
  }
}

async function startFullRender() {
  if (!state.clip || state.isRenderingFull) {
    return;
  }
  clearError();
  stopJobPolling();
  state.isRenderingFull = true;
  el.renderFullBtn.disabled = true;
  el.renderFullBtn.textContent = "Rendering MP4…";
  el.downloadMp4Btn.hidden = true;
  setRenderStatus("running", "Queued", "Submitting full Super 8 render job…");

  try {
    const response = await fetch("/api/render", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        clip_id: state.clip.clip_id,
        ...buildRenderSettingsPayload(),
      }),
    });
    if (!response.ok) {
      throw new Error(await extractApiError(response, "Failed to start full MP4 render"));
    }
    const job = await response.json();
    state.activeJobId = job.job_id;
    el.exportFilename.textContent = `Output: ${job.output_filename}`;
    await pollRenderJob(job.job_id);
  } catch (err) {
    state.isRenderingFull = false;
    el.renderFullBtn.disabled = !state.clip;
    el.renderFullBtn.textContent = "Render Full MP4";
    setRenderStatus("failed", "Failed", "Could not start render job.");
    showError(err instanceof Error ? err.message : "Failed to start full MP4 render.");
  }
}

async function copyTextToClipboard(text, buttonEl) {
  const originalLabel = buttonEl.textContent;
  try {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      await navigator.clipboard.writeText(text);
    } else {
      const textarea = document.createElement("textarea");
      textarea.value = text;
      textarea.setAttribute("readonly", "");
      textarea.style.position = "fixed";
      textarea.style.opacity = "0";
      document.body.append(textarea);
      textarea.select();
      document.execCommand("copy");
      textarea.remove();
    }
    buttonEl.textContent = "Copied!";
    window.setTimeout(() => {
      buttonEl.textContent = originalLabel;
    }, 1500);
  } catch {
    showError("Unable to copy to clipboard in this browser context.");
  }
}

function wireDropTarget(target) {
  let dragDepth = 0;
  target.addEventListener("dragenter", (event) => {
    event.preventDefault();
    dragDepth += 1;
    target.classList.add("is-dragover");
  });
  target.addEventListener("dragover", (event) => {
    event.preventDefault();
    if (event.dataTransfer) {
      event.dataTransfer.dropEffect = "copy";
    }
  });
  target.addEventListener("dragleave", () => {
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) {
      target.classList.remove("is-dragover");
    }
  });
  target.addEventListener("drop", (event) => {
    event.preventDefault();
    dragDepth = 0;
    target.classList.remove("is-dragover");
    const dropped = event.dataTransfer && event.dataTransfer.files && event.dataTransfer.files[0];
    if (dropped) {
      void handleFileSelected(dropped);
    }
  });
}

function wireSplitPointerDrag() {
  let activePointerId = null;

  const updateFromClientX = (clientX) => {
    const rect = el.stillStage.getBoundingClientRect();
    if (rect.width <= 0) {
      return;
    }
    const ratio = ((clientX - rect.left) / rect.width) * 100;
    updateSplitPosition(ratio);
  };

  el.stillStage.addEventListener("pointerdown", (event) => {
    if (!el.stillStage.classList.contains("is-ready")) {
      return;
    }
    activePointerId = event.pointerId;
    el.stillStage.setPointerCapture(event.pointerId);
    updateFromClientX(event.clientX);
  });

  el.stillStage.addEventListener("pointermove", (event) => {
    if (activePointerId !== event.pointerId) {
      return;
    }
    updateFromClientX(event.clientX);
  });

  const endDrag = (event) => {
    if (activePointerId === event.pointerId) {
      activePointerId = null;
    }
  };

  el.stillStage.addEventListener("pointerup", endDrag);
  el.stillStage.addEventListener("pointercancel", endDrag);
}

function bindEvents() {
  el.errorDismiss.addEventListener("click", clearError);

  el.chooseFileBtn.addEventListener("click", (event) => {
    event.stopPropagation();
    el.fileInput.click();
  });
  el.replaceClipBtn.addEventListener("click", () => el.fileInput.click());
  el.clearClipBtn.addEventListener("click", () => {
    void clearCurrentClip();
  });

  el.uploadDropzone.addEventListener("click", () => el.fileInput.click());
  el.uploadDropzone.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      el.fileInput.click();
    }
  });

  el.fileInput.addEventListener("change", () => {
    const selected = el.fileInput.files && el.fileInput.files[0];
    if (selected) {
      void handleFileSelected(selected);
    }
  });

  wireDropTarget(el.uploadDropzone);
  wireDropTarget(el.studioWorkspace);
  wireSplitPointerDrag();

  el.tabStill.addEventListener("click", () => switchTab("still"));
  el.tabClip.addEventListener("click", () => switchTab("clip"));

  el.splitSlider.addEventListener("input", () => {
    updateSplitPosition(Number(el.splitSlider.value));
  });

  el.timestampSlider.addEventListener("input", () => {
    state.timestamp = Math.max(0, Number(el.timestampSlider.value) || 0);
    updateTimestampReadout();
    schedulePreviewFrames();
  });

  el.syncPreviewStartBtn.addEventListener("click", () => {
    state.previewStart = Number(state.timestamp.toFixed(1));
    el.previewStart.value = state.previewStart.toFixed(1);
    if (state.includePreviewCommand) {
      scheduleCommands();
    }
  });

  el.previewStart.addEventListener("input", () => {
    const maxStart = state.clip ? Math.max(0, state.clip.media_info.duration) : 0;
    const raw = Number(el.previewStart.value);
    state.previewStart = Number.isFinite(raw) ? clamp(raw, 0, maxStart) : 0;
    if (state.includePreviewCommand) {
      scheduleCommands();
    }
  });

  el.previewDuration.addEventListener("input", () => {
    state.previewDuration = clamp(Number(el.previewDuration.value) || 4.0, 0.5, 15.0);
    el.previewDurationReadout.textContent = `${state.previewDuration.toFixed(1)}s`;
    if (state.includePreviewCommand) {
      scheduleCommands();
    }
  });

  el.renderPreviewBtn.addEventListener("click", () => {
    void renderPreviewClip();
  });

  el.commandPreviewToggle.addEventListener("change", () => {
    state.includePreviewCommand = el.commandPreviewToggle.checked;
    scheduleCommands();
  });

  el.copyCliBtn.addEventListener("click", () => {
    void copyTextToClipboard(el.cliCommand.textContent || "", el.copyCliBtn);
  });

  el.copyFfmpegBtn.addEventListener("click", () => {
    void copyTextToClipboard(el.ffmpegCommand.textContent || "", el.copyFfmpegBtn);
  });

  for (const btn of el.fpsPresetBtns) {
    btn.addEventListener("click", () => {
      const fps = Number(btn.dataset.fpsPreset);
      if (Number.isInteger(fps)) {
        state.settings.fps = fps;
        syncControlsFromState();
        onSettingsChanged({ visualFrame: false });
      }
    });
  }

  el.fpsInput.addEventListener("change", () => {
    const parsed = Math.round(Number(el.fpsInput.value));
    state.settings.fps = Number.isFinite(parsed) ? clamp(parsed, 1, 120) : state.defaults.fps;
    syncControlsFromState();
    onSettingsChanged({ visualFrame: false });
  });

  el.grainSlider.addEventListener("input", () => {
    state.settings.grain = clamp(Number(el.grainSlider.value), 0, 2);
    el.grainValue.textContent = state.settings.grain.toFixed(2);
    onSettingsChanged({ visualFrame: true });
  });

  el.wearSlider.addEventListener("input", () => {
    state.settings.wear = clamp(Number(el.wearSlider.value), 0, 1);
    el.wearValue.textContent = state.settings.wear.toFixed(2);
    onSettingsChanged({ visualFrame: true });
  });

  el.spliceFlashSelect.addEventListener("change", () => {
    state.settings.splice_flash = el.spliceFlashSelect.value;
    onSettingsChanged({ visualFrame: true });
  });

  el.resolutionSelect.addEventListener("change", () => {
    state.settings.resolution = el.resolutionSelect.value;
    onSettingsChanged({ visualFrame: true });
  });

  el.aspectSelect.addEventListener("change", () => {
    state.settings.aspect = el.aspectSelect.value;
    onSettingsChanged({ visualFrame: true });
  });

  el.borderToggle.addEventListener("change", () => {
    state.settings.border = el.borderToggle.checked;
    onSettingsChanged({ visualFrame: true });
  });

  el.audioSelect.addEventListener("change", () => {
    state.settings.audio = el.audioSelect.value;
    onSettingsChanged({ visualFrame: false });
  });

  el.crfSlider.addEventListener("input", () => {
    state.settings.crf = clamp(Math.round(Number(el.crfSlider.value)), 0, 51);
    el.crfValue.textContent = String(state.settings.crf);
    onSettingsChanged({ visualFrame: false });
  });

  el.resetDefaultsBtn.addEventListener("click", () => {
    state.settings = { ...state.defaults };
    const defaultPreset = state.presets.find((preset) => preset.stock === state.defaults.stock);
    if (defaultPreset && state.activeDecade !== "all" && defaultPreset.decade !== state.activeDecade) {
      state.activeDecade = "all";
      syncDecadeFilter();
    }
    syncControlsFromState();
    onSettingsChanged({ visualFrame: true });
  });

  el.renderFullBtn.addEventListener("click", () => {
    void startFullRender();
  });

  window.addEventListener("beforeunload", () => {
    revokeObjectUrls();
  });
}

async function bootstrap() {
  bindEvents();
  updateSplitPosition(50);

  try {
    const response = await fetch("/api/presets");
    if (!response.ok) {
      throw new Error(await extractApiError(response, "Could not load film stock presets"));
    }
    const data = await response.json();
    state.presets = Array.isArray(data.presets) ? data.presets : [];
    state.defaults = { ...FALLBACK_DEFAULTS, ...(data.defaults || {}) };
    state.settings = { ...state.defaults };

    const opts = data.options || {};
    if (Array.isArray(opts.supported_extensions) && opts.supported_extensions.length > 0) {
      el.fileInput.accept = opts.supported_extensions.join(",");
    }
    if (opts.preview_seconds_range) {
      const range = opts.preview_seconds_range;
      if (typeof range.min === "number") {
        el.previewDuration.min = String(range.min);
      }
      if (typeof range.max === "number") {
        el.previewDuration.max = String(range.max);
      }
      if (typeof range.default === "number") {
        state.previewDuration = range.default;
      }
    }

    state.decades = Array.isArray(data.options?.decades) ? data.options.decades : [];
    renderDecadeFilter();
    renderStockCards();
    syncControlsFromState();
  } catch (err) {
    showError(err instanceof Error ? err.message : "Failed to initialize Super 8 Studio.");
  }
}

void bootstrap();
