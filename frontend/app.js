const IS_LOCAL =
  window.location.hostname === "127.0.0.1" ||
  window.location.hostname === "localhost";

const ALB_ORIGIN = "http://46.21.244.57";
const API_BASE = IS_LOCAL
  ? "http://127.0.0.1:8000"
  : window.location.origin === ALB_ORIGIN
    ? ""
    : ALB_ORIGIN;


const form = document.getElementById("note-form");
const formTitle = document.getElementById("form-title");
const noteIdInput = document.getElementById("note-id");
const titleInput = document.getElementById("title-input");
const contentInput = document.getElementById("content-input");
const submitBtn = document.getElementById("submit-btn");
const cancelBtn = document.getElementById("cancel-btn");
const notesList = document.getElementById("notes-list");

async function fetchNotes() {
  const res = await fetch(`${API_BASE}/api/notes`);
  if (!res.ok) throw new Error("Не удалось загрузить заметки");
  return res.json();
}

function renderNotes(notes) {
  notesList.innerHTML = "";
  if (notes.length === 0) {
    notesList.innerHTML = "<p>Пока заметок нет. Создай первую выше.</p>";
    return;
  }

  for (const note of notes) {
    const card = document.createElement("article");
    card.className = "note-item";

    const header = document.createElement("div");
    header.className = "note-header";

    const titleEl = document.createElement("h3");
    titleEl.className = "note-title";
    titleEl.textContent = note.title;

    const actions = document.createElement("div");
    actions.className = "note-actions";

    const editBtn = document.createElement("button");
    editBtn.textContent = "Изменить";
    editBtn.className = "secondary";
    editBtn.addEventListener("click", () => startEdit(note));

    const delBtn = document.createElement("button");
    delBtn.textContent = "Удалить";
    delBtn.className = "danger";
    delBtn.addEventListener("click", () => removeNote(note.id));

    actions.append(editBtn, delBtn);
    header.append(titleEl, actions);

    const meta = document.createElement("div");
    meta.className = "note-meta";
    meta.textContent = `Обновлено: ${new Date(note.updated_at).toLocaleString("ru-RU")}`;

    const contentEl = document.createElement("p");
    contentEl.className = "note-content";
    contentEl.textContent = note.content;

    card.append(header, meta, contentEl);
    notesList.appendChild(card);
  }
}

function startEdit(note) {
  noteIdInput.value = note.id;
  titleInput.value = note.title;
  contentInput.value = note.content;
  formTitle.textContent = "Редактировать заметку";
  submitBtn.textContent = "Обновить";
  cancelBtn.classList.remove("hidden");
  titleInput.focus();
}

function resetForm() {
  noteIdInput.value = "";
  titleInput.value = "";
  contentInput.value = "";
  formTitle.textContent = "Новая заметка";
  submitBtn.textContent = "Сохранить";
  cancelBtn.classList.add("hidden");
}

cancelBtn.addEventListener("click", resetForm);

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const id = noteIdInput.value;
  const payload = {
    title: titleInput.value.trim(),
    content: contentInput.value,
  };
  if (!payload.title) return;

  const url = id ? `${API_BASE}/api/notes/${id}` : `${API_BASE}/api/notes`;
  const method = id ? "PUT" : "POST";

  const res = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    alert("Ошибка при сохранении заметки");
    return;
  }

  resetForm();
  await loadAndRender();
});

async function removeNote(id) {
  const res = await fetch(`${API_BASE}/api/notes/${id}`, { method: "DELETE" });
  if (!res.ok) {
    alert("Ошибка при удалении заметки");
    return;
  }
  await loadAndRender();
}

async function loadAndRender() {
  try {
    const notes = await fetchNotes();
    renderNotes(notes);
  } catch (err) {
    notesList.innerHTML = `<p>Ошибка: ${err.message}</p>`;
  }
}

loadAndRender();
