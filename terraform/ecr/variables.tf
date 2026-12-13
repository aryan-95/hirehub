variable "aws_region" {
  description = "AWS region where HireHub images are stored"
  type        = string
  default     = "ap-south-1"
}

variable "services" {
  description = "HireHub services requiring an ECR repository"
  type        = set(string)

  default = [
    "auth",
    "jobs",
    "applications",
    "notifications",
    "frontend"
  ]
}