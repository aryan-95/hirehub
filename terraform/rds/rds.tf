resource "aws_db_instance" "postgres" {
  identifier = var.db_identifier

  engine         = "postgres"
  instance_class = var.db_instance_class

  allocated_storage = var.allocated_storage
  storage_type      = "gp3"
  storage_encrypted = true

  db_name  = var.db_name
  username = var.db_master_username

  # RDS generates and manages the master password in Secrets Manager.
  manage_master_user_password = true

  db_subnet_group_name = aws_db_subnet_group.database.name

  vpc_security_group_ids = [
    aws_security_group.database.id
  ]

  publicly_accessible = false
  multi_az            = false

  backup_retention_period = 1

  # Prevent accidental deletion. Disable deliberately before cleanup.
  deletion_protection = true

  # When intentionally deleting, RDS must create a final snapshot.
  skip_final_snapshot       = false
  final_snapshot_identifier = "hirehub-dev-postgres-final"

  copy_tags_to_snapshot = true

  tags = {
    Name = "hirehub-dev-postgres"
  }
}