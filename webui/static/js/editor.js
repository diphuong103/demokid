// Giao diện chỉnh bộ đề — mọi thay đổi chỉ nằm trong bộ nhớ (state) cho tới
// khi bấm "Lưu bộ đề". Xem trước gọi server render lại 1 khung PNG mỗi khi
// dữ liệu đổi (debounce 260ms để khỏi gọi liên tục lúc đang gõ).

const DATA = JSON.parse(document.getElementById("init-data").textContent);

const state = {
  slug: DATA.slug,
  template: DATA.template,
  title: DATA.title,
  questions: DATA.questions.length ? DATA.questions : [],
  schema: DATA.schema,
  scenes: DATA.scenes,
  sceneLabels: DATA.sceneLabels,
  questionDuration: DATA.questionDuration,
  size: "9:16",
  phase: "lo-dap-an",
  selected: 0,
  dirty: false,
};

function escapeAttr(s) {
  return String(s ?? "").replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
}
function escapeHtml(s) {
  return String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}
function fmtDuration(sec) {
  const m = Math.floor(sec / 60), s = Math.round(sec % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}

// ---------------------------------------------------------------- danh sách câu
function questionLabel(q) {
  const raw = state.schema.text_field === "text" ? (q.text || "") : (q.prompt || "(mặc định) What is this?");
  return raw.length > 34 ? raw.slice(0, 34) + "…" : raw || "(chưa có nội dung)";
}

function renderQList() {
  const list = document.getElementById("qlist");
  list.innerHTML = "";
  state.questions.forEach((q, i) => {
    const row = document.createElement("div");
    row.className = "qrow" + (i === state.selected ? " active" : "");
    row.innerHTML = `
      <span class="num">${i + 1}</span>
      <span class="label">${escapeHtml(questionLabel(q))}</span>
      <button class="del" title="Xoá câu này">✕</button>`;
    row.addEventListener("click", (e) => {
      if (e.target.closest(".del")) return;
      selectQuestion(i);
    });
    row.querySelector(".del").addEventListener("click", () => deleteQuestion(i));
    list.appendChild(row);
  });
  const n = state.questions.length;
  document.getElementById("q-count-hint").textContent =
    n ? `${n} câu · dài ${fmtDuration(n * state.questionDuration)}` : "Chưa có câu nào";
  updateDurationHint();
}

function updateDurationHint() {
  const n = state.questions.length;
  const el = document.getElementById("duration-hint");
  if (!n) { el.textContent = "Thêm ít nhất 1 câu để render video."; return; }
  const sec = n * state.questionDuration;
  const loMin = Math.round(sec * 3 / 60), hiMin = Math.round(sec * 8 / 60);
  el.innerHTML = `Video dài <b>${fmtDuration(sec)}</b> (${n} câu).` +
    (sec > 90 ? ` Render ước chừng <b>${loMin}–${hiMin} phút</b> — càng nhiều câu càng lâu.` : "");
}

function selectQuestion(i) {
  state.selected = Math.max(0, Math.min(state.questions.length - 1, i));
  renderQList();
  renderForm();
  refreshAssetStatus();
  schedulePreview();
}

function addQuestion() {
  const q = JSON.parse(JSON.stringify(state.schema.default));
  state.questions.push(q);
  state.dirty = true;
  selectQuestion(state.questions.length - 1);
}

function deleteQuestion(i) {
  if (state.questions.length <= 0) return;
  state.questions.splice(i, 1);
  state.dirty = true;
  if (!state.questions.length) {
    document.getElementById("qform").innerHTML = "";
    document.getElementById("slots-grid").innerHTML = "";
    document.getElementById("preview-img").src = "";
    renderQList();
    return;
  }
  selectQuestion(Math.min(i, state.questions.length - 1));
}

// ---------------------------------------------------------------- form nội dung câu
const EMOJI_QUICK = ["🐰", "🐟", "🐦", "🐶", "🐱", "🦆", "🐸", "🐢", "🐝", "🐘", "🐒", "🐴", "🐻", "🦋", "🐧", "🦘"];

function field(dataAttr, label, value, placeholder) {
  return `<div class="field"><label>${label}</label>
    <input type="text" data-field="${dataAttr}" value="${escapeAttr(value)}" placeholder="${escapeAttr(placeholder)}"></div>`;
}

function renderForm() {
  const q = state.questions[state.selected];
  if (!q) return;
  const s = state.schema;
  let html = "";
  html += field(s.text_field, s.text_label, q[s.text_field] || "", s.text_placeholder);

  html += `<div class="field"><label>Lựa chọn</label><div class="options-row">`;
  for (let i = 0; i < s.n_options; i++) {
    html += `<input type="text" data-opt="${i}" value="${escapeAttr((q.options || [])[i] || "")}" placeholder="lựa chọn ${i + 1}">`;
  }
  html += `</div></div>`;
  html += `<div class="field"><label>Đáp án đúng</label><select id="answer-select"></select></div>`;

  html += `<div class="field-2col">`;
  html += field("emoji", "Emoji nhân vật chính", q.emoji || "", "🐱");
  html += `<div class="field"><label>Bối cảnh</label><select data-field="scene">` +
    state.scenes.map((sc) => `<option value="${sc}" ${sc === q.scene ? "selected" : ""}>${state.sceneLabels[sc]}</option>`).join("") +
    `</select></div>`;
  html += `</div>`;
  html += `<div class="emoji-quick" id="emoji-quick"></div>`;

  html += `<div class="field"><label>Phụ kiện quanh khung (tuỳ chọn, tối đa 4)</label><div class="props-row">`;
  for (let i = 0; i < 4; i++) {
    html += `<input type="text" data-prop="${i}" value="${escapeAttr((q.props || [])[i] || "")}" placeholder="⭐">`;
  }
  html += `</div></div>`;

  if (state.template === "image_prompt") {
    html += `<div class="field"><label>Câu đọc lúc lộ đáp án (để trống dùng mặc định "It's a/an ...")</label>
      <input type="text" data-field="answer_sentence" value="${escapeAttr(q.answer_sentence || "")}" placeholder="It's a cat."></div>`;
  }

  document.getElementById("qform").innerHTML = html;
  document.getElementById("form-qnum").textContent = "#" + (state.selected + 1);

  const emojiQuick = document.getElementById("emoji-quick");
  EMOJI_QUICK.forEach((em) => {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = em;
    b.addEventListener("click", () => {
      const input = document.querySelector('[data-field="emoji"]');
      input.value = em;
      input.dispatchEvent(new Event("input"));
    });
    emojiQuick.appendChild(b);
  });

  syncAnswerSelect();
  wireForm();
}

function syncAnswerSelect() {
  const q = state.questions[state.selected];
  const sel = document.getElementById("answer-select");
  const opts = q.options || [];
  sel.innerHTML = opts.map((o) => `<option value="${escapeAttr(o)}">${escapeHtml(o) || "(trống)"}</option>`).join("");
  sel.value = opts.includes(q.answer) ? q.answer : (opts[0] || "");
  q.answer = sel.value;
}

function wireForm() {
  const q = state.questions[state.selected];
  const form = document.getElementById("qform");

  form.querySelectorAll("[data-field]").forEach((inp) => {
    inp.addEventListener("input", () => {
      q[inp.dataset.field] = inp.value;
      state.dirty = true;
      if (inp === form.querySelector('[data-field="' + state.schema.text_field + '"]')) {
        renderQList();
      }
      schedulePreview();
    });
  });

  form.querySelectorAll("[data-opt]").forEach((inp) => {
    inp.addEventListener("input", () => {
      q.options = q.options || [];
      q.options[+inp.dataset.opt] = inp.value;
      state.dirty = true;
      syncAnswerSelect();
      schedulePreview();
    });
  });

  form.querySelectorAll("[data-prop]").forEach((inp) => {
    inp.addEventListener("input", () => {
      q.props = q.props || ["", "", "", ""];
      q.props[+inp.dataset.prop] = inp.value;
      state.dirty = true;
      schedulePreview();
    });
  });

  document.getElementById("answer-select").addEventListener("change", (e) => {
    q.answer = e.target.value;
    state.dirty = true;
    schedulePreview();
  });
}

// ---------------------------------------------------------------- ảnh/nhạc riêng
const SLOTS = [
  ["hinh_nen", "Nền cảnh"], ["hinh_chu_de", "Nhân vật chính"],
  ["phu_kien_1", "Phụ kiện 1"], ["phu_kien_2", "Phụ kiện 2"],
  ["phu_kien_3", "Phụ kiện 3"], ["phu_kien_4", "Phụ kiện 4"],
];

function renderSlots() {
  const grid = document.getElementById("slots-grid");
  grid.innerHTML = SLOTS.map(([slot, label]) => `
    <label class="slot" id="slot-${slot}" data-slot="${slot}">
      <span class="slot-label">${label}</span>
      <button type="button" class="slot-remove" data-slot-remove="${slot}">✕</button>
      <input type="file" accept="image/*" data-slot-input="${slot}">
    </label>`).join("");

  grid.querySelectorAll("[data-slot-input]").forEach((inp) => {
    inp.addEventListener("click", (e) => e.stopPropagation());
    inp.addEventListener("change", () => uploadSlot(inp.dataset.slotInput, inp.files[0]));
  });
  grid.querySelectorAll("[data-slot-remove]").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.preventDefault(); e.stopPropagation();
      removeSlot(btn.dataset.slotRemove);
    });
  });
}

async function uploadSlot(slot, file) {
  if (!file) return;
  const fd = new FormData();
  fd.append("slug", state.slug);
  fd.append("slot", slot);
  fd.append("index", state.selected);
  fd.append("file", file);
  await fetch("/api/upload_asset", { method: "POST", body: fd });
  refreshAssetStatus();
  schedulePreview();
}

async function removeSlot(slot) {
  await fetch("/api/remove_asset", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ slug: state.slug, slot, index: state.selected }),
  });
  refreshAssetStatus();
  schedulePreview();
}

async function refreshAssetStatus() {
  renderSlots();
  const q = state.questions[state.selected];
  if (!q) return;
  const res = await fetch("/api/asset_status", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ slug: state.slug, index: state.selected, question: q }),
  });
  const status = await res.json();
  SLOTS.forEach(([slot]) => {
    const el = document.getElementById("slot-" + slot);
    if (!el) return;
    const url = status[slot];
    el.classList.toggle("filled", !!url);
    const img = el.querySelector("img");
    if (url) {
      if (!img) el.insertAdjacentHTML("afterbegin", `<img src="${url}?t=${Date.now()}">`);
      else img.src = url + "?t=" + Date.now();
    } else if (img) {
      img.remove();
    }
  });
  updateMusicSlot(status.nhac_nen);
}

function updateMusicSlot(url) {
  const label = document.getElementById("music-label");
  const remove = document.getElementById("music-remove");
  if (url) {
    label.textContent = "Đã có nhạc riêng — " + decodeURIComponent(url.split("/").pop());
    remove.style.display = "inline-flex";
  } else {
    label.textContent = "Chưa có — nhạc tự sinh sẽ được dùng";
    remove.style.display = "none";
  }
}

document.getElementById("music-pick").addEventListener("click", () => document.getElementById("music-input").click());
document.getElementById("music-input").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const fd = new FormData();
  fd.append("slug", state.slug);
  fd.append("slot", "nhac_nen");
  fd.append("file", file);
  await fetch("/api/upload_asset", { method: "POST", body: fd });
  e.target.value = "";
  refreshAssetStatus();
});
document.getElementById("music-remove").addEventListener("click", async () => {
  await fetch("/api/remove_asset", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ slug: state.slug, slot: "nhac_nen" }),
  });
  refreshAssetStatus();
});

// ---------------------------------------------------------------- xem trước
let previewTimer = null;
function schedulePreview() {
  clearTimeout(previewTimer);
  previewTimer = setTimeout(doPreview, 260);
}

async function doPreview() {
  const q = state.questions[state.selected];
  if (!q) return;
  const frame = document.getElementById("preview-frame");
  frame.classList.add("loading");
  try {
    const res = await fetch("/api/preview", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        slug: state.slug, template: state.template, size: state.size,
        phase: state.phase, title: state.title, question: q,
      }),
    });
    if (!res.ok) return;
    const blob = await res.blob();
    document.getElementById("preview-img").src = URL.createObjectURL(blob);
  } finally {
    frame.classList.remove("loading");
  }
}

// ---------------------------------------------------------------- pill groups
function wirePillGroup(id, onPick) {
  const group = document.getElementById(id);
  group.querySelectorAll(".pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      group.querySelectorAll(".pill").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      onPick(btn);
    });
  });
}

wirePillGroup("size-group", (btn) => {
  state.size = btn.dataset.size;
  const frame = document.getElementById("preview-frame");
  frame.classList.remove("preview-9x16", "preview-16x9");
  frame.classList.add(state.size === "9:16" ? "preview-9x16" : "preview-16x9");
  schedulePreview();
});
wirePillGroup("phase-group", (btn) => {
  state.phase = btn.dataset.phase;
  schedulePreview();
});

// ---------------------------------------------------------------- lưu bộ đề
async function saveDeck(silent) {
  const res = await fetch("/api/save", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ slug: state.slug, title: state.title, template: state.template, questions: state.questions }),
  });
  state.dirty = false;
  if (!silent && res.ok) {
    const btn = document.getElementById("btn-save");
    const old = btn.textContent;
    btn.textContent = "✓ Đã lưu";
    setTimeout(() => (btn.textContent = old), 1400);
  }
  return res.ok;
}

document.getElementById("deck-title").addEventListener("input", (e) => {
  state.title = e.target.value;
  state.dirty = true;
});
document.getElementById("btn-save").addEventListener("click", () => saveDeck(false));
document.getElementById("btn-add-q").addEventListener("click", addQuestion);

// ---------------------------------------------------------------- render video
let pollTimer = null;
document.getElementById("btn-render").addEventListener("click", async () => {
  if (!state.questions.length) { alert("Chưa có câu hỏi nào để render."); return; }
  await saveDeck(true);

  const btn = document.getElementById("btn-render");
  btn.disabled = true;
  document.getElementById("render-status").textContent = "Đang khởi động...";
  document.getElementById("progress-track").style.display = "block";
  document.getElementById("progress-fill").style.width = "0%";
  document.getElementById("render-video").style.display = "none";

  const res = await fetch("/api/render", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ slug: state.slug, size: state.size }),
  });
  const body = await res.json();
  if (!res.ok) {
    document.getElementById("render-status").innerHTML = `<span class="error-note">${escapeHtml(body.error || "Lỗi không rõ")}</span>`;
    btn.disabled = false;
    return;
  }
  const startedAt = Date.now();
  pollTimer = setInterval(() => pollRender(body.job, startedAt), 1500);
});

async function pollRender(jobId, startedAt) {
  const res = await fetch("/api/render/status?job=" + jobId);
  const job = await res.json();
  const pct = job.total ? Math.min(100, (job.done / job.total) * 100) : 0;
  document.getElementById("progress-fill").style.width = pct.toFixed(1) + "%";

  if (job.status === "running") {
    const elapsed = (Date.now() - startedAt) / 1000;
    const eta = job.done ? (elapsed / job.done) * (job.total - job.done) : 0;
    document.getElementById("render-status").textContent =
      `${job.done}/${job.total} khung (${pct.toFixed(0)}%) — còn khoảng ${fmtDuration(eta)}`;
  } else if (job.status === "done") {
    clearInterval(pollTimer);
    document.getElementById("render-status").textContent = "Xong! 🎉";
    document.getElementById("btn-render").disabled = false;
    const video = document.getElementById("render-video");
    video.src = job.video_url;
    video.style.display = "block";
  } else if (job.status === "error") {
    clearInterval(pollTimer);
    document.getElementById("render-status").innerHTML = `<span class="error-note">Lỗi: ${escapeHtml(job.error)}</span>`;
    document.getElementById("btn-render").disabled = false;
  }
}

// ---------------------------------------------------------------- khởi động
(function init() {
  document.getElementById("preview-frame").classList.add("preview-9x16");
  if (!state.questions.length) addQuestion();
  else selectQuestion(0);
})();

window.addEventListener("beforeunload", (e) => {
  if (state.dirty) { e.preventDefault(); e.returnValue = ""; }
});
