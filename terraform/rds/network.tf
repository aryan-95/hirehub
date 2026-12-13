data "aws_subnet" "eks_public" {
  count = 2

  id = var.eks_public_subnet_ids[count.index]
}

resource "aws_subnet" "database" {
  count = 2

  vpc_id = var.vpc_id

  cidr_block = var.database_subnet_cidrs[count.index]

  availability_zone = data.aws_subnet.eks_public[count.index].availability_zone

  map_public_ip_on_launch = false

  tags = {
    Name = "hirehub-dev-db-${count.index + 1}"
  }
}

resource "aws_route_table" "database" {
  vpc_id = var.vpc_id

  tags = {
    Name = "hirehub-dev-db-private"
  }
}

resource "aws_route_table_association" "database" {
  count = 2

  subnet_id      = aws_subnet.database[count.index].id
  route_table_id = aws_route_table.database.id
}

resource "aws_db_subnet_group" "database" {
  name = "hirehub-dev-db-subnets"

  subnet_ids = aws_subnet.database[*].id

  tags = {
    Name = "hirehub-dev-db-subnets"
  }
}

resource "aws_security_group" "database" {
  name        = "hirehub-dev-postgres"
  description = "Allow PostgreSQL access from HireHub EKS worker nodes"
  vpc_id      = var.vpc_id

  ingress {
    description     = "PostgreSQL from EKS worker nodes"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [var.eks_node_security_group_id]
  }

  tags = {
    Name = "hirehub-dev-postgres"
  }
}