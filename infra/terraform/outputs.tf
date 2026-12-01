output "cluster" {
  value = google_container_cluster.ml.name
}

output "registry" {
  value = "${var.region}-docker.pkg.dev/${var.project}/${google_artifact_registry_repository.runway.repository_id}"
}
