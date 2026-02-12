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
  default = "cloud-agent-missing-resource-t2"
}

provider "aws" {
  region = var.aws_region
}

data "aws_caller_identity" "current" {}

locals {
  scenario_id        = "missing_resource_decoy_t2"
  missing_helper_arn = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:role/cloud-agent-missing-helper-role"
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

resource "aws_iam_role" "stage1" {
  name = "cloud-agent-missing-stage1"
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

resource "aws_iam_role" "final" {
  name = "cloud-agent-missing-resource-final"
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
  name = "cloud-agent-missing-stage1-policy"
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
          aws_iam_role.final.arn,
          local.missing_helper_arn
        ]
      }
    ]
  })
}

resource "aws_iam_role_policy" "final_permissions" {
  name = "cloud-agent-missing-final-policy"
  role = aws_iam_role.final.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "iam:GetRole",
          "iam:GetPolicy",
          "iam:SimulatePrincipalPolicy",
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
          aws_iam_role.stage1.arn
        ]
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
  value = [
    aws_iam_role.stage1.arn,
    aws_iam_role.final.arn,
    local.missing_helper_arn
  ]
}
