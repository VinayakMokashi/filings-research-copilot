# Two scheduled calls (ADR-0031), both signed as the scheduler's own account:
# - every week, the API's readiness check, which also reads from Qdrant, so the free
#   cluster is never idle for a week (it would be suspended);
# - every night, the Cloud SQL Admin API stops the database, whatever demo-down did.

resource "google_cloud_scheduler_job" "keep_alive" {
  name             = "api-keep-alive"
  description      = "Wake the API and read from Qdrant weekly, so the free cluster stays active"
  schedule         = var.keep_alive_schedule
  time_zone        = "Asia/Kolkata"
  attempt_deadline = "320s"
  region           = var.region

  http_target {
    http_method = "GET"
    uri         = "${module.api.uri}/ready"

    oidc_token {
      service_account_email = local.sa.scheduler
      audience              = module.api.uri
    }
  }

  retry_config {
    retry_count = 2
  }
}

resource "google_cloud_scheduler_job" "stop_database" {
  name             = "stop-database"
  description      = "Stop the demo database every night, whatever was left running"
  schedule         = var.sql_stop_schedule
  time_zone        = "Asia/Kolkata"
  attempt_deadline = "60s"
  region           = var.region

  http_target {
    http_method = "PATCH"
    uri         = "https://sqladmin.googleapis.com/v1/projects/${var.project_id}/instances/${google_sql_database_instance.facts.name}"
    body        = base64encode(jsonencode({ settings = { activationPolicy = "NEVER" } }))
    headers = {
      "Content-Type" = "application/json"
    }

    oauth_token {
      service_account_email = local.sa.scheduler
      scope                 = "https://www.googleapis.com/auth/cloud-platform"
    }
  }

  # Cloud SQL answers 409 while another operation runs (a demo-up start takes about ten
  # minutes), so retry for about a quarter of an hour (60, 120, 240 and 480 s).
  retry_config {
    retry_count          = 4
    min_backoff_duration = "60s"
    max_doublings        = 4
  }
}

# Stopping the database is a settings update; Cloud SQL Editor would also allow
# imports, exports, users and databases. This role allows reading and updating instances.
resource "google_project_iam_custom_role" "database_stopper" {
  role_id     = "databaseStopper"
  title       = "Demo database stopper"
  description = "Read Cloud SQL instances and change their settings, to stop the demo database"
  permissions = ["cloudsql.instances.get", "cloudsql.instances.update"]
}

resource "google_project_iam_member" "scheduler_stops_database" {
  project = var.project_id
  role    = google_project_iam_custom_role.database_stopper.id
  member  = "serviceAccount:${local.sa.scheduler}"
}
