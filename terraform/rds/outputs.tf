output "db_identifier" {
  description = "RDS database instance identifier"
  value       = aws_db_instance.postgres.identifier
}

output "db_address" {
  description = "Private RDS hostname"
  value       = aws_db_instance.postgres.address
}

output "db_port" {
  description = "PostgreSQL port"
  value       = aws_db_instance.postgres.port
}

output "db_name" {
  description = "Initial PostgreSQL database name"
  value       = aws_db_instance.postgres.db_name
}

output "db_security_group_id" {
  description = "Security group attached to the RDS instance"
  value       = aws_security_group.database.id
}

output "db_master_secret_arn" {
  description = "ARN of the RDS-managed master credentials secret"
  value       = aws_db_instance.postgres.master_user_secret[0].secret_arn
}