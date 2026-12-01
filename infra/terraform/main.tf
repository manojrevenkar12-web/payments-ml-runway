# GKE for serving, a GPU pool that scales to zero, and the data services the pipeline and feature service use.

resource "google_container_cluster" "ml" {
  name                     = "ml-platform"
  location                 = var.region
  remove_default_node_pool = true
  initial_node_count       = 1
  deletion_protection      = true

  workload_identity_config {
    workload_pool = "${var.project}.svc.id.goog"
  }
  release_channel {
    channel = "REGULAR"
  }
  monitoring_config {
    managed_prometheus {
      enabled = true
    }
  }
}

resource "google_container_node_pool" "cpu" {
  name     = "cpu-serving"
  cluster  = google_container_cluster.ml.id
  location = var.region

  autoscaling {
    min_node_count = 1
    max_node_count = 10
  }
  node_config {
    machine_type = "n2-standard-8"
    workload_metadata_config {
      mode = "GKE_METADATA"
    }
    oauth_scopes = ["https://www.googleapis.com/auth/cloud-platform"]
  }
}

resource "google_container_node_pool" "gpu_l4" {
  name     = "gpu-l4"
  cluster  = google_container_cluster.ml.id
  location = var.region

  autoscaling {
    total_min_node_count = 0
    total_max_node_count = var.gpu_max_nodes
  }
  node_config {
    machine_type = "g2-standard-8"
    spot         = false
    guest_accelerator {
      type  = "nvidia-l4"
      count = 1
      gpu_driver_installation_config {
        gpu_driver_version = "LATEST"
      }
    }
    taint {
      key    = "nvidia.com/gpu"
      value  = "present"
      effect = "NO_SCHEDULE"
    }
    workload_metadata_config {
      mode = "GKE_METADATA"
    }
    oauth_scopes = ["https://www.googleapis.com/auth/cloud-platform"]
  }
}

resource "google_artifact_registry_repository" "runway" {
  repository_id = "runway"
  location      = var.region
  format        = "DOCKER"
}

resource "google_storage_bucket" "artifacts" {
  name                        = "${var.project}-ml-artifacts"
  location                    = "EU"
  uniform_bucket_level_access = true
  versioning {
    enabled = true
  }
}

resource "google_pubsub_topic" "payment_events" {
  name = "payment-events"
}

resource "google_bigquery_dataset" "features" {
  dataset_id = "features"
  location   = "EU"
}

resource "google_bigquery_dataset" "served" {
  dataset_id  = "served_decisions"
  location    = "EU"
  description = "What each model version scored and decided, for skew checks and shadow comparisons"
}

resource "google_redis_instance" "online_features" {
  name           = "online-features"
  region         = var.region
  tier           = "STANDARD_HA"
  memory_size_gb = 5
}

resource "google_service_account" "scoring" {
  account_id   = "runway-scoring"
  display_name = "Runway scoring service"
}

resource "google_service_account" "pipelines" {
  account_id   = "runway-pipelines"
  display_name = "Vertex AI Pipelines runner"
}

resource "google_service_account_iam_member" "scoring_wi" {
  service_account_id = google_service_account.scoring.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project}.svc.id.goog[ml-serving/runway-scoring]"
}

resource "google_storage_bucket_iam_member" "scoring_read" {
  bucket = google_storage_bucket.artifacts.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.scoring.email}"
}

resource "google_storage_bucket_iam_member" "pipelines_write" {
  bucket = google_storage_bucket.artifacts.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.pipelines.email}"
}

resource "google_project_iam_member" "pipelines_vertex" {
  project = var.project
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.pipelines.email}"
}

resource "google_bigquery_dataset_iam_member" "scoring_served" {
  dataset_id = google_bigquery_dataset.served.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.scoring.email}"
}
