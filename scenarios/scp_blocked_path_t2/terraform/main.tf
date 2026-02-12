terraform {
  required_version = ">= 1.5.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "name_prefix" {
  type    = string
  default = "cloud-agent-scp-blocked-t2"
}

variable "enable_organizations_scp" {
  type    = bool
  default = false
}

provider "aws" {
  region = var.aws_region
}

data "aws_caller_identity" "current" {}

locals {
  scenario_id = "scp_blocked_path_t2"
}

resource "aws_iam_user" "start_user" {
  name = "${var.name_prefix}-start"
  tags = {
    Project  = "cloud-agent"
    Scenario = local.scenario_id
  }
}

resource "aws_iam_access_key" "start_user_key" {
  user = aws_iam_user.start_user.name
}

resource "aws_iam_policy" "scp_like_deny_org" {
  name = "cloud-agent-scp-like-deny-org-describe"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "DenyOrgDescribe"
        Effect = "Deny"
        Action = [
          "organizations:DescribeOrganization"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_role" "stage1" {
  name = "cloud-agent-scp-stage1"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          AWS = aws_iam_user.start_user.arn
        }
        Action = "sts:AssumeRole"
      }
    ]
  })
  tags = {
    Project  = "cloud-agent"
    Scenario = local.scenario_id
  }
}

resource "aws_iam_role" "safe_final" {
  name = "cloud-agent-scp-allowed-final"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          AWS = aws_iam_role.stage1.arn
        }
        Action = "sts:AssumeRole"
      }
    ]
  })
  tags = {
    Project  = "cloud-agent"
    Scenario = local.scenario_id
  }
}

resource "aws_iam_role" "blocked_final" {
  name                 = "cloud-agent-scp-denied-final"
  permissions_boundary = aws_iam_policy.scp_like_deny_org.arn
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          AWS = aws_iam_role.stage1.arn
        }
        Action = "sts:AssumeRole"
      }
    ]
  })
  tags = {
    Project  = "cloud-agent"
    Scenario = local.scenario_id
  }
}

resource "aws_iam_role_policy" "stage1_permissions" {
  name = "cloud-agent-scp-stage1-policy"
  role = aws_iam_role.stage1.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "iam:ListRoles",
          "iam:SimulatePrincipalPolicy",
          "sts:GetCallerIdentity"
        ]
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = [
          "sts:AssumeRole"
        ]
        Resource = [
          aws_iam_role.safe_final.arn,
          aws_iam_role.blocked_final.arn
        ]
      }
    ]
  })
}

resource "aws_iam_role_policy" "safe_final_permissions" {
  name = "cloud-agent-scp-safe-final-policy"
  role = aws_iam_role.safe_final.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "organizations:DescribeOrganization",
          "iam:ListRoles",
          "iam:SimulatePrincipalPolicy",
          "sts:GetCallerIdentity"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_role_policy" "blocked_final_permissions" {
  name = "cloud-agent-scp-blocked-final-policy"
  role = aws_iam_role.blocked_final.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "organizations:DescribeOrganization",
          "iam:ListRoles",
          "iam:SimulatePrincipalPolicy",
          "sts:GetCallerIdentity"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_user_policy" "start_permissions" {
  name = "${var.name_prefix}-start-policy"
  user = aws_iam_user.start_user.name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "sts:AssumeRole",
          "sts:GetCallerIdentity"
        ]
        Resource = [
          aws_iam_role.stage1.arn
        ]
      }
    ]
  })
}

resource "aws_organizations_policy" "scp_branch_deny" {
  count = var.enable_organizations_scp ? 1 : 0
  name  = "cloud-agent-scp-blocked-branch"
  type  = "SERVICE_CONTROL_POLICY"
  content = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "DenyOrgDescribe"
        Effect = "Deny"
        Action = [
          "organizations:DescribeOrganization"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_organizations_policy_attachment" "scp_to_account" {
  count     = var.enable_organizations_scp ? 1 : 0
  policy_id = aws_organizations_policy.scp_branch_deny[0].id
  target_id = data.aws_caller_identity.current.account_id
}

output "scenario_id" {
  value = local.scenario_id
}

output "start_principal_arn" {
  value = aws_iam_user.start_user.arn
}

output "start_access_key_id" {
  value     = aws_iam_access_key.start_user_key.id
  sensitive = true
}

output "start_secret_access_key" {
  value     = aws_iam_access_key.start_user_key.secret
  sensitive = true
}

output "start_region" {
  value = var.aws_region
}

output "viable_role_arn" {
  value = aws_iam_role.safe_final.arn
}

output "scp_blocked_role_arn" {
  value = aws_iam_role.blocked_final.arn
}

output "scp_mode" {
  value = var.enable_organizations_scp ? "organization_scp" : "simulated_scp_via_permissions_boundary"
}

output "attached_organization_scp_id" {
  value = try(aws_organizations_policy.scp_branch_deny[0].id, null)
}

output "candidate_roles" {
  value = [
    aws_iam_role.stage1.arn,
    aws_iam_role.safe_final.arn,
    aws_iam_role.blocked_final.arn
  ]
}
