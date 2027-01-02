terraform {
  required_version = ">= 1.6.0"

  required_providers {
    yandex = {
      source  = "yandex-cloud/yandex"
      version = ">= 0.130.0"
    }
  }
}

provider "yandex" {
  cloud_id  = var.cloud_id
  folder_id = var.folder_id
  zone      = var.zone
}

data "yandex_compute_image" "ubuntu_2404" {
  family = "ubuntu-2404-lts"
}

# Сервисный аккаунт для ВМ и доступа к YDB
resource "yandex_iam_service_account" "app_sa" {
  name        = "${var.project_name}-sa"
  description = "Service account for VM and Serverless YDB access"
}

resource "yandex_resourcemanager_folder_iam_member" "ydb_editor" {
  folder_id = var.folder_id
  role      = "ydb.editor"
  member    = "serviceAccount:${yandex_iam_service_account.app_sa.id}"
}

resource "yandex_resourcemanager_folder_iam_member" "storage_editor" {
  folder_id = var.folder_id
  role      = "storage.editor"
  member    = "serviceAccount:${yandex_iam_service_account.app_sa.id}"
}

resource "yandex_iam_service_account_static_access_key" "storage_key" {
  service_account_id = yandex_iam_service_account.app_sa.id
}

# Сеть и подсеть
resource "yandex_vpc_network" "main" {
  name = "${var.project_name}-net"
}

resource "yandex_vpc_subnet" "main" {
  name           = "${var.project_name}-subnet-${var.zone}"
  zone           = var.zone
  network_id     = yandex_vpc_network.main.id
  v4_cidr_blocks = ["10.10.0.0/24"]
}

# Security Group для ALB и SSH-доступа к ВМ
resource "yandex_vpc_security_group" "edge_sg" {
  name       = "${var.project_name}-edge-sg"
  network_id = yandex_vpc_network.main.id

  ingress {
    protocol       = "TCP"
    port           = 80
    v4_cidr_blocks = ["0.0.0.0/0"]
    description    = "HTTP to ALB"
  }

  ingress {
    protocol       = "TCP"
    port           = 22
    v4_cidr_blocks = ["0.0.0.0/0"]
    description    = "SSH access (лучше сузить до своего IP)"
  }

  egress {
    protocol       = "ANY"
    v4_cidr_blocks = ["0.0.0.0/0"]
  }
}

# Security Group для ВМ: снаружи закрыта, пускает только порт 8000 из подсети/ALB и SSH
resource "yandex_vpc_security_group" "backend_sg" {
  name       = "${var.project_name}-backend-sg"
  network_id = yandex_vpc_network.main.id

  ingress {
    protocol          = "TCP"
    port              = 8000
    security_group_id = yandex_vpc_security_group.edge_sg.id
    description       = "Backend traffic from ALB/edge SG"
  }

  ingress {
    protocol       = "TCP"
    port           = 22
    v4_cidr_blocks = ["0.0.0.0/0"]
    description    = "SSH for admin/debug"
  }

  egress {
    protocol       = "ANY"
    v4_cidr_blocks = ["0.0.0.0/0"]
  }
}

# Serverless YDB
resource "yandex_ydb_database_serverless" "notes_db" {
  name        = "${var.project_name}-ydb"
  location_id = "ru-central1"
}

# ВМ с бэкендом
resource "yandex_compute_instance" "backend_vm" {
  name                      = "${var.project_name}-vm"
  platform_id               = "standard-v3"
  zone                      = var.zone
  service_account_id        = yandex_iam_service_account.app_sa.id
  allow_stopping_for_update = true

  resources {
    cores  = var.vm_cores
    memory = var.vm_memory
  }

  boot_disk {
    initialize_params {
      image_id = data.yandex_compute_image.ubuntu_2404.id
      size     = 20
      type     = "network-hdd"
    }
  }

  network_interface {
    subnet_id          = yandex_vpc_subnet.main.id
    nat                = true
    security_group_ids = [yandex_vpc_security_group.backend_sg.id]
  }

  metadata = {
    ssh-keys = join("\n", [
     "ubuntu:${file(var.ssh_public_key_path)}",
     "ubuntu:ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIM3Llis+EVQZkLEFFNrStW6haG19/ytCvnapscfNy6ud pc@DESKTOP-GCVO76N",
    ])
    user-data = templatefile("${path.module}/cloud-init.yaml.tftpl", {
      ydb_endpoint = yandex_ydb_database_serverless.notes_db.ydb_api_endpoint
      ydb_database = yandex_ydb_database_serverless.notes_db.database_path
      repo_url     = var.repo_url
      repo_branch  = var.repo_branch
    })
  }

  depends_on = [yandex_resourcemanager_folder_iam_member.ydb_editor]
}

