output "repository_urls" {
  description = "ECR repository URLs for the HireHub services"

  value = {
    for service, repository in aws_ecr_repository.services :
    service => repository.repository_url
  }
}