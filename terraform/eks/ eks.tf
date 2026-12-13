module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "21.30.2"

  name               = var.cluster_name
  kubernetes_version = "1.34"

  # The cluster API can be reached publicly only from the CIDRs below.
  endpoint_public_access       = true
  endpoint_public_access_cidrs = var.cluster_endpoint_public_access_cidrs

  # Enable API-based access management for the cluster.
  authentication_mode = "API"

  # Grant the IAM identity running Terraform cluster administrator access.
  enable_cluster_creator_admin_permissions = true

  # VPC and subnet configuration.
  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.public_subnets

  # Essential EKS add-ons.
  addons = {
    coredns = {}

    kube-proxy = {}

    vpc-cni = {
      before_compute = true
    }
  }

  # Worker nodes managed by EKS.
  eks_managed_node_groups = {
    hirehub = {
      name               = "hirehub-workers"
      kubernetes_version = "1.34"

      subnet_ids = module.vpc.public_subnets

      instance_types = var.node_instance_types
      capacity_type  = "ON_DEMAND"

      min_size     = var.node_min_size
      desired_size = var.node_desired_size
      max_size     = var.node_max_size

      disk_size = var.node_disk_size

      # Grants the node role permissions for the VPC CNI add-on.
      # For a more secure production setup, move this to a dedicated
      # workload identity for the VPC CNI service account.
      iam_role_attach_cni_policy = true
    }
  }
}