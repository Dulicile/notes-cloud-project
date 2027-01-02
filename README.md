# Облачный сервис заметок (FastAPI + Serverless YDB + Yandex Cloud)

Веб-приложение с полным CRUD для заметок: статика размещается в Yandex Object Storage, трафик к API маршрутизируется через Yandex Application Load Balancer (ALB) на Compute VM с FastAPI, а данные хранятся в Serverless YDB. Наблюдаемость и алерты настроены в Yandex Monium.

## Быстрая проверка по ссылке
- **Фронтенд (Object Storage):** `http://notes-cloud-frontend-b1gb7b9je69q6elarar2.website.yandexcloud.net/`
- **API Healthcheck (ALB):** `http://46.21.244.57/health`
- **API CRUD (ALB):** `http://46.21.244.57/api/notes`

## Стек и версии
- **Backend:** Python 3.12+ (локально проверялось на 3.14), FastAPI, Uvicorn, Pydantic, `ydb`, `requests`
- **Frontend:** HTML, CSS, Vanilla JS (статика в Yandex Object Storage)
- **Database (Serverless):** Yandex Managed Service for YDB (Serverless)
- **Networking & Hosting:** Yandex VPC, Yandex Application Load Balancer (ALB), Compute Cloud VM (`cloud-init`, `systemd`), Yandex Object Storage
- **Observability:** Yandex Monium (дашборды и алерты)
- **IaC:** Terraform (корневой проект в `terraform/`)

## Зависимости (`app/requirements.txt`)
Основные пакеты, необходимые для запуска бэкенда и авторизации в YDB:
- `fastapi`
- `uvicorn`
- `pydantic`
- `ydb`
- `requests` (нужен для работы IAM/метаданных при подключении к YDB)

## Архитектура и сетевые маршруты
- **Фронтенд:** `index.html`, `styles.css`, `app.js` отдаются из бакета `notes-cloud-frontend-b1gb7b9je69q6elarar2` с корректными MIME-типами (`text/html`, `text/css`, `application/javascript`).
- **Трафик API:** запросы `/api/...` и `/health` идут через ALB (`46.21.244.57`) в целевую группу на ВМ (`10.10.0.5:8000` / внешний IP `51.250.94.41`).
- **Хранение данных:** `notes-api.service` работает с Serverless YDB (`grpcs://ydb.serverless.yandexcloud.net:2135`) и при старте создаёт таблицу `notes`, если её ещё нет.
- **Сеть и изоляция:** ВМ размещена в подсети VPC с правилами групп безопасности (SG); секреты и ключи в репозиторий не кладутся.

## Структура проекта
```text
notes-cloud-project/
├── app/
│   ├── main.py                  # CRUD API, /health, нормализация YDB_ENDPOINT, работа с YDB
│   └── requirements.txt         # зависимости бэкенда
├── frontend/
│   ├── index.html               # разметка страницы
│   ├── styles.css               # стили
│   └── app.js                   # работа с API и выбор API_BASE
├── terraform/
│   ├── main.tf                  # ресурсы VPC, VM, ALB, бакета, SG
│   ├── variables.tf             # входные переменные
│   ├── outputs.tf               # выходные значения (IP, эндпоинты)
│   ├── cloud-init.yaml.tftpl    # инициализация ВМ, окружение и systemd-юнит
│   └── terraform.tfvars.example # пример переменных (без секретов)
├── .gitignore
└── README.md

## Варианты запуска

### Вариант 1. Просто открыть по ссылке (ничего поднимать не нужно)
1. Перейдите на `http://notes-cloud-frontend-b1gb7b9je69q6elarar2.website.yandexcloud.net/`.
2. Проверьте API через `http://46.21.244.57/health` (должен вернуть `{"status":"ok","storage":"ydb"}`).
3. Выполните CRUD-сценарий в интерфейсе (создание, чтение, редактирование, обновление страницы `F5`, удаление).

### Вариант 2. Локально в памяти (Windows / PowerShell, без YDB)
1. Бэкенд (порт `8000`):
   ```powershell
   cd app
   python -m venv .venv
   .venv\Scripts\pip install --prefer-binary -r requirements.txt
   .venv\Scripts\uvicorn main:app --reload --port 8000
   ```
   *(Если `python` не найден, укажите полный путь к `python.exe`.)*
2. Фронтенд (порт `3000`, в отдельном терминале из корня проекта):
   ```powershell
   python -m http.server 3000 --directory frontend
   ```
3. Проверка:
   - `http://127.0.0.1:8000/health` (вернёт `"storage": "memory"`)
   - `http://127.0.0.1:8000/docs`
   - `http://127.0.0.1:3000`

### Вариант 3. Локально с подключением к Serverless YDB
1. Настройте окружение и зависимости в `app/.venv` (как в Варианте 2).
2. Задайте переменные YDB и авторизации (`ydb.credentials_from_env_variables()`):
   ```powershell
   $env:YDB_ENDPOINT = "grpcs://ydb.serverless.yandexcloud.net:2135"
   $env:YDB_DATABASE = "/ru-central1/..."
   ```
3. Запустите `uvicorn main:app --reload --port 8000` и проверьте, что `/health` возвращает `"storage": "ydb"`.

### Вариант 4. Развёртывание в новом окружении Yandex Cloud (Terraform)
1. Подготовьте переменные (без коммита реальных секретов и state-файлов):
   ```powershell
   cd terraform
   Copy-Item terraform.tfvars.example terraform.tfvars
   ```
   Заполните `terraform.tfvars` (облако, каталог, зона, публичный SSH-ключ, параметры YDB).
2. Проверьте и примените инфраструктуру:
   ```powershell
   terraform init -upgrade=false
   terraform validate
   terraform plan
   terraform apply
   ```
3. Загрузите статику `frontend/*` в созданный бакет Object Storage с правильными `Content-Type` (`text/html`, `text/css`, `application/javascript`).
4. На ВМ проверьте окружение (`/etc/notes-app.env`, включая `YDB_ENDPOINT=grpcs://...` и `YDB_DATABASE`), статус сервиса и API:
   ```bash
   systemctl is-active notes-api.service
   curl -fsS [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)
   ```

