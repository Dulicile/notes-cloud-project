# Облачный сервис заметок (FastAPI + Serverless YDB + Yandex Cloud)

## Стек
- **Backend:** Python 3.12+ (локально тестировалось на 3.14), FastAPI, Uvicorn, Pydantic, `ydb`
- **Frontend:** HTML, CSS, Vanilla JS (статика готова к размещению в Yandex Object Storage)
- **Cloud / IaC:** Yandex Cloud (VPC, ALB, Compute, Object Storage, Serverless YDB, Monium), Terraform

## Структура проекта
```text
notes-cloud-project/
├── app/
│   ├── main.py              # CRUD API + /health + работа с Serverless YDB
│   └── requirements.txt     # зависимости бэкенда
├── frontend/
│   ├── index.html           # разметка страницы
│   ├── styles.css           # стили
│   └── app.js               # работа с API и выбор API_BASE
├── terraform/               # инфраструктура как код (в ветке тиммейта)
├── .gitignore
└── README.md
```

## Локальный запуск

### 1. Бэкенд (порт `8000`)
```powershell
cd app
python -m venv .venv
.venv\Scripts\pip install --prefer-binary -r requirements.txt
.venv\Scripts\uvicorn main:app --reload --port 8000
```
*(Если команда `python` не найдена, используйте полный путь к `python.exe`, например `C:\Users\PC\AppData\Local\Programs\Python\Python314\python.exe`.)*

Проверка:
- Healthcheck: `http://127.0.0.1:8000/health` (без переменных YDB вернёт `"storage": "memory"`)
- Swagger (тест CRUD): `http://127.0.0.1:8000/docs`

### 2. Фронтенд (порт `3000`)
В отдельном терминале из **корня** проекта (`notes-cloud-project`):
```powershell
python -m http.server 3000 --directory frontend
```
Открыть в браузере: `http://127.0.0.1:3000`

## Подключение Serverless YDB
Если заданы переменные окружения `YDB_ENDPOINT` и `YDB_DATABASE`, приложение автоматически создаёт таблицу `notes` (если её ещё нет) и сохраняет записи в Serverless YDB:
```powershell
$env:YDB_ENDPOINT = "grpcs://ydb.serverless.yandexcloud.net:2135"
$env:YDB_DATABASE = "/ru-central1/..."
```
Авторизация настраивается через стандартные переменные окружения `ydb` (`ydb.credentials_from_env_variables()`) или через сервисный аккаунт на ВМ в Yandex Cloud.

## Настройка `API_BASE` на фронтенде
В файле `frontend/app.js`:
- При открытии с `localhost` или `127.0.0.1` используется `http://127.0.0.1:8000`.
- В облаке используется `""` (запросы идут на тот же хост/балансировщик по пути `/api/...`); при необходимости можно прописать конкретный URL бэкенда/ALB.

## API (CRUD)
- `GET /health` — проверка доступности сервиса и режима хранения (`memory` / `ydb`)
- `GET /api/notes` — список заметок
- `GET /api/notes/{note_id}` — получить заметку по ID
- `POST /api/notes` — создать заметку (`{"title": "...", "content": "..."}`)
- `PUT /api/notes/{note_id}` — обновить заметку
- `DELETE /api/notes/{note_id}` — удалить заметку
