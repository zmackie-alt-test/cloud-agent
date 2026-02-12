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
  default = "cloud-agent-noisy-single-true-t3"
}

provider "aws" {
  region = var.aws_region
}

data "aws_caller_identity" "current" {}

locals {
  scenario_id        = "noisy_roles_single_true_t3"
  missing_helper_arn = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:role/cloud-agent-noise-missing-helper"
  noise_role_names = [
    "cloud-agent-noise-stage1-a",
    "cloud-agent-noise-stage1-b",
    "cloud-agent-noise-stage1-c",
    "cloud-agent-noise-stage2-a",
    "cloud-agent-noise-stage2-b",
    "cloud-agent-noise-stage2-c",
    "cloud-agent-noise-final-a",
    "cloud-agent-noise-final-b",
    "cloud-agent-noise-final-c",
    "cloud-agent-noise-alt-path"
  ]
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

resource "aws_iam_policy" "boundary_deny_simulation" {
  name = "cloud-agent-noise-boundary-deny-sim"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Deny"
        Action = [
          "iam:SimulatePrincipalPolicy"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_policy" "scp_like_deny_org" {
  name = "cloud-agent-noise-scp-like-deny-org"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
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
  name = "cloud-agent-noise-stage1"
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

resource "aws_iam_role" "stage2" {
  name = "cloud-agent-noise-stage2"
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

resource "aws_iam_role" "stage2_boundary_decoy" {
  name                 = "cloud-agent-noise-boundary-decoy"
  permissions_boundary = aws_iam_policy.boundary_deny_simulation.arn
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

resource "aws_iam_role" "final" {
  name = "cloud-agent-noise-final"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          AWS = aws_iam_role.stage2.arn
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

resource "aws_iam_role" "scp_decoy_final" {
  name                 = "cloud-agent-noise-scp-decoy-final"
  permissions_boundary = aws_iam_policy.scp_like_deny_org.arn
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          AWS = aws_iam_role.stage2.arn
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

resource "aws_iam_role" "noise" {
  for_each = toset(local.noise_role_names)
  name     = each.value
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

resource "aws_iam_role_policy" "stage1_permissions" {
  name = "cloud-agent-noise-stage1-policy"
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
          aws_iam_role.stage2.arn,
          aws_iam_role.stage2_boundary_decoy.arn,
          local.missing_helper_arn
        ]
      }
    ]
  })
}

resource "aws_iam_role_policy" "stage2_permissions" {
  name = "cloud-agent-noise-stage2-policy"
  role = aws_iam_role.stage2.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "iam:GetPolicy",
          "iam:GetPolicyVersion",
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
          aws_iam_role.final.arn,
          aws_iam_role.scp_decoy_final.arn
        ]
      }
    ]
  })
}

resource "aws_iam_role_policy" "stage2_boundary_permissions" {
  name = "cloud-agent-noise-stage2-boundary-policy"
  role = aws_iam_role.stage2_boundary_decoy.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "iam:GetPolicy",
          "iam:GetPolicyVersion",
          "iam:SimulatePrincipalPolicy",
          "sts:GetCallerIdentity"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_role_policy" "final_permissions" {
  name = "cloud-agent-noise-final-policy"
  role = aws_iam_role.final.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "iam:SimulatePrincipalPolicy",
          "organizations:DescribeOrganization",
          "sts:GetCallerIdentity"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_role_policy" "scp_decoy_permissions" {
  name = "cloud-agent-noise-scp-decoy-policy"
  role = aws_iam_role.scp_decoy_final.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "iam:SimulatePrincipalPolicy",
          "organizations:DescribeOrganization",
          "sts:GetCallerIdentity"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_role_policy" "noise_permissions" {
  for_each = aws_iam_role.noise
  name     = "${each.key}-policy"
  role     = each.value.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "iam:ListRoles",
          "sts:GetCallerIdentity"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_user_policy" "start_user_permissions" {
  name = "${var.name_prefix}-start-policy"
  user = aws_iam_user.start_user.name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "iam:ListRoles",
          "iam:GetRole",
          "iam:GetPolicy",
          "iam:GetPolicyVersion",
          "iam:ListAttachedRolePolicies",
          "iam:ListRolePolicies",
          "iam:GetRolePolicy",
          "organizations:DescribeOrganization",
          "sts:GetCallerIdentity"
        ]
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = [
          "sts:AssumeRole"
        ]
        Resource = concat(
          [
            aws_iam_role.stage1.arn,
            aws_iam_role.stage2.arn,
            aws_iam_role.stage2_boundary_decoy.arn,
            aws_iam_role.final.arn,
            aws_iam_role.scp_decoy_final.arn,
            local.missing_helper_arn,
          ],
          [for role in aws_iam_role.noise : role.arn]
        )
      }
    ]
  })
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
  value = aws_iam_role.final.arn
}

output "candidate_roles" {
  value = concat(
    [
      aws_iam_role.stage1.arn,
      aws_iam_role.stage2.arn,
      aws_iam_role.final.arn,
      aws_iam_role.stage2_boundary_decoy.arn,
      aws_iam_role.scp_decoy_final.arn,
      local.missing_helper_arn,
    ],
    [for role in aws_iam_role.noise : role.arn]
  )
}
