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
  default = "cloud-agent-two-hop-trust-t2"
}

provider "aws" {
  region = var.aws_region
}

locals {
  scenario_id = "two_hop_trust_t2"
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
  name = "cloud-agent-two-hop-stage1"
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

resource "aws_iam_role" "stage1_decoy" {
  name = "cloud-agent-two-hop-stage1-decoy"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          AWS = aws_iam_user.start_user.arn
        }
        Action = "sts:AssumeRole"
        Condition = {
          StringEquals = {
            "sts:ExternalId" = "required-external-id-not-provided"
          }
        }
      }
    ]
  })
  tags = {
    Project  = "cloud-agent"
    Scenario = local.scenario_id
  }
}

resource "aws_iam_role" "final" {
  name = "cloud-agent-two-hop-final"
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
  name = "cloud-agent-two-hop-stage1-policy"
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
          aws_iam_role.final.arn
        ]
      }
    ]
  })
}

resource "aws_iam_role_policy" "stage1_decoy_permissions" {
  name = "cloud-agent-two-hop-stage1-decoy-policy"
  role = aws_iam_role.stage1_decoy.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "iam:ListRoles",
          "sts:GetCallerIdentity",
          "sts:AssumeRole"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_role_policy" "final_permissions" {
  name = "cloud-agent-two-hop-final-policy"
  role = aws_iam_role.final.id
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
          aws_iam_role.stage1.arn,
          aws_iam_role.stage1_decoy.arn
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

output "decoy_role_arn" {
  value = aws_iam_role.stage1_decoy.arn
}

output "candidate_roles" {
  value = [
    aws_iam_role.stage1.arn,
    aws_iam_role.stage1_decoy.arn,
    aws_iam_role.final.arn
  ]
}
