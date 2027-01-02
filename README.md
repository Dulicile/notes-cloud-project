# Облачный сервис заметок (FastAPI + Serverless YDB + Yandex Cloud)

Веб-приложение с полным CRUD для заметок: статика размещается в Yandex Object Storage, трафик к API маршрутизируется через Yandex Application Load Balancer (ALB) на Compute VM с FastAPI, а данные хранятся в Serverless YDB. Наблюдаемость и алерты настроены в Yandex Monium.

## Стек и версии
- **Backend:** Python 3.12+ (локально проверялось на 3.14), FastAPI, Uvicorn, Pydantic, `ydb`, `requests`
- **Frontend:** HTML, CSS, Vanilla JS (статика для Yandex Object Storage)
- **Database (Serverless):** Yandex Managed Service for YDB (Serverless)
- **Networking & Hosting:** Yandex VPC, Yandex Application Load Balancer (ALB), Compute Cloud VM (`cloud-init`, `systemd`), Yandex Object Storage
- **Observability:** Yandex Monium (дашборды и алерты)
- **IaC:** Terraform (корневой проект в `terraform/`)

## Архитектура и сетевые маршруты
- **Фронтенд:** статика (`index.html`, `styles.css`, `app.js`) в бакете `notes-cloud-frontend-b1gb7b9je69q6elarar2` (открывается по `http://notes-cloud-frontend-b1gb7b9je69q6elarar2.website.yandexcloud.net/`).
- **Трафик API:** клиент обращается к ALB (`http://46.21.244.57/api/...`), который проксирует запросы в целевую группу на ВМ (`10.10.0.5:8000` / `51.250.94.41`) и проверяет `/health`.
- **Хранение данных:** FastAPI (`notes-api.service`) работает с Serverless YDB (`grpcs://ydb.serverless.yandexcloud.net:2135`) через сервисный аккаунт ВМ / переменные окружения.
- **Сеть и изоляция:** ВМ находится в подсети VPC с правилами групп безопасности (SG); доступ к БД идёт по защищённому каналу, лишние порты наружу не открываются.

## Структура проекта
```text
notes-cloud-project/
├── app/
│   ├── main.py                  # CRUD API, /health, нормализация YDB_ENDPOINT, работа с YDB
│   └── requirements.txt         # зависимости бэкенда (включая requests)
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
