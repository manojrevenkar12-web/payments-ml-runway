variable "project" {
  type        = string
  description = "GCP project for the ML platform"
}

variable "region" {
  type    = string
  default = "europe-west1"
}

variable "gpu_max_nodes" {
  type        = number
  default     = 4
  description = "Upper bound of the L4 pool; the lower bound is 0 so idle GPUs cost nothing"
}
