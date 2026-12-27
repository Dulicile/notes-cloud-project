output "alb_ip" {
  value = yandex_alb_load_balancer.alb.listener[0].endpoint[0].address[0].external_ipv4_address[0].address
}

output "app_url" {
  value = "http://${yandex_alb_load_balancer.alb.listener[0].endpoint[0].address[0].external_ipv4_address[0].address}"
}

output "backend_vm_internal_ip" {
  value = yandex_compute_instance.backend_vm.network_interface[0].ip_address
}

output "bucket_name" {
  value = yandex_storage_bucket.frontend_bucket.bucket
}

output "ydb_endpoint" {
  value = yandex_ydb_database_serverless.notes_db.ydb_api_endpoint
}

output "ydb_database" {
  value = yandex_ydb_database_serverless.notes_db.database_path
}
