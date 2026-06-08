const fileInput      = document.getElementById("fileInput");
const uploadBox      = document.getElementById("uploadBox");
const selectedFile   = document.getElementById("selectedFile");
const selectedName   = document.getElementById("selectedFileName");
const removeFile     = document.getElementById("removeFile");
const analyseBtn     = document.getElementById("analyseBtn");
const uploadSection  = document.getElementById("uploadSection");
const loadingSection = document.getElementById("loadingSection");
const loadingText    = document.getElementById("loadingText");
const resultsSection = document.getElementById("resultsSection");
const newAnalysis    = document.getElementById("newAnalysis");
const errorBox       = document.getElementById("errorBox");
const errorMessage   = document.getElementById("errorMessage");
const dismissError   = document.getElementById("dismissError");

let selectedFileObj = null;

// ── Loading messages cycle ──
const loadingMessages = [
  "Extracting resume text...",
  "Sending to AI model...",
  "Analysing skills and experience...",
  "Calculating ATS score...",
  "Building recommendations...",
  "Almost done..."
];
let loadingInterval = null;

function cycleLoadingMessages() {
  let i = 0;
  loadingText.textContent = loadingMessages[0];
  loadingInterval = setInterval(() => {
    i = (i + 1) % loadingMessages.length;
    loadingText.textContent = loadingMessages[i];
  }, 4000);
}

function stopLoadingMessages() {
  if (loadingInterval) clearInterval(loadingInterval);
}

// ── File selection ──
uploadBox.addEventListener("click", () => fileInput.click());

fileInput.addEventListener("change", (e) => {
  const file = e.target.files[0];
  if (file) setFile(file);
});

function setFile(file) {
  selectedFileObj = file;
  selectedName.textContent = file.name;
  selectedFile.style.display = "flex";
  analyseBtn.disabled = false;
}

removeFile.addEventListener("click", () => {
  selectedFileObj = null;
  fileInput.value = "";
  selectedFile.style.display = "none";
  analyseBtn.disabled = true;
});

// ── Drag & drop ──
uploadBox.addEventListener("dragover", (e) => {
  e.preventDefault();
  uploadBox.classList.add("drag-over");
});

uploadBox.addEventListener("dragleave", () => {
  uploadBox.classList.remove("drag-over");
});

uploadBox.addEventListener("drop", (e) => {
  e.preventDefault();
  uploadBox.classList.remove("drag-over");
  const file = e.dataTransfer.files[0];
  if (file) {
    if (!file.name.endsWith(".pdf") && !file.name.endsWith(".docx")) {
      showError("Only PDF and DOCX files are supported.");
      return;
    }
    setFile(file);
  }
});

// ── Analyse ──
analyseBtn.addEventListener("click", async () => {
  if (!selectedFileObj) return;

  showSection("loading");
  cycleLoadingMessages();

  const formData = new FormData();
  formData.append("file", selectedFileObj);

  try {
    const response = await fetch("/resume/analyze", {
      method: "POST",
      body: formData
    });

    stopLoadingMessages();

    if (!response.ok) {
      const err = await response.json();
      throw new Error(err.detail || "Something went wrong");
    }

    const data = await response.json();
    renderResults(data);
    showSection("results");

  } catch (err) {
    stopLoadingMessages();
    showSection("upload");
    showError(err.message);
  }
});

// ── Render Results ──
function renderResults(data) {
  const a = data.analysis;

  // ATS Score
  const score = a.ats_score || 0;
  const scoreCircle = document.getElementById("scoreCircle");
  document.getElementById("scoreValue").textContent = score;
  scoreCircle.className = "score-circle";
  if (score >= 75)      scoreCircle.classList.add("high");
  else if (score >= 50) scoreCircle.classList.add("medium");
  else                  scoreCircle.classList.add("low");

  const noteMap = {
    high:   "Strong ATS compatibility",
    medium: "Moderate — room to improve",
    low:    "Needs significant improvement"
  };
  const noteKey = score >= 75 ? "high" : score >= 50 ? "medium" : "low";
  document.getElementById("scoreNote").textContent = noteMap[noteKey];

  // Level + Summary
  document.getElementById("levelBadge").textContent  = a.experience_level || "Unknown";
  document.getElementById("summaryText").textContent = a.summary || "No summary available.";

  // Skills
  renderTags("skillsFound",    a.skills_found    || []);
  renderTags("skillsMissing",  a.skills_missing  || []);

  // Lists
  renderList("strengthsList",    a.strengths    || []);
  renderList("improvementsList", a.improvements || []);

  // Jobs
  const jobContainer = document.getElementById("jobSuggestions");
  jobContainer.innerHTML = "";
  (a.job_suggestions || []).forEach(job => {
    const span = document.createElement("span");
    span.className = "job-tag";
    span.textContent = job;
    jobContainer.appendChild(span);
  });

  // Meta
  document.getElementById("metaInfo").textContent =
    `File: ${data.filename} · ${data.characters_extracted} characters extracted · Model: ${data.model_used}`;
}

function renderTags(containerId, items) {
  const container = document.getElementById(containerId);
  container.innerHTML = "";
  if (!items.length) {
    container.innerHTML = '<span style="color:#475569;font-size:13px;">None detected</span>';
    return;
  }
  items.forEach(item => {
    const span = document.createElement("span");
    span.className = "tag";
    span.textContent = item;
    container.appendChild(span);
  });
}

function renderList(containerId, items) {
  const ul = document.getElementById(containerId);
  ul.innerHTML = "";
  if (!items.length) {
    ul.innerHTML = '<li>None detected</li>';
    return;
  }
  items.forEach(item => {
    const li = document.createElement("li");
    li.textContent = item;
    ul.appendChild(li);
  });
}

// ── Navigation ──
function showSection(name) {
  uploadSection.style.display  = name === "upload"  ? "block" : "none";
  loadingSection.style.display = name === "loading" ? "block" : "none";
  resultsSection.style.display = name === "results" ? "block" : "none";
}

newAnalysis.addEventListener("click", () => {
  selectedFileObj = null;
  fileInput.value = "";
  selectedFile.style.display = "none";
  analyseBtn.disabled = true;
  showSection("upload");
});

// ── Error ──
function showError(msg) {
  errorMessage.textContent = msg;
  errorBox.style.display = "flex";
  setTimeout(() => { errorBox.style.display = "none"; }, 8000);
}

dismissError.addEventListener("click", () => {
  errorBox.style.display = "none";
});
