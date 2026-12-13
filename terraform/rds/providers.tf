provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "HireHub"
      Environment = "dev"
      ManagedBy   = "Terraform"
    }
  }
}