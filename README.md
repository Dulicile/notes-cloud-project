# Облачный сервис заметок (FastAPI + Serverless YDB + Yandex Cloud)

## Стек
- **Backend:** Python 3.11+ (локально тестировалось на 3.14), FastAPI, Uvicorn, Pydantic
- **Frontend:** HTML, CSS, JavaScript (статика в Yandex Object Storage)
- **Cloud / IaC:** Yandex Cloud (VPC, ALB, Compute, Object Storage, Serverless YDB, Monium), Terraform

## Локальный запуск (Шаг 1)
1. Бэкенд:
   ```bash
   cd app
   python -m venv .venv
   # Windows PowerShell: .venv\Scripts\Activate.ps1
   # Linux/macOS: source .venv/bin/activate
   pip install --prefer-binary -r requirements.txt
   uvicorn main:app --reload --port 8000
   ```
   Проверка Swagger: `http://127.0.0.1:8000/docs`  
   Проверка здоровья: `http://127.0.0.1:8000/health`

2. Фронтенд (в отдельном терминале из корня проекта):
   ```bash
   python -m http.server 3000 --directory frontend
   ```
   Открыть в браузере: `http://127.0.0.1:3000`

### Настройка адреса API на фронтенде
В файле `frontend/app.js` задаётся константа `API_BASE`:
- Для локального запуска: `const API_BASE = "http://127.0.0.1:8000";`
- При деплое за балансировщиком (ALB): `const API_BASE = "";` (если статика и `/api/*` идут через один адрес) или URL балансировщика.

## API (CRUD)
- `GET /health` — проверка доступности сервиса
- `GET /api/notes` — список заметок
- `GET /api/notes/{note_id}` — получить заметку по ID
- `POST /api/notes` — создать заметку (`{"title": "...", "content": "..."}`)
- `PUT /api/notes/{note_id}` — обновить заметку
- `DELETE /api/notes/{note_id}` — удалить заметку
