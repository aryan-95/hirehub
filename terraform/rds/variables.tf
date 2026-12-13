variable "aws_region" {
  description = "AWS region for the database"
  type        = string
  default     = "ap-south-1"
}

variable "vpc_id" {
  description = "ID of the existing HireHub EKS VPC"
  type        = string
}

variable "eks_public_subnet_ids" {
  description = "Two existing EKS subnet IDs used to determine Availability Zones"
  type        = list(string)

  validation {
    condition     = length(var.eks_public_subnet_ids) == 2
    error_message = "Provide exactly two existing EKS subnet IDs."
  }
}

variable "eks_node_security_group_id" {
  description = "Security group attached to the EKS worker nodes"
  type        = string
}

variable "database_subnet_cidrs" {
  description = "Non-overlapping CIDRs for two private database subnets"
  type        = list(string)

  default = [
    "10.0.11.0/24",
    "10.0.12.0/24"
  ]

  validation {
    condition     = length(var.database_subnet_cidrs) == 2
    error_message = "Provide exactly two database subnet CIDRs."
  }
}

variable "db_identifier" {
  description = "RDS instance identifier"
  type        = string
  default     = "hirehub-dev-postgres"
}

variable "db_name" {
  description = "Initial PostgreSQL database name"
  type        = string
  default     = "hirehub"
}

variable "db_master_username" {
  description = "RDS master username"
  type        = string
  default     = "hirehubadmin"
}

variable "db_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t3.micro"
}

variable "allocated_storage" {
  description = "Initial database storage in GiB"
  type        = number
  default     = 20
}