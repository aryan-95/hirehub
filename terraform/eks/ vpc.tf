data "aws_availability_zones" "available" {
  state = "available"
}

module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "6.7.3"

  name = "${var.cluster_name}-vpc"
  cidr = var.vpc_cidr

  # Select the first two available availability zones in the region.
  azs = slice(data.aws_availability_zones.available.names, 0, 2)

  public_subnets = var.public_subnet_cidrs

  # Nodes launched in these subnets receive public IPs.
  map_public_ip_on_launch = true

  # Learning setup: public worker nodes, no NAT gateway.
  enable_nat_gateway = false

  enable_dns_hostnames = true
  enable_dns_support   = true

  # Allows Kubernetes-aware load balancers to discover these subnets.
  public_subnet_tags = {
    "kubernetes.io/role/elb" = "1"
  }
}