const SVG_NS = "http://www.w3.org/2000/svg";

const NODE_POSITIONS = {
  engineering_manager: { x: 350, y: 58 },
  business_analyst: { x: 160, y: 172 },
  tech_lead: { x: 485, y: 172 },
  senior_dev_1: { x: 64, y: 326 },
  senior_dev_2: { x: 178, y: 326 },
  junior_dev_1: { x: 292, y: 326 },
  junior_dev_2: { x: 406, y: 326 },
  devops_engineer: { x: 520, y: 326 },
  qa_review_loop: { x: 636, y: 326 },
};

const FILE_ICON_SVG = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>`;
const FOLDER_ICON_SVG = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>`;
const TOOL_ICON_SVG = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>`;

const state = {
  clientId: localStorage.getItem("crewforge_client_id") || `visitor-${Math.random().toString(36).slice(2, 10)}`,
  sessionId: localStorage.getItem("adk_session_id") || `session-${Math.random().toString(36).slice(2, 10)}`,
  theme: localStorage.getItem("adk_theme") || "dark",
  team: [],
  edges: [],
  teamMap: {},
  isStreaming: false,
  currentCode: "",
  activeFile: null,
  activeAgent: null,
  activeStartTs: null,
  selectedAgent: null,
  nodeStats: {},
  handoffs: [],
  inspectorExpanded: false,
  totalTokens: 0,
  totalCachedTokens: 0,
  byokKeys: {},
  providers: [],
  filesCache: [],
  presets: [],
  isEditingCode: false,
  previewLogTimer: null,
  lastPreviewLogs: "",
  settings: {
    active_provider: "google",
    dev_provider: "google",
    custom_base_url: "http://127.0.0.1:11434/v1",
    lead_model: "gemini-3.5-flash-lite",
    dev_model: "gemini-3.5-flash-lite",
    min_request_interval_sec: 4.2,
    hitl_enabled: false,
    docker_sandbox_enabled: false,
    active_preset: "software_dev",
  },
};
localStorage.setItem("crewforge_client_id", state.clientId);
localStorage.setItem("adk_session_id", state.sessionId);

// Inyecta automáticamente X-User-Id en todas las llamadas /api/* para aislar workspace y sesiones por visitante
const _nativeFetch = window.fetch.bind(window);
window.fetch = (input, init = {}) => {
  const url = typeof input === "string" ? input : input?.url || "";
  if (url.startsWith("/api/")) {
    const headers = new Headers(init.headers || {});
    if (!headers.has("X-User-Id")) headers.set("X-User-Id", state.clientId);
    return _nativeFetch(input, { ...init, headers });
  }
  return _nativeFetch(input, init);
};

const els = {
  layout: document.getElementById("workspaceLayout"),
  toggleSidebarBtn: document.getElementById("toggleSidebarBtn"),
  toggleInspectorBtn: document.getElementById("toggleInspectorBtn"),
  drawerBackdrop: document.getElementById("drawerBackdrop"),
  themeToggleBtn: document.getElementById("themeToggleBtn"),
  themeIconSun: document.getElementById("themeIconSun"),
  themeIconMoon: document.getElementById("themeIconMoon"),
  statusBadge: document.getElementById("statusBadge"),
  statusText: document.getElementById("statusText"),
  modelBadge: document.getElementById("modelBadge"),
  projectSelect: document.getElementById("projectSelect"),
  newProjectBtn: document.getElementById("newProjectBtn"),
  teamList: document.getElementById("teamList"),
  sessionList: document.getElementById("sessionList"),
  refreshSessionsBtn: document.getElementById("refreshSessionsBtn"),
  fileList: document.getElementById("fileList"),
  boardContainer: document.getElementById("boardContainer"),
  boardSummary: document.getElementById("boardSummary"),
  chatMessages: document.getElementById("chatMessages"),
  chatForm: document.getElementById("chatForm"),
  chatInput: document.getElementById("chatInput"),
  sendBtn: document.getElementById("sendBtn"),
  stopBtn: document.getElementById("stopBtn"),
  newSessionBtn: document.getElementById("newSessionBtn"),
  refreshFilesBtn: document.getElementById("refreshFilesBtn"),
  refreshBoardBtn: document.getElementById("refreshBoardBtn"),
  viewerFileName: document.getElementById("viewerFileName"),
  codeViewer: document.getElementById("codeViewer"),
  codeEditor: document.getElementById("codeEditor"),
  editCodeBtn: document.getElementById("editCodeBtn"),
  saveCodeBtn: document.getElementById("saveCodeBtn"),
  copyCodeBtn: document.getElementById("copyCodeBtn"),
  consoleOutputList: document.getElementById("consoleOutputList"),
  runPytestBtn: document.getElementById("runPytestBtn"),
  clearConsoleBtn: document.getElementById("clearConsoleBtn"),
  gitDiffViewer: document.getElementById("gitDiffViewer"),
  refreshDiffBtn: document.getElementById("refreshDiffBtn"),
  exportReportBtn: document.getElementById("exportReportBtn"),
  cmdPaletteBtn: document.getElementById("cmdPaletteBtn"),
  cmdPaletteModal: document.getElementById("cmdPaletteModal"),
  cmdSearchInput: document.getElementById("cmdSearchInput"),
  cmdResultList: document.getElementById("cmdResultList"),
  agentGraphSvg: document.getElementById("agentGraphSvg"),
  nodeDetailCard: document.getElementById("nodeDetailCard"),
  handoffLog: document.getElementById("handoffLog"),
  handoffCount: document.getElementById("handoffCount"),
  liveFlowState: document.getElementById("liveFlowState"),
  tokenSummaryPill: document.getElementById("tokenSummaryPill"),
  resetGraphBtn: document.getElementById("resetGraphBtn"),
  inspectorPanel: document.getElementById("inspectorPanel"),
  splitHandle: document.getElementById("splitHandle"),
  expandInspectorBtn: document.getElementById("expandInspectorBtn"),
  settingsBtn: document.getElementById("settingsBtn"),
  settingsModal: document.getElementById("settingsModal"),
  closeSettingsBtn: document.getElementById("closeSettingsBtn"),
  cancelSettingsBtn: document.getElementById("cancelSettingsBtn"),
  settingsForm: document.getElementById("settingsForm"),
  leadModelInput: document.getElementById("leadModelInput"),
  devModelInput: document.getElementById("devModelInput"),
  intervalInput: document.getElementById("intervalInput"),
  providerSelect: document.getElementById("providerSelect"),
  devProviderSelect: document.getElementById("devProviderSelect"),
  customBaseUrlRow: document.getElementById("customBaseUrlRow"),
  customBaseUrlInput: document.getElementById("customBaseUrlInput"),
  byokLabel: document.getElementById("byokLabel"),
  presetSelect: document.getElementById("presetSelect"),
  hitlCheckbox: document.getElementById("hitlCheckbox"),
  dockerSandboxCheckbox: document.getElementById("dockerSandboxCheckbox"),
  byokInput: document.getElementById("byokInput"),
  memoryInput: document.getElementById("memoryInput"),
  addMemoryBtn: document.getElementById("addMemoryBtn"),
  memoryList: document.getElementById("memoryList"),
  runPreviewBtn: document.getElementById("runPreviewBtn"),
  stopPreviewBtn: document.getElementById("stopPreviewBtn"),
  verifyHarnessBtn: document.getElementById("verifyHarnessBtn"),
  createCheckpointBtn: document.getElementById("createCheckpointBtn"),
  openPreviewLink: document.getElementById("openPreviewLink"),
  previewEmpty: document.getElementById("previewEmpty"),
  previewIframe: document.getElementById("previewIframe"),
  previewLogsPre: document.getElementById("previewLogsPre"),
  autoFixPreviewBtn: document.getElementById("autoFixPreviewBtn"),
  verifyCard: document.getElementById("verifyCard"),
  verifyBadge: document.getElementById("verifyBadge"),
  verifyList: document.getElementById("verifyList"),
  checkpointList: document.getElementById("checkpointList"),
  checkpointCount: document.getElementById("checkpointCount"),
  composerDropZone: document.getElementById("composerDropZone"),
  uploadFileBtn: document.getElementById("uploadFileBtn"),
  fileUploadInput: document.getElementById("fileUploadInput"),
  deployBtn: document.getElementById("deployBtn"),
  deployModal: document.getElementById("deployModal"),
  closeDeployBtn: document.getElementById("closeDeployBtn"),
  cloudRunCmdPre: document.getElementById("cloudRunCmdPre"),
  githubCmdPre: document.getElementById("githubCmdPre"),
  copyCloudRunBtn: document.getElementById("copyCloudRunBtn"),
  copyGithubCmdBtn: document.getElementById("copyGithubCmdBtn"),
};

async function init() {
  applyTheme(state.theme);
  await Promise.all([
    loadStatus(),
    loadProviders(),
    loadPresets(),
    loadMemories(),
    loadProjects(),
    loadTeam(),
    loadSessions(),
    loadFiles(),
    loadBoard(),
    loadGitDiff(),
    loadCheckpoints(),
    loadPreviewStatus(),
  ]);
  bindEvents();
}

function applyTheme(theme) {
  state.theme = theme === "light" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", state.theme);
  localStorage.setItem("adk_theme", state.theme);
  els.themeIconSun.classList.toggle("hidden", state.theme === "dark");
  els.themeIconMoon.classList.toggle("hidden", state.theme === "light");
}

function bindEvents() {
  els.themeToggleBtn.addEventListener("click", () => {
    applyTheme(state.theme === "dark" ? "light" : "dark");
  });

  const closeDrawers = () => {
    els.layout.classList.remove("sidebar-open", "inspector-open");
    els.drawerBackdrop.classList.add("hidden");
  };

  els.toggleSidebarBtn.addEventListener("click", () => {
    if (window.innerWidth <= 900) {
      const opening = !els.layout.classList.contains("sidebar-open");
      closeDrawers();
      if (opening) {
        els.layout.classList.add("sidebar-open");
        els.drawerBackdrop.classList.remove("hidden");
      }
    } else {
      els.layout.classList.toggle("sidebar-collapsed");
    }
  });

  els.toggleInspectorBtn.addEventListener("click", () => {
    const opening = !els.layout.classList.contains("inspector-open");
    closeDrawers();
    if (opening) {
      els.layout.classList.add("inspector-open");
      els.drawerBackdrop.classList.remove("hidden");
    }
  });

  els.drawerBackdrop.addEventListener("click", closeDrawers);
  window.addEventListener("resize", () => {
    if (window.innerWidth > 1024) closeDrawers();
  });

  els.chatForm.addEventListener("submit", onSendMessage);
  els.chatInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      els.chatForm.requestSubmit();
    }
  });
  els.chatInput.addEventListener("input", () => {
    els.chatInput.style.height = "auto";
    els.chatInput.style.height = `${Math.min(els.chatInput.scrollHeight, 140)}px`;
  });

  els.stopBtn.addEventListener("click", async () => {
    if (!state.isStreaming) return;
    els.stopBtn.disabled = true;
    els.stopBtn.textContent = "Deteniendo…";
    await fetch("/api/chat/stop", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: state.sessionId }),
    });
  });

  document.querySelectorAll(".prompt-card").forEach((card) => {
    card.addEventListener("click", () => {
      els.chatInput.value = card.dataset.prompt;
      els.chatInput.dispatchEvent(new Event("input"));
      els.chatInput.focus();
    });
  });

  els.projectSelect.addEventListener("change", () => selectProject(els.projectSelect.value));
  els.newProjectBtn.addEventListener("click", async () => {
    const name = prompt("Nombre del nuevo proyecto (ej. habitos-api):");
    if (!name || !name.trim()) return;
    await selectProject(name.trim());
  });

  els.refreshFilesBtn.addEventListener("click", loadFiles);
  els.refreshBoardBtn.addEventListener("click", loadBoard);
  els.refreshSessionsBtn.addEventListener("click", loadSessions);
  els.refreshDiffBtn.addEventListener("click", loadGitDiff);
  els.clearConsoleBtn.addEventListener("click", () => {
    els.consoleOutputList.innerHTML = `<div class="empty-state">Consola limpia.</div>`;
  });

  // Ejecutar pytest directo desde la Consola
  els.runPytestBtn.addEventListener("click", runQuickPytest);

  // Exportar Reporte Ejecutivo (.md)
  els.exportReportBtn.addEventListener("click", downloadExecutiveReport);

  // Editor de código en vivo
  els.editCodeBtn.addEventListener("click", () => {
    if (!state.activeFile) return;
    state.isEditingCode = !state.isEditingCode;
    els.codeViewer.classList.toggle("hidden", state.isEditingCode);
    els.codeEditor.classList.toggle("hidden", !state.isEditingCode);
    els.saveCodeBtn.classList.toggle("hidden", !state.isEditingCode);
    els.editCodeBtn.textContent = state.isEditingCode ? "Cancelar" : "Editar";
    if (state.isEditingCode) {
      els.codeEditor.value = state.currentCode;
      els.codeEditor.focus();
    }
  });

  els.saveCodeBtn.addEventListener("click", saveEditedFile);
  els.codeEditor.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
      e.preventDefault();
      saveEditedFile();
    }
  });

  // Paleta de comandos Ctrl+K
  els.cmdPaletteBtn.addEventListener("click", openCmdPalette);
  els.cmdPaletteModal.addEventListener("click", (e) => {
    if (e.target === els.cmdPaletteModal) closeCmdPalette();
  });
  els.cmdSearchInput.addEventListener("input", renderCmdResults);
  window.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      if (els.cmdPaletteModal.classList.contains("hidden")) openCmdPalette();
      else closeCmdPalette();
    } else if (e.key === "Escape" && !els.cmdPaletteModal.classList.contains("hidden")) {
      closeCmdPalette();
    }
  });

  // Harness estilo Replit: Preview, Verify, Checkpoints y Auto-Fix
  els.runPreviewBtn.addEventListener("click", startLivePreview);
  els.stopPreviewBtn.addEventListener("click", stopLivePreview);
  els.verifyHarnessBtn.addEventListener("click", runHarnessVerify);
  els.createCheckpointBtn.addEventListener("click", createManualCheckpoint);
  els.autoFixPreviewBtn.addEventListener("click", () => {
    const snippet = (state.lastPreviewLogs || "").slice(-1500);
    els.chatInput.value = `El Live Preview falló o mostró estos logs/errores. Diagnostica y corrige el problema, luego verifica con verify_project:\n\`\`\`\n${snippet}\n\`\`\``;
    els.chatInput.dispatchEvent(new Event("input"));
    els.chatForm.requestSubmit();
  });

  // Subida de archivos (Botón + Drag & Drop)
  els.uploadFileBtn.addEventListener("click", () => els.fileUploadInput.click());
  els.fileUploadInput.addEventListener("change", () => {
    const f = els.fileUploadInput.files?.[0];
    if (f) uploadContextFile(f);
    els.fileUploadInput.value = "";
  });
  els.composerDropZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    els.composerDropZone.classList.add("drag-over");
  });
  els.composerDropZone.addEventListener("dragleave", () => {
    els.composerDropZone.classList.remove("drag-over");
  });
  els.composerDropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    els.composerDropZone.classList.remove("drag-over");
    const f = e.dataTransfer?.files?.[0];
    if (f) uploadContextFile(f);
  });

  // Modal de Deploy (GitHub + Cloud Run)
  const closeDeploy = () => els.deployModal.classList.add("hidden");
  els.deployBtn.addEventListener("click", openDeployModal);
  els.closeDeployBtn.addEventListener("click", closeDeploy);
  els.deployModal.addEventListener("click", (e) => {
    if (e.target === els.deployModal) closeDeploy();
  });
  els.copyCloudRunBtn.addEventListener("click", async () => {
    await navigator.clipboard.writeText(els.cloudRunCmdPre.textContent || "");
    els.copyCloudRunBtn.textContent = "Copiado";
    setTimeout(() => (els.copyCloudRunBtn.textContent = "Copiar"), 1400);
  });
  els.copyGithubCmdBtn.addEventListener("click", async () => {
    await navigator.clipboard.writeText(els.githubCmdPre.textContent || "");
    els.copyGithubCmdBtn.textContent = "Copiado";
    setTimeout(() => (els.copyGithubCmdBtn.textContent = "Copiar"), 1400);
  });

  // Cambio de proveedor en el modal de Ajustes
  els.providerSelect.addEventListener("change", () => {
    const pid = els.providerSelect.value;
    const prov = state.providers.find((p) => p.id === pid);
    els.customBaseUrlRow.classList.toggle("hidden", pid !== "custom");
    if (prov) {
      els.leadModelInput.value = prov.default_model;
      if (els.devProviderSelect.value === "same") {
        els.devModelInput.value = prov.default_model;
      }
      els.byokLabel.textContent = `API Key temporal (${prov.env_var} — solo navegador)`;
      els.byokInput.value = state.byokKeys[pid] || "";
    }
  });

  // Memoria a largo plazo en Ajustes
  els.addMemoryBtn.addEventListener("click", async () => {
    const val = els.memoryInput.value.trim();
    if (!val) return;
    await fetch("/api/memories", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ category: "preferencia", content: val }),
    });
    els.memoryInput.value = "";
    loadMemories();
  });

  els.newSessionBtn.addEventListener("click", async () => {
    const res = await fetch("/api/session/new", { method: "POST" });
    const data = await res.json();
    state.sessionId = data.session_id;
    localStorage.setItem("adk_session_id", state.sessionId);
    els.chatMessages.innerHTML = "";
    appendSystemMessage("Nueva sesión iniciada (SQLite).");
    resetGraphState();
  });

  els.resetGraphBtn.addEventListener("click", resetGraphState);

  els.expandInspectorBtn.addEventListener("click", () => {
    state.inspectorExpanded = !state.inspectorExpanded;
    els.inspectorPanel.style.width = state.inspectorExpanded ? "62vw" : "440px";
  });

  // Drag-to-resize del inspector derecho
  let isDragging = false;
  els.splitHandle.addEventListener("mousedown", () => {
    isDragging = true;
    els.splitHandle.classList.add("dragging");
    document.body.style.userSelect = "none";
  });
  window.addEventListener("mousemove", (e) => {
    if (!isDragging) return;
    const width = Math.max(300, Math.min(window.innerWidth * 0.72, window.innerWidth - e.clientX));
    els.inspectorPanel.style.width = `${width}px`;
  });
  window.addEventListener("mouseup", () => {
    if (!isDragging) return;
    isDragging = false;
    els.splitHandle.classList.remove("dragging");
    document.body.style.userSelect = "";
  });

  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => switchTab(tab.dataset.tab));
  });

  els.copyCodeBtn.addEventListener("click", async () => {
    if (!state.currentCode) return;
    await navigator.clipboard.writeText(state.currentCode);
    els.copyCodeBtn.textContent = "Copiado";
    setTimeout(() => (els.copyCodeBtn.textContent = "Copiar"), 1400);
  });

  // Clic en el pill de estado abre Ajustes para configurar BYOK
  els.statusBadge.style.cursor = "pointer";
  els.statusBadge.addEventListener("click", () => els.settingsBtn.click());

  // Modal de ajustes
  const closeModal = () => els.settingsModal.classList.add("hidden");
  els.settingsBtn.addEventListener("click", () => {
    const pid = state.settings.active_provider || "google";
    els.providerSelect.value = pid;
    els.devProviderSelect.value =
      state.settings.dev_provider && state.settings.dev_provider !== pid
        ? state.settings.dev_provider
        : "same";
    els.customBaseUrlRow.classList.toggle("hidden", pid !== "custom");
    els.customBaseUrlInput.value = state.settings.custom_base_url || "http://127.0.0.1:11434/v1";
    const prov = state.providers.find((p) => p.id === pid);
    if (prov) {
      els.byokLabel.textContent = `API Key temporal (${prov.env_var} — solo navegador)`;
    }
    els.byokInput.value = state.byokKeys[pid] || "";
    els.leadModelInput.value = state.settings.lead_model;
    els.devModelInput.value = state.settings.dev_model;
    els.intervalInput.value = String(state.settings.min_request_interval_sec);
    els.presetSelect.value = state.settings.active_preset || "software_dev";
    els.hitlCheckbox.checked = Boolean(state.settings.hitl_enabled);
    els.dockerSandboxCheckbox.checked = Boolean(state.settings.docker_sandbox_enabled);
    loadMemories();
    els.settingsModal.classList.remove("hidden");
  });
  els.closeSettingsBtn.addEventListener("click", closeModal);
  els.cancelSettingsBtn.addEventListener("click", closeModal);
  els.settingsModal.addEventListener("click", (e) => {
    if (e.target === els.settingsModal) closeModal();
  });
  els.settingsForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const chosenProvider = els.providerSelect.value || "google";
    const chosenDevProvider = els.devProviderSelect.value || "same";
    const body = {
      provider: chosenProvider,
      dev_provider: chosenDevProvider,
      lead_model: els.leadModelInput.value.trim(),
      dev_model: els.devModelInput.value.trim(),
      min_request_interval_sec: parseFloat(els.intervalInput.value || "0"),
      hitl_enabled: els.hitlCheckbox.checked,
      docker_sandbox_enabled: els.dockerSandboxCheckbox.checked,
      preset: els.presetSelect.value,
    };
    if (chosenProvider === "custom" || chosenDevProvider === "custom") {
      body.custom_base_url = els.customBaseUrlInput.value.trim();
    }
    const res = await fetch("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) {
      appendErrorMessage(data.detail || data.message || "Error al guardar los ajustes.");
      return;
    }
    state.settings = {
      active_provider: data.active_provider || chosenProvider,
      dev_provider: data.dev_provider || chosenProvider,
      custom_base_url: data.custom_base_url || els.customBaseUrlInput.value.trim(),
      lead_model: data.lead_model,
      dev_model: data.dev_model,
      min_request_interval_sec: data.min_request_interval_sec,
      hitl_enabled: Boolean(data.hitl_enabled),
      docker_sandbox_enabled: Boolean(data.docker_sandbox_enabled),
      active_preset: data.active_preset || "software_dev",
    };
    const keyVal = els.byokInput.value.trim();
    if (keyVal) {
      state.byokKeys[chosenProvider] = keyVal;
    } else {
      delete state.byokKeys[chosenProvider];
    }
    if (keyVal) {
      els.statusText.textContent = `BYOK · ${chosenProvider}`;
      els.statusBadge.className = "status-pill ok";
    } else {
      loadStatus();
    }
    els.modelBadge.textContent = data.lead_model;
    closeModal();
    appendSystemMessage(
      `Ajustes guardados: ${chosenProvider} / ${data.lead_model} · pausa ${data.min_request_interval_sec}s · HITL ${data.hitl_enabled ? "ON" : "OFF"}.`
    );
  });
}

function switchTab(tabName) {
  document.querySelectorAll(".tab").forEach((t) => {
    t.classList.toggle("active", t.dataset.tab === tabName);
  });
  document.querySelectorAll(".tab-pane").forEach((c) => {
    c.classList.toggle("active", c.id === `tab-${tabName}`);
  });
}

async function loadStatus() {
  try {
    const res = await fetch("/api/status");
    const data = await res.json();
    state.settings = {
      active_provider: data.active_provider || "google",
      dev_provider: data.dev_provider || data.active_provider || "google",
      custom_base_url: data.custom_base_url || "http://127.0.0.1:11434/v1",
      lead_model: data.lead_model,
      dev_model: data.dev_model,
      min_request_interval_sec: data.min_request_interval_sec ?? 4.2,
      hitl_enabled: Boolean(data.hitl_enabled),
      docker_sandbox_enabled: Boolean(data.docker_sandbox_enabled),
      active_preset: data.active_preset || "software_dev",
    };
    const activeProv = state.settings.active_provider;
    const hasByok = Boolean(state.byokKeys[activeProv]);
    els.modelBadge.textContent = data.lead_model;
    if (data.api_key_configured || hasByok) {
      els.statusText.textContent = hasByok ? `BYOK · ${activeProv}` : `Listo · ${activeProv}`;
      els.statusBadge.className = "status-pill ok";
    } else {
      els.statusText.textContent = "Configurar API Key";
      els.statusBadge.className = "status-pill warn";
    }
  } catch {
    els.statusText.textContent = "Sin conexión";
    els.statusBadge.className = "status-pill warn";
  }
}

async function loadProjects() {
  const res = await fetch("/api/projects");
  const data = await res.json();
  renderProjectOptions(data.projects || ["default"], data.active || "default");
}

function renderProjectOptions(projects, active) {
  els.projectSelect.innerHTML = projects
    .map(
      (p) => `<option value="${escapeHtml(p)}" ${p === active ? "selected" : ""}>${escapeHtml(p)}</option>`
    )
    .join("");
}

async function selectProject(name) {
  const res = await fetch("/api/projects/select", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
  const data = await res.json();
  renderProjectOptions(data.projects, data.active);
  state.activeFile = null;
  await Promise.all([loadFiles(), loadBoard(), loadGitDiff(), loadCheckpoints()]);
  appendSystemMessage(`Proyecto activo: ${data.active}`);
}

async function loadTeam() {
  const res = await fetch("/api/team");
  const data = await res.json();
  state.team = data.team || [];
  state.edges = data.edges || [];
  state.teamMap = Object.fromEntries(state.team.map((a) => [a.id, a]));
  state.team.forEach((a) => {
    state.nodeStats[a.id] = {
      ops: 0,
      activeMs: 0,
      tokens: 0,
      cachedTokens: 0,
      status: "esperando",
      lastAction: "Sin actividad",
    };
  });

  els.teamList.innerHTML = state.team
    .map(
      (agent) => `
      <li class="agent-row" data-agent="${agent.id}" style="--agent-color: ${agent.color}" title="${escapeHtml(agent.specialty)}">
        <span class="agent-row-left">
          <span class="agent-dot"></span>
          <span class="agent-label">${escapeHtml(agent.label)}</span>
        </span>
        <span class="agent-short">${escapeHtml(agent.short)}</span>
      </li>
    `
    )
    .join("");

  document.querySelectorAll(".agent-row").forEach((row) => {
    row.addEventListener("click", () => {
      switchTab("graph");
      selectGraphNode(row.dataset.agent);
      if (window.innerWidth <= 1024) {
        els.layout.classList.remove("sidebar-open");
        els.layout.classList.add("inspector-open");
        els.drawerBackdrop.classList.remove("hidden");
      }
    });
  });

  renderGraph();
}

function renderGraph() {
  const svg = els.agentGraphSvg;
  svg.innerHTML = "";

  const defs = document.createElementNS(SVG_NS, "defs");
  defs.innerHTML = `
    <filter id="activeGlow" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="3.5" result="blur" />
      <feMerge>
        <feMergeNode in="blur" />
        <feMergeNode in="SourceGraphic" />
      </feMerge>
    </filter>
  `;
  svg.appendChild(defs);

  const edgeLayer = document.createElementNS(SVG_NS, "g");
  edgeLayer.setAttribute("id", "graphEdgeLayer");
  state.edges.forEach((edge) => {
    const p1 = NODE_POSITIONS[edge.from];
    const p2 = NODE_POSITIONS[edge.to];
    if (!p1 || !p2) return;
    const midY = (p1.y + p2.y) / 2;
    const d = `M ${p1.x} ${p1.y + 23} C ${p1.x} ${midY}, ${p2.x} ${midY}, ${p2.x} ${p2.y - 25}`;
    const path = document.createElementNS(SVG_NS, "path");
    path.setAttribute("d", d);
    path.setAttribute("class", "graph-edge");
    path.dataset.from = edge.from;
    path.dataset.to = edge.to;
    edgeLayer.appendChild(path);
  });
  svg.appendChild(edgeLayer);

  const dynamicEdge = document.createElementNS(SVG_NS, "path");
  dynamicEdge.setAttribute("id", "dynamicHandoffEdge");
  dynamicEdge.setAttribute("class", "graph-edge active");
  dynamicEdge.style.display = "none";
  svg.appendChild(dynamicEdge);

  const particleLayer = document.createElementNS(SVG_NS, "g");
  particleLayer.setAttribute("id", "particleLayer");
  svg.appendChild(particleLayer);

  const nodeLayer = document.createElementNS(SVG_NS, "g");
  nodeLayer.setAttribute("id", "graphNodeLayer");

  state.team.forEach((agent) => {
    const pos = NODE_POSITIONS[agent.id];
    if (!pos) return;
    const g = document.createElementNS(SVG_NS, "g");
    g.setAttribute("class", "graph-node");
    g.setAttribute("transform", `translate(${pos.x}, ${pos.y})`);
    g.dataset.agent = agent.id;

    const pulse = document.createElementNS(SVG_NS, "circle");
    pulse.setAttribute("r", "23");
    pulse.setAttribute("class", "node-pulse");
    pulse.setAttribute("stroke", agent.color);

    const ring = document.createElementNS(SVG_NS, "circle");
    ring.setAttribute("r", "21");
    ring.setAttribute("class", "node-ring");
    ring.dataset.color = agent.color;

    const shortText = document.createElementNS(SVG_NS, "text");
    shortText.setAttribute("class", "node-short");
    shortText.textContent = agent.short;

    const countBg = document.createElementNS(SVG_NS, "rect");
    countBg.setAttribute("x", "12");
    countBg.setAttribute("y", "-24");
    countBg.setAttribute("width", "20");
    countBg.setAttribute("height", "14");
    countBg.setAttribute("rx", "7");
    countBg.setAttribute("class", "node-count-bg");

    const countText = document.createElementNS(SVG_NS, "text");
    countText.setAttribute("x", "22");
    countText.setAttribute("y", "-17");
    countText.setAttribute("class", "node-count-text");
    countText.textContent = "0";

    const label = document.createElementNS(SVG_NS, "text");
    label.setAttribute("y", "35");
    label.setAttribute("class", "node-label");
    label.textContent = agent.label.replace("Engineering ", "Eng. ").replace(" (Auto)", "");

    const statusBg = document.createElementNS(SVG_NS, "rect");
    statusBg.setAttribute("x", "-45");
    statusBg.setAttribute("y", "44");
    statusBg.setAttribute("width", "90");
    statusBg.setAttribute("height", "16");
    statusBg.setAttribute("rx", "8");
    statusBg.setAttribute("class", "node-status-bg");

    const statusText = document.createElementNS(SVG_NS, "text");
    statusText.setAttribute("y", "52");
    statusText.setAttribute("class", "node-status-text");
    statusText.textContent = "esperando";

    g.append(pulse, ring, shortText, countBg, countText, label, statusBg, statusText);
    g.addEventListener("click", () => selectGraphNode(agent.id));
    nodeLayer.appendChild(g);
  });

  svg.appendChild(nodeLayer);
}

function spawnParticle(pathD, color = "#38bdf8") {
  const layer = document.getElementById("particleLayer");
  if (!layer) return;
  const circle = document.createElementNS(SVG_NS, "circle");
  circle.setAttribute("r", "4.5");
  circle.setAttribute("fill", color);
  circle.setAttribute("filter", "url(#activeGlow)");

  const anim = document.createElementNS(SVG_NS, "animateMotion");
  anim.setAttribute("dur", "0.7s");
  anim.setAttribute("repeatCount", "1");
  anim.setAttribute("path", pathD);
  circle.appendChild(anim);
  layer.appendChild(circle);
  setTimeout(() => circle.remove(), 750);
}

function updateNodeVisual(agentId) {
  const g = els.agentGraphSvg.querySelector(`.graph-node[data-agent="${agentId}"]`);
  if (!g) return;
  const stats = state.nodeStats[agentId];
  const isActive = state.activeAgent === agentId;
  const isSelected = state.selectedAgent === agentId;
  g.classList.toggle("active", isActive);
  g.classList.toggle("selected", isSelected);

  const ring = g.querySelector(".node-ring");
  if (ring) {
    ring.style.stroke = isActive || isSelected ? ring.dataset.color : "";
    ring.setAttribute("filter", isActive ? "url(#activeGlow)" : "");
  }
  const statusEl = g.querySelector(".node-status-text");
  if (statusEl && stats) statusEl.textContent = stats.status.slice(0, 13);
  const countEl = g.querySelector(".node-count-text");
  if (countEl && stats) countEl.textContent = String(stats.ops);

  const row = els.teamList.querySelector(`.agent-row[data-agent="${agentId}"]`);
  if (row) {
    row.classList.toggle("active", isActive);
    row.classList.toggle("selected", isSelected);
  }

  if (isSelected) renderNodeDetail(agentId);
}

function selectGraphNode(agentId) {
  state.selectedAgent = agentId;
  state.team.forEach((a) => updateNodeVisual(a.id));
  renderNodeDetail(agentId);
}

function renderNodeDetail(agentId) {
  const agent = state.teamMap[agentId];
  const stats = state.nodeStats[agentId];
  if (!agent || !stats) return;
  const sec = (stats.activeMs / 1000).toFixed(1);
  const cachePct = stats.tokens > 0 ? Math.round((stats.cachedTokens / stats.tokens) * 100) : 0;
  els.nodeDetailCard.innerHTML = `
    <div class="detail-title">
      <span><span class="handoff-dot" style="background:${agent.color}"></span> ${escapeHtml(agent.label)}</span>
      <span class="section-meta">${stats.ops} ops · ${sec}s · ${stats.tokens} tok</span>
    </div>
    <div class="detail-desc">
      ${escapeHtml(agent.specialty)}<br />
      Última actividad: ${escapeHtml(stats.lastAction)} · Caché: ${cachePct}%
    </div>
  `;
}

function setActiveAgent(agentId, statusText = "trabajando") {
  const prev = state.activeAgent;
  if (prev && state.activeStartTs && state.nodeStats[prev]) {
    state.nodeStats[prev].activeMs += Date.now() - state.activeStartTs;
  }
  if (prev && prev !== agentId && state.nodeStats[prev]) {
    state.nodeStats[prev].status = "listo";
  }

  state.activeAgent = agentId;
  state.activeStartTs = agentId ? Date.now() : null;
  if (agentId && state.nodeStats[agentId]) {
    state.nodeStats[agentId].status = statusText;
  }

  if (prev) updateNodeVisual(prev);
  if (agentId) updateNodeVisual(agentId);

  if (agentId) {
    const agent = state.teamMap[agentId];
    els.liveFlowState.textContent = `Activo · ${agent ? agent.short : agentId}`;
    els.liveFlowState.className = "flow-pill live";
  } else {
    els.liveFlowState.textContent = "En espera";
    els.liveFlowState.className = "flow-pill";
  }
}

function recordNodeAction(agentId, toolName) {
  if (!state.nodeStats[agentId]) return;
  state.nodeStats[agentId].ops += 1;
  state.nodeStats[agentId].status = toolName;
  state.nodeStats[agentId].lastAction = toolName;
  updateNodeVisual(agentId);
}

function animateHandoff(fromId, toId) {
  if (!fromId || !toId || fromId === toId) return;

  const p1 = NODE_POSITIONS[fromId];
  const p2 = NODE_POSITIONS[toId];
  const edges = els.agentGraphSvg.querySelectorAll("#graphEdgeLayer .graph-edge");
  let matchedEdge = null;
  edges.forEach((edge) => {
    edge.classList.remove("active");
    const match =
      (edge.dataset.from === fromId && edge.dataset.to === toId) ||
      (edge.dataset.from === toId && edge.dataset.to === fromId);
    if (match) {
      matchedEdge = edge;
      edge.classList.add("active", "visited");
    }
  });

  const dynamicEdge = document.getElementById("dynamicHandoffEdge");
  let particlePath = null;
  if (p1 && p2) {
    const midY = (p1.y + p2.y) / 2;
    particlePath = `M ${p1.x} ${p1.y} C ${p1.x} ${midY}, ${p2.x} ${midY}, ${p2.x} ${p2.y}`;
  }

  if (!matchedEdge && particlePath && dynamicEdge) {
    dynamicEdge.setAttribute("d", particlePath);
    dynamicEdge.style.display = "block";
  } else if (dynamicEdge) {
    dynamicEdge.style.display = "none";
  }

  if (particlePath) {
    const toAgent = state.teamMap[toId];
    spawnParticle(particlePath, toAgent ? toAgent.color : "#38bdf8");
  }

  const timeStr = new Date().toTimeString().slice(0, 8);
  const last = state.handoffs[0];
  if (!last || last.from !== fromId || last.to !== toId || Date.now() - last.ts > 1200) {
    state.handoffs.unshift({ from: fromId, to: toId, time: timeStr, ts: Date.now() });
    renderHandoffLog();
  }
}

function renderHandoffLog() {
  els.handoffCount.textContent = String(state.handoffs.length);
  if (!state.handoffs.length) {
    els.handoffLog.innerHTML = `<li class="empty-state">Sin traspasos registrados todavía.</li>`;
    return;
  }
  els.handoffLog.innerHTML = state.handoffs
    .slice(0, 30)
    .map((h) => {
      const aFrom = state.teamMap[h.from] || { short: h.from, color: "#6366f1" };
      const aTo = state.teamMap[h.to] || { short: h.to, color: "#06b6d4" };
      return `
        <li class="handoff-item">
          <span class="handoff-route">
            <span class="handoff-dot" style="background:${aFrom.color}"></span>
            <span>${escapeHtml(aFrom.short)}</span>
            <span style="color:var(--text-tertiary)">→</span>
            <span class="handoff-dot" style="background:${aTo.color}"></span>
            <span>${escapeHtml(aTo.short)}</span>
          </span>
          <span class="handoff-time">${h.time}</span>
        </li>
      `;
    })
    .join("");
}

function resetGraphState() {
  state.handoffs = [];
  state.activeAgent = null;
  state.activeStartTs = null;
  state.totalTokens = 0;
  state.totalCachedTokens = 0;
  updateTokenSummaryPill();
  state.team.forEach((a) => {
    state.nodeStats[a.id] = {
      ops: 0,
      activeMs: 0,
      tokens: 0,
      cachedTokens: 0,
      status: "esperando",
      lastAction: "Sin actividad",
    };
  });
  els.agentGraphSvg.querySelectorAll(".graph-edge").forEach((e) => e.classList.remove("active", "visited"));
  const dynamicEdge = document.getElementById("dynamicHandoffEdge");
  if (dynamicEdge) dynamicEdge.style.display = "none";
  state.team.forEach((a) => updateNodeVisual(a.id));
  setActiveAgent(null);
  renderHandoffLog();
}

async function loadFiles() {
  try {
    const res = await fetch("/api/files");
    const data = await res.json();
    const entries = (data.entries || []).filter((e) => e !== ".gitkeep");
    state.filesCache = entries.filter((e) => !e.endsWith("/"));
    if (!entries.length) {
      els.fileList.innerHTML = `<div class="empty-state">Sin archivos todavía.</div>`;
      return;
    }
    els.fileList.innerHTML = "";
    entries.forEach((entry) => {
      const div = document.createElement("div");
      const isDir = entry.endsWith("/");
      div.className = `file-item ${isDir ? "dir" : ""} ${state.activeFile === entry ? "active" : ""}`;
      div.innerHTML = `${isDir ? FOLDER_ICON_SVG : FILE_ICON_SVG}<span>${escapeHtml(entry)}</span>`;
      div.title = entry;
      if (!isDir) {
        div.addEventListener("click", () => openFile(entry));
      }
      els.fileList.appendChild(div);
    });
  } catch {
    els.fileList.innerHTML = `<div class="empty-state">Error cargando archivos.</div>`;
  }
}

async function openFile(path) {
  state.activeFile = path;
  loadFiles();
  switchTab("viewer");
  if (window.innerWidth <= 1024) {
    els.layout.classList.remove("sidebar-open");
    els.layout.classList.add("inspector-open");
    els.drawerBackdrop.classList.remove("hidden");
  }
  els.viewerFileName.textContent = path;
  els.codeViewer.innerHTML = `<div class="empty-state">Cargando…</div>`;
  try {
    const res = await fetch(`/api/file?path=${encodeURIComponent(path)}`);
    const data = await res.json();
    if (data.status === "success") {
      state.currentCode = data.content || "";
      state.isEditingCode = false;
      els.codeViewer.classList.remove("hidden");
      els.codeEditor.classList.add("hidden");
      els.saveCodeBtn.classList.add("hidden");
      els.editCodeBtn.textContent = "Editar";
      els.editCodeBtn.classList.remove("hidden");
      renderCodeWithLineNumbers(state.currentCode);
      els.copyCodeBtn.classList.remove("hidden");
    } else {
      els.codeViewer.innerHTML = `<div class="empty-state">${escapeHtml(data.message || "Error")}</div>`;
      els.copyCodeBtn.classList.add("hidden");
      els.editCodeBtn.classList.add("hidden");
    }
  } catch (err) {
    els.codeViewer.innerHTML = `<div class="empty-state">Error: ${escapeHtml(err.message)}</div>`;
  }
}

function renderCodeWithLineNumbers(content) {
  if (!content) {
    els.codeViewer.innerHTML = `<div class="empty-state">(archivo vacío)</div>`;
    return;
  }
  const lines = content.split("\n");
  els.codeViewer.innerHTML = lines
    .map(
      (line, idx) =>
        `<div class="code-line"><span class="line-num">${idx + 1}</span><span class="line-text">${escapeHtml(line)}</span></div>`
    )
    .join("");
}

async function loadBoard() {
  try {
    const res = await fetch("/api/board");
    const data = await res.json();
    const tasks = data.tasks || [];
    const counts = { backlog: 0, in_progress: 0, in_review: 0, done: 0, blocked: 0 };
    tasks.forEach((t) => {
      if (counts[t.status] !== undefined) counts[t.status] += 1;
    });
    els.boardSummary.textContent = `${tasks.length} tareas · ${counts.in_progress} en curso · ${counts.done} listas`;

    if (!tasks.length) {
      els.boardContainer.innerHTML = `<div class="empty-state">Las tareas aparecerán aquí cuando el equipo empiece.</div>`;
      return;
    }
    els.boardContainer.innerHTML = tasks
      .map(
        (t) => `
        <div class="task-card ${escapeHtml(t.status)}">
          <div class="task-top">
            <span class="task-id">${escapeHtml(t.id)}</span>
            <span class="task-badge">${escapeHtml(t.status.replace("_", " "))}</span>
          </div>
          <div class="task-title">${escapeHtml(t.title)}</div>
          <div class="task-meta">${escapeHtml(t.assignee)} · prioridad ${escapeHtml(t.priority)}</div>
        </div>
      `
      )
      .join("");
  } catch {
    els.boardContainer.innerHTML = `<div class="empty-state">Error cargando el tablero.</div>`;
  }
}

async function onSendMessage(e) {
  e.preventDefault();
  if (state.isStreaming) return;
  const text = els.chatInput.value.trim();
  if (!text) return;

  const welcome = els.chatMessages.querySelector(".welcome-state");
  if (welcome) welcome.remove();

  els.chatInput.value = "";
  els.chatInput.style.height = "auto";
  appendUserMessage(text);
  state.isStreaming = true;
  els.sendBtn.disabled = true;
  els.stopBtn.classList.remove("hidden");
  els.stopBtn.disabled = false;
  els.stopBtn.textContent = "Detener";
  setActiveAgent("engineering_manager", "analizando");

  try {
    const activeProv = state.settings.active_provider || "google";
    const devProv = state.settings.dev_provider || activeProv;
    const headers = {
      "Content-Type": "application/json",
      "X-User-Id": state.clientId,
      "X-LLM-Provider": activeProv,
      "X-Dev-Provider": devProv,
    };
    if (state.byokKeys[activeProv]) headers["X-LLM-Api-Key"] = state.byokKeys[activeProv];
    if (state.byokKeys[devProv]) headers["X-Dev-Api-Key"] = state.byokKeys[devProv];
    if (activeProv === "custom" && state.settings.custom_base_url) {
      headers["X-LLM-Base-Url"] = state.settings.custom_base_url;
    }

    const response = await fetch("/api/chat/stream", {
      method: "POST",
      headers,
      body: JSON.stringify({ message: text, session_id: state.sessionId }),
    });

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const chunks = buffer.split("\n\n");
      buffer = chunks.pop() || "";

      for (const chunk of chunks) {
        const lines = chunk.split("\n");
        let eventType = "message";
        let dataStr = "";
        for (const line of lines) {
          if (line.startsWith("event:")) eventType = line.slice(6).trim();
          if (line.startsWith("data:")) dataStr += line.slice(5).trim();
        }
        if (!dataStr) continue;
        handleStreamEvent(eventType, JSON.parse(dataStr));
      }
    }
  } catch (err) {
    appendErrorMessage(`Error de conexión: ${err.message}`);
  } finally {
    state.isStreaming = false;
    els.sendBtn.disabled = false;
    els.stopBtn.classList.add("hidden");
    setActiveAgent(null);
    els.agentGraphSvg.querySelectorAll(".graph-edge.active").forEach((e) => e.classList.remove("active"));
    loadFiles();
    loadBoard();
    loadSessions();
    loadGitDiff();
    loadCheckpoints();
  }
}

function updateTokenSummaryPill() {
  const pct =
    state.totalTokens > 0
      ? Math.round((state.totalCachedTokens / state.totalTokens) * 100)
      : 0;
  els.tokenSummaryPill.textContent = `${state.totalTokens.toLocaleString()} tok${pct > 0 ? ` · ${pct}% caché` : ""}`;
}

async function loadSessions() {
  try {
    const res = await fetch("/api/sessions", {
      headers: { "X-User-Id": state.clientId },
    });
    const data = await res.json();
    const sessions = data.sessions || [];
    if (!sessions.length) {
      els.sessionList.innerHTML = `<li class="empty-state">Sin sesiones guardadas.</li>`;
      return;
    }
    els.sessionList.innerHTML = "";
    sessions.forEach((s) => {
      const li = document.createElement("li");
      li.className = `session-row ${s.session_id === state.sessionId ? "active" : ""}`;
      li.innerHTML = `
        <span class="session-preview" title="${escapeHtml(s.preview)}">${escapeHtml(s.preview)}</span>
        <button class="session-del" title="Eliminar sesión" aria-label="Eliminar">✕</button>
      `;
      li.querySelector(".session-preview").addEventListener("click", () => openSavedSession(s.session_id));
      li.querySelector(".session-del").addEventListener("click", async (e) => {
        e.stopPropagation();
        await fetch(`/api/sessions/${encodeURIComponent(s.session_id)}`, {
          method: "DELETE",
          headers: { "X-User-Id": state.clientId },
        });
        loadSessions();
      });
      els.sessionList.appendChild(li);
    });
  } catch {
    els.sessionList.innerHTML = `<li class="empty-state">Error cargando sesiones.</li>`;
  }
}

async function openSavedSession(sessionId) {
  const res = await fetch(`/api/sessions/${encodeURIComponent(sessionId)}`, {
    headers: { "X-User-Id": state.clientId },
  });
  const data = await res.json();
  if (data.status !== "success") return;
  state.sessionId = sessionId;
  localStorage.setItem("adk_session_id", sessionId);
  els.chatMessages.innerHTML = "";
  (data.messages || []).forEach((m) => {
    if (m.role === "user") appendUserMessage(m.text);
    else appendAgentMessage(m.agent, m.text);
  });
  loadSessions();
}

async function loadGitDiff() {
  try {
    const res = await fetch("/api/git/diff");
    const data = await res.json();
    const diffText = (data.stdout || "").trim();
    if (!diffText) {
      els.gitDiffViewer.innerHTML = `<div class="empty-state">Sin cambios Git pendientes.</div>`;
      return;
    }
    els.gitDiffViewer.innerHTML = diffText
      .split("\n")
      .map((line) => {
        let cls = "";
        if (line.startsWith("+") && !line.startsWith("+++")) cls = "add";
        else if (line.startsWith("-") && !line.startsWith("---")) cls = "del";
        else if (line.startsWith("@@")) cls = "hunk";
        return `<div class="diff-line ${cls}">${escapeHtml(line)}</div>`;
      })
      .join("");
  } catch {
    els.gitDiffViewer.innerHTML = `<div class="empty-state">Repositorio Git no inicializado.</div>`;
  }
}

function appendConsoleEntry(payload) {
  const empty = els.consoleOutputList.querySelector(".empty-state");
  if (empty) empty.remove();
  const ok = payload.exit_code === 0;
  const output = [payload.stdout, payload.stderr].filter(Boolean).join("\n").trim() || "(sin salida)";
  const card = document.createElement("div");
  card.className = "console-card";
  card.innerHTML = `
    <div class="console-card-head">
      <span class="console-cmd" title="${escapeHtml(payload.command)}">$ ${escapeHtml(payload.command)}</span>
      <span class="exit-badge ${ok ? "ok" : "fail"}">exit ${payload.exit_code}</span>
    </div>
    <pre>${escapeHtml(output.slice(0, 4000))}</pre>
  `;
  els.consoleOutputList.prepend(card);
}

function appendApprovalCard(payload) {
  const card = document.createElement("div");
  card.className = "hitl-card";
  card.innerHTML = `
    <div class="hitl-title">Aprobación requerida · ${escapeHtml(payload.agent)} → ${escapeHtml(payload.tool)}</div>
    <pre>${escapeHtml(JSON.stringify(payload.args, null, 2))}</pre>
    <div class="hitl-controls">
      <input type="text" class="hitl-feedback" placeholder="Comentario opcional si rechazas…" />
      <button type="button" class="btn-stop hitl-reject">Rechazar</button>
      <button type="button" class="btn-solid hitl-approve">Aprobar</button>
    </div>
  `;
  const feedbackInput = card.querySelector(".hitl-feedback");
  const resolve = async (approved) => {
    card.querySelectorAll("button, input").forEach((el) => (el.disabled = true));
    await fetch(`/api/approvals/${encodeURIComponent(payload.approval_id)}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ approved, feedback: feedbackInput.value.trim() }),
    });
    card.querySelector(".hitl-title").textContent = approved
      ? `Aprobado · ${payload.tool}`
      : `Rechazado · ${payload.tool}`;
  };
  card.querySelector(".hitl-approve").addEventListener("click", () => resolve(true));
  card.querySelector(".hitl-reject").addEventListener("click", () => resolve(false));
  els.chatMessages.appendChild(card);
  scrollToBottom();
}

function handleStreamEvent(type, payload) {
  if (type === "handoff") {
    animateHandoff(payload.from, payload.to);
  } else if (type === "rate_wait") {
    els.liveFlowState.textContent = `Cuota · ${payload.seconds}s`;
    els.liveFlowState.className = "flow-pill wait";
  } else if (type === "agent_active") {
    setActiveAgent(payload.agent, "trabajando");
  } else if (type === "usage") {
    const added = (payload.prompt_tokens || 0) + (payload.output_tokens || 0);
    const cached = payload.cached_tokens || 0;
    state.totalTokens += added;
    state.totalCachedTokens += cached;
    if (state.nodeStats[payload.agent]) {
      state.nodeStats[payload.agent].tokens += added;
      state.nodeStats[payload.agent].cachedTokens += cached;
      updateNodeVisual(payload.agent);
    }
    updateTokenSummaryPill();
  } else if (type === "console_output") {
    appendConsoleEntry(payload);
  } else if (type === "approval_required") {
    appendApprovalCard(payload);
  } else if (type === "tool_call") {
    recordNodeAction(payload.agent, payload.name);
    appendToolCard(payload.agent, payload.name, payload.args);
  } else if (type === "tool_result") {
    if (["write_file", "replace_in_file", "delete_file"].includes(payload.name)) {
      loadFiles();
      loadGitDiff();
    }
    if (["create_task", "update_task"].includes(payload.name)) loadBoard();
  } else if (type === "message") {
    if (state.nodeStats[payload.agent]) {
      state.nodeStats[payload.agent].lastAction = "Respuesta enviada";
      updateNodeVisual(payload.agent);
    }
    appendAgentMessage(payload.agent, payload.text);
  } else if (type === "aborted") {
    appendSystemMessage(payload.message || "Ejecución detenida.");
  } else if (type === "error") {
    appendErrorMessage(payload.message);
  }
}

function renderMarkdown(raw) {
  const blocks = [];
  let text = escapeHtml(raw || "");

  text = text.replace(/```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g, (_, lang, code) => {
    const idx = blocks.length;
    blocks.push({ lang: lang || "texto", code });
    return `@@CODEBLOCK_${idx}@@`;
  });

  text = text.replace(/`([^`]+)`/g, "<code>$1</code>");
  text = text.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  text = text.replace(/\*([^*]+)\*/g, "<em>$1</em>");

  const lines = text.split("\n");
  let html = "";
  let inList = false;
  for (const line of lines) {
    if (line.startsWith("### ")) {
      if (inList) { html += "</ul>"; inList = false; }
      html += `<h4>${line.slice(4)}</h4>`;
    } else if (line.startsWith("## ") || line.startsWith("# ")) {
      if (inList) { html += "</ul>"; inList = false; }
      html += `<h3>${line.replace(/^#+\s+/, "")}</h3>`;
    } else if (/^\s*[-*]\s+/.test(line)) {
      if (!inList) { html += "<ul>"; inList = true; }
      html += `<li>${line.replace(/^\s*[-*]\s+/, "")}</li>`;
    } else if (line.trim() === "") {
      if (inList) { html += "</ul>"; inList = false; }
    } else {
      if (inList) { html += "</ul>"; inList = false; }
      html += `<p>${line}</p>`;
    }
  }
  if (inList) html += "</ul>";

  blocks.forEach((b, idx) => {
    const blockHtml = `
      <div class="md-code-block">
        <div class="md-code-header">
          <span>${escapeHtml(b.lang)}</span>
          <button type="button" class="btn-text md-copy-btn">Copiar</button>
        </div>
        <pre>${b.code}</pre>
      </div>
    `;
    html = html.replace(`@@CODEBLOCK_${idx}@@`, () => blockHtml);
  });
  return html;
}

function attachCopyHandlers(container) {
  container.querySelectorAll(".md-copy-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const code = btn.closest(".md-code-block")?.querySelector("pre")?.textContent || "";
      await navigator.clipboard.writeText(code);
      btn.textContent = "Copiado";
      setTimeout(() => (btn.textContent = "Copiar"), 1400);
    });
  });
}

function appendUserMessage(text) {
  const wrap = document.createElement("div");
  wrap.className = "msg-wrap user";
  const bubble = document.createElement("div");
  bubble.className = "msg-user-bubble";
  bubble.textContent = text;
  wrap.appendChild(bubble);
  els.chatMessages.appendChild(wrap);
  scrollToBottom();
}

function appendSystemMessage(text) {
  const wrap = document.createElement("div");
  wrap.className = "msg-wrap";
  const div = document.createElement("div");
  div.className = "msg-system";
  div.textContent = text;
  wrap.appendChild(div);
  els.chatMessages.appendChild(wrap);
  scrollToBottom();
}

function appendErrorMessage(text) {
  const wrap = document.createElement("div");
  wrap.className = "msg-wrap";
  const div = document.createElement("div");
  div.className = "msg-error";
  div.textContent = text;
  wrap.appendChild(div);
  els.chatMessages.appendChild(wrap);
  scrollToBottom();
}

function appendAgentMessage(agentId, text) {
  const agent = state.teamMap[agentId] || { label: agentId, color: "#6366f1" };
  const wrap = document.createElement("div");
  wrap.className = "msg-wrap";
  wrap.innerHTML = `
    <div class="msg-agent">
      <div class="msg-agent-head">
        <span class="msg-role-dot" style="background:${agent.color}"></span>
        <span class="msg-role-name">${escapeHtml(agent.label)}</span>
      </div>
      <div class="msg-body">${renderMarkdown(text)}</div>
    </div>
  `;
  attachCopyHandlers(wrap);
  els.chatMessages.appendChild(wrap);
  scrollToBottom();
}

function appendToolCard(agentId, toolName, args) {
  const agent = state.teamMap[agentId] || { label: agentId, color: "#6366f1" };
  const details = document.createElement("details");
  details.className = "tool-card";
  details.innerHTML = `
    <summary>
      ${TOOL_ICON_SVG}
      <span class="handoff-dot" style="background:${agent.color}"></span>
      <span>${escapeHtml(agent.short || agent.label)}</span>
      <span class="tool-name">${escapeHtml(toolName)}</span>
    </summary>
    <pre>${escapeHtml(JSON.stringify(args, null, 2))}</pre>
  `;
  els.chatMessages.appendChild(details);
  scrollToBottom();
}

function scrollToBottom() {
  els.chatMessages.scrollTop = els.chatMessages.scrollHeight;
}

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

async function loadPresets() {
  try {
    const res = await fetch("/api/presets");
    const data = await res.json();
    state.presets = data.presets || [];
    state.settings.active_preset = data.active || "software_dev";
    els.presetSelect.innerHTML = state.presets
      .map(
        (p) =>
          `<option value="${escapeHtml(p.id)}" ${p.id === state.settings.active_preset ? "selected" : ""}>${escapeHtml(p.label)}</option>`
      )
      .join("");
  } catch {
    // ignore
  }
}

async function loadMemories() {
  try {
    const res = await fetch("/api/memories");
    const data = await res.json();
    const items = data.memories || [];
    if (!items.length) {
      els.memoryList.innerHTML = `<li class="empty-state">Sin preferencias guardadas.</li>`;
      return;
    }
    els.memoryList.innerHTML = "";
    items.forEach((m) => {
      const li = document.createElement("li");
      li.className = "memory-item";
      li.innerHTML = `<span>${escapeHtml(m.content)}</span><button type="button" class="btn-text" title="Eliminar">✕</button>`;
      li.querySelector("button").addEventListener("click", async () => {
        await fetch(`/api/memories/${encodeURIComponent(m.id)}`, { method: "DELETE" });
        loadMemories();
      });
      els.memoryList.appendChild(li);
    });
  } catch {
    // ignore
  }
}

async function saveEditedFile() {
  if (!state.activeFile) return;
  const content = els.codeEditor.value;
  els.saveCodeBtn.textContent = "Guardando…";
  const res = await fetch("/api/file", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path: state.activeFile, content }),
  });
  const data = await res.json();
  if (data.status === "success") {
    state.currentCode = content;
    state.isEditingCode = false;
    els.codeViewer.classList.remove("hidden");
    els.codeEditor.classList.add("hidden");
    els.saveCodeBtn.classList.add("hidden");
    els.saveCodeBtn.textContent = "Guardar";
    els.editCodeBtn.textContent = "Editar";
    renderCodeWithLineNumbers(content);
    loadGitDiff();
    appendSystemMessage(`Archivo guardado: ${state.activeFile}`);
  } else {
    els.saveCodeBtn.textContent = "Guardar";
    appendErrorMessage(data.message || "Error guardando archivo.");
  }
}

async function runQuickPytest() {
  switchTab("console");
  els.runPytestBtn.disabled = true;
  els.runPytestBtn.textContent = "Corriendo…";
  try {
    const res = await fetch("/api/console/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ command: "pytest -q" }),
    });
    const data = await res.json();
    appendConsoleEntry({
      agent: "user",
      command: "pytest -q",
      exit_code: data.exit_code ?? -1,
      status: data.status,
      stdout: data.stdout || "",
      stderr: data.stderr || data.message || "",
    });
  } finally {
    els.runPytestBtn.disabled = false;
    els.runPytestBtn.textContent = "▶ pytest";
  }
}

async function downloadExecutiveReport() {
  const res = await fetch("/api/project/report", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      total_tokens: state.totalTokens,
      cached_tokens: state.totalCachedTokens,
      handoffs: state.handoffs,
    }),
  });
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${els.projectSelect.value || "default"}-reporte-ejecutivo.md`;
  a.click();
  URL.revokeObjectURL(url);
}

function openCmdPalette() {
  els.cmdPaletteModal.classList.remove("hidden");
  els.cmdSearchInput.value = "";
  renderCmdResults();
  els.cmdSearchInput.focus();
}

function closeCmdPalette() {
  els.cmdPaletteModal.classList.add("hidden");
}

function renderCmdResults() {
  const q = els.cmdSearchInput.value.trim().toLowerCase();
  const items = [
    { label: "Harness: Ejecutar app y abrir Live Preview", kind: "harness", run: () => { switchTab("preview"); startLivePreview(); } },
    { label: "Harness: Verificar proyecto (sintaxis + pytest)", kind: "harness", run: () => { switchTab("preview"); runHarnessVerify(); } },
    { label: "Harness: Crear Checkpoint (snapshot Git)", kind: "harness", run: () => { switchTab("preview"); createManualCheckpoint(); } },
    { label: "Ejecutar pytest en el proyecto activo", kind: "acción", run: () => runQuickPytest() },
    { label: "Exportar Reporte Ejecutivo (.md)", kind: "acción", run: () => downloadExecutiveReport() },
    { label: "Descargar proyecto (.zip)", kind: "acción", run: () => (window.location.href = "/api/project/export") },
    { label: "Cambiar tema Claro / Oscuro", kind: "acción", run: () => applyTheme(state.theme === "dark" ? "light" : "dark") },
    { label: "Abrir Ajustes (modelos, HITL, Docker, BYOK)", kind: "acción", run: () => els.settingsBtn.click() },
    { label: "Nueva sesión", kind: "acción", run: () => els.newSessionBtn.click() },
    ...state.presets.map((p) => ({
      label: `Preset: ${p.label}`,
      kind: "preset",
      run: async () => {
        await fetch("/api/presets/select", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ preset_id: p.id }),
        });
        state.settings.active_preset = p.id;
        els.presetSelect.value = p.id;
        appendSystemMessage(`Preset cambiado a: ${p.label}`);
      },
    })),
    ...state.team.map((a) => ({
      label: `Agente: ${a.label}`,
      kind: "grafo",
      run: () => {
        switchTab("graph");
        selectGraphNode(a.id);
      },
    })),
    ...state.filesCache.map((f) => ({
      label: f,
      kind: "archivo",
      run: () => openFile(f),
    })),
  ];

  const filtered = q ? items.filter((i) => i.label.toLowerCase().includes(q) || i.kind.includes(q)) : items.slice(0, 14);
  if (!filtered.length) {
    els.cmdResultList.innerHTML = `<li class="empty-state">Sin coincidencias.</li>`;
    return;
  }
  els.cmdResultList.innerHTML = "";
  filtered.slice(0, 14).forEach((item) => {
    const li = document.createElement("li");
    li.className = "cmd-item";
    li.innerHTML = `<span>${escapeHtml(item.label)}</span><span class="cmd-kind">${escapeHtml(item.kind)}</span>`;
    li.addEventListener("click", () => {
      closeCmdPalette();
      item.run();
    });
    els.cmdResultList.appendChild(li);
  });
}

async function loadProviders() {
  try {
    const res = await fetch("/api/providers");
    const data = await res.json();
    state.providers = data.providers || [];
    state.settings.active_provider = data.active || "google";
    state.settings.dev_provider = data.dev_provider || state.settings.active_provider;
    state.settings.custom_base_url = data.custom_base_url || "http://127.0.0.1:11434/v1";
    const opts = state.providers
      .map(
        (p) =>
          `<option value="${escapeHtml(p.id)}" ${p.id === state.settings.active_provider ? "selected" : ""}>${escapeHtml(p.label)}</option>`
      )
      .join("");
    els.providerSelect.innerHTML = opts;
    els.devProviderSelect.innerHTML =
      `<option value="same">Mismo proveedor que Leads</option>` +
      state.providers
        .map((p) => `<option value="${escapeHtml(p.id)}">${escapeHtml(p.label)}</option>`)
        .join("");
  } catch {
    // ignore
  }
}

async function uploadContextFile(file) {
  const form = new FormData();
  form.append("file", file);
  appendSystemMessage(`Subiendo ${file.name}…`);
  try {
    const res = await fetch("/api/files/upload", { method: "POST", body: form });
    const data = await res.json();
    if (data.status === "success") {
      loadFiles();
      const note =
        data.kind === "zip"
          ? `Se extrajeron ${data.extracted_count} archivos desde ${data.filename}. Analízalos y continúa el proyecto.`
          : `Subí el archivo de contexto '${data.path}'. Revísalo antes de comenzar.`;
      els.chatInput.value = els.chatInput.value ? `${els.chatInput.value}\n${note}` : note;
      els.chatInput.dispatchEvent(new Event("input"));
      appendSystemMessage(
        data.kind === "zip"
          ? `ZIP extraído (${data.extracted_count} archivos).`
          : `Archivo subido a ${data.path}.`
      );
    } else {
      appendErrorMessage(data.message || "Error subiendo archivo.");
    }
  } catch (err) {
    appendErrorMessage(`Error subiendo archivo: ${err.message}`);
  }
}

async function openDeployModal() {
  els.deployModal.classList.remove("hidden");
  const res = await fetch("/api/project/deploy-guide");
  const data = await res.json();
  els.cloudRunCmdPre.textContent = data.cloud_run_cmd || "";
  els.githubCmdPre.textContent = data.github_cmd || "";
}

async function pollPreviewLogs() {
  try {
    const res = await fetch("/api/harness/preview/logs");
    const data = await res.json();
    const text = (data.logs || []).join("\n").trim();
    state.lastPreviewLogs = text;
    if (text) {
      els.previewLogsPre.textContent = text;
      els.previewLogsPre.scrollTop = els.previewLogsPre.scrollHeight;
      const hasError = /error|traceback|exception|failed/i.test(text) || (data.exit_code && data.exit_code !== 0);
      els.autoFixPreviewBtn.classList.toggle("hidden", !hasError);
    }
    if (!data.running && state.previewLogTimer) {
      clearInterval(state.previewLogTimer);
      state.previewLogTimer = null;
    }
  } catch {
    // ignore
  }
}

async function loadCheckpoints() {
  try {
    const res = await fetch("/api/harness/checkpoints");
    const data = await res.json();
    const items = data.checkpoints || [];
    els.checkpointCount.textContent = String(items.length);
    if (!items.length) {
      els.checkpointList.innerHTML = `<li class="empty-state">Sin checkpoints todavía. Pulsa ⚑ Checkpoint para guardar un punto de restauración.</li>`;
      return;
    }
    els.checkpointList.innerHTML = "";
    items.forEach((cp) => {
      const li = document.createElement("li");
      li.className = "checkpoint-row";
      li.innerHTML = `
        <div class="checkpoint-info">
          <span class="checkpoint-label">${escapeHtml(cp.label)}</span>
          <span class="checkpoint-meta">${escapeHtml(cp.id)} · ${escapeHtml(cp.commit)} · ${escapeHtml(cp.timestamp)}</span>
        </div>
        <button type="button" class="btn-ghost btn-xs">Restaurar</button>
      `;
      li.querySelector("button").addEventListener("click", () => rollbackToCheckpoint(cp.id, cp.label));
      els.checkpointList.appendChild(li);
    });
  } catch {
    // ignore
  }
}

async function createManualCheckpoint() {
  const label = prompt("Etiqueta para este checkpoint (ej. Antes de refactorizar):", "Checkpoint manual");
  if (!label) return;
  const res = await fetch("/api/harness/checkpoints", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ label }),
  });
  const data = await res.json();
  if (data.status === "success") {
    loadCheckpoints();
    loadGitDiff();
    appendSystemMessage(`Checkpoint creado: ${data.checkpoint.id} (${data.checkpoint.label})`);
  } else {
    appendErrorMessage(data.message || "No se pudo crear el checkpoint.");
  }
}

async function rollbackToCheckpoint(cpId, label) {
  if (!confirm(`¿Restaurar el proyecto al checkpoint ${cpId} ("${label}")? Se revertirán cambios posteriores.`)) {
    return;
  }
  const res = await fetch(`/api/harness/rollback/${encodeURIComponent(cpId)}`, { method: "POST" });
  const data = await res.json();
  if (data.status === "success") {
    await Promise.all([loadFiles(), loadBoard(), loadGitDiff(), loadCheckpoints()]);
    appendSystemMessage(`Proyecto restaurado al checkpoint ${cpId} (${label}).`);
  } else {
    appendErrorMessage(data.message || "Error al restaurar checkpoint.");
  }
}

async function runHarnessVerify() {
  els.verifyHarnessBtn.disabled = true;
  els.verifyHarnessBtn.textContent = "Verificando…";
  try {
    const res = await fetch("/api/harness/verify", { method: "POST" });
    const data = await res.json();
    els.verifyCard.classList.remove("hidden");
    els.verifyBadge.textContent = data.passed ? "PASSED" : "FAILED";
    els.verifyBadge.style.color = data.passed ? "var(--ok)" : "var(--danger)";
    els.verifyList.innerHTML = (data.checks || [])
      .map(
        (c) => `
        <li class="verify-row">
          <span>${escapeHtml(c.name)}</span>
          <span class="verify-status ${escapeHtml(c.status)}">${escapeHtml(c.status)}</span>
        </li>
      `
      )
      .join("");
  } finally {
    els.verifyHarnessBtn.disabled = false;
    els.verifyHarnessBtn.textContent = "✓ Verify";
  }
}

async function loadPreviewStatus() {
  try {
    const res = await fetch("/api/harness/preview");
    const data = await res.json();
    applyPreviewUI(data.running, data.url);
  } catch {
    // ignore
  }
}

function applyPreviewUI(running, url) {
  els.stopPreviewBtn.classList.toggle("hidden", !running);
  els.openPreviewLink.classList.toggle("hidden", !running);
  els.previewEmpty.classList.toggle("hidden", running);
  els.previewIframe.classList.toggle("hidden", !running);
  if (running && url) {
    els.openPreviewLink.href = url;
    els.previewIframe.src = `${url}?t=${Date.now()}`;
  } else {
    els.previewIframe.src = "about:blank";
  }
}

async function startLivePreview() {
  els.runPreviewBtn.disabled = true;
  els.runPreviewBtn.textContent = "Iniciando…";
  try {
    const res = await fetch("/api/harness/preview/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ command: "" }),
    });
    const data = await res.json();
    if (data.status === "running") {
      applyPreviewUI(true, data.url);
      if (state.previewLogTimer) clearInterval(state.previewLogTimer);
      pollPreviewLogs();
      state.previewLogTimer = setInterval(pollPreviewLogs, 2000);
      appendSystemMessage(`Live Preview activo en ${data.url}`);
    } else {
      if (data.logs) {
        state.lastPreviewLogs = data.logs;
        els.previewLogsPre.textContent = data.logs;
        els.autoFixPreviewBtn.classList.remove("hidden");
      }
      appendErrorMessage(data.message || "No se pudo iniciar Live Preview.");
    }
  } finally {
    els.runPreviewBtn.disabled = false;
    els.runPreviewBtn.textContent = "▶ Run App";
  }
}

async function stopLivePreview() {
  if (state.previewLogTimer) {
    clearInterval(state.previewLogTimer);
    state.previewLogTimer = null;
  }
  await fetch("/api/harness/preview/stop", { method: "POST" });
  applyPreviewUI(false, null);
  appendSystemMessage("Live Preview detenido.");
}

init();