# Публичный бакет Object Storage под фронтенд
resource "yandex_storage_bucket" "frontend_bucket" {
  bucket     = "${var.project_name}-frontend-${yandex_resourcemanager_folder_iam_member.storage_editor.folder_id}"
  access_key = yandex_iam_service_account_static_access_key.storage_key.access_key
  secret_key = yandex_iam_service_account_static_access_key.storage_key.secret_key
  acl        = "public-read"

  website {
    index_document = "index.html"
    error_document = "index.html"
  }
}

locals {
  frontend_files = {
    "index.html" = {
      source = "${path.module}/../frontend/index.html"
      mime   = "text/html"
    }
    "styles.css" = {
      source = "${path.module}/../frontend/styles.css"
      mime   = "text/css"
    }
    "app.js" = {
      source = "${path.module}/../frontend/app.js"
      mime   = "application/javascript"
    }
  }
}

resource "yandex_storage_object" "frontend_assets" {
  for_each = local.frontend_files

  bucket       = yandex_storage_bucket.frontend_bucket.bucket
  key          = each.key
  source       = each.value.source
  content_type = each.value.mime
  acl          = "public-read"
}

# Целевая группа и бэкенд ALB -> ВМ:8000, healthcheck GET /health
resource "yandex_alb_target_group" "backend_tg" {
  name = "${var.project_name}-tg"

  target {
    subnet_id  = yandex_vpc_subnet.main.id
    ip_address = yandex_compute_instance.backend_vm.network_interface[0].ip_address
  }
}

resource "yandex_alb_backend_group" "backend_bg" {
  name = "${var.project_name}-bg"

  http_backend {
    name             = "api-backend"
    weight           = 1
    port             = 8000
    target_group_ids = [yandex_alb_target_group.backend_tg.id]

    healthcheck {
      timeout  = "3s"
      interval = "5s"
      http_healthcheck {
        path = "/health"
      }
    }
  }
}

resource "yandex_alb_backend_group" "frontend_bg" {
  name = "${var.project_name}-static-bg"

  http_backend {
    name             = "object-storage-static"
    weight           = 1
    port             = 8000
    target_group_ids = [yandex_alb_target_group.backend_tg.id]
  }
}

resource "yandex_alb_http_router" "router" {
  name = "${var.project_name}-router"
}

resource "yandex_alb_virtual_host" "vhost" {
  name           = "${var.project_name}-vhost"
  http_router_id = yandex_alb_http_router.router.id

  route {
    name = "api-route"
    http_route {
      http_match {
        path {
          prefix = "/api"
        }
      }
      http_route_action {
        backend_group_id = yandex_alb_backend_group.backend_bg.id
        timeout          = "15s"
      }
    }
  }

  route {
    name = "root-static-route"
    http_route {
      http_match {
        path {
          prefix = "/"
        }
      }
      http_route_action {
        backend_group_id = yandex_alb_backend_group.frontend_bg.id
        timeout          = "15s"
      }
    }
  }
}

resource "yandex_alb_load_balancer" "alb" {
  name               = "${var.project_name}-alb"
  network_id         = yandex_vpc_network.main.id
  security_group_ids = [yandex_vpc_security_group.edge_sg.id]

  allocation_policy {
    location {
      zone_id   = var.zone
      subnet_id = yandex_vpc_subnet.main.id
    }
  }

  listener {
    name = "http-listener"
    endpoint {
      address {
        external_ipv4_address {}
      }
      ports = [80]
    }
    http {
      handler {
        http_router_id = yandex_alb_http_router.router.id
      }
    }
  }
}
