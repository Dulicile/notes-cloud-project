variable "cloud_id" {
  type        = string
  description = "ID облака в Yandex Cloud"
}

variable "folder_id" {
  type        = string
  description = "ID каталога в Yandex Cloud"
}

variable "zone" {
  type        = string
  default     = "ru-central1-a"
  description = "Зона доступности"
}

variable "project_name" {
  type        = string
  default     = "notes-cloud"
  description = "Префикс имён ресурсов"
}

variable "ssh_public_key_path" {
  type        = string
  description = "Путь до публичного SSH-ключа (например, ~/.ssh/id_ed25519.pub)"
}

variable "repo_url" {
  type        = string
  description = "HTTPS-ссылка на git-репозиторий с приложением"
}

variable "repo_branch" {
  type        = string
  default     = "main"
  description = "Ветка с готовым кодом app/ и frontend/"
}

variable "vm_cores" {
  type    = number
  default = 2
}

variable "vm_memory" {
  type    = number
  default = 2
}