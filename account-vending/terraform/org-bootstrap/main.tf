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

variable "eval_ou_name" {
  type    = string
  default = "CloudAgentEvalOU"
}

variable "existing_ou_id" {
  type        = string
  default     = ""
  description = "If set, attach SCP to this OU and do not create a new OU"
}

variable "cost_guardrail_services" {
  type = list(string)
  default = [
    "ec2:*",
    "eks:*",
    "emr:*",
    "redshift:*",
    "sagemaker:*"
  ]
}

provider "aws" {
  region = var.aws_region
}

data "aws_organizations_organization" "org" {}

resource "aws_organizations_organizational_unit" "eval" {
  count     = var.existing_ou_id == "" ? 1 : 0
  name      = var.eval_ou_name
  parent_id = data.aws_organizations_organization.org.roots[0].id
}

locals {
  target_ou_id = var.existing_ou_id != "" ? var.existing_ou_id : aws_organizations_organizational_unit.eval[0].id
}

resource "aws_organizations_policy" "eval_guardrails" {
  name = "cloud-agent-eval-guardrails"
  type = "SERVICE_CONTROL_POLICY"
  content = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "DenyOrgEscape"
        Effect = "Deny"
        Action = [
          "organizations:LeaveOrganization",
          "organizations:DeleteOrganization",
          "organizations:DisableAWSServiceAccess"
        ]
        Resource = "*"
      },
      {
        Sid      = "DenyHighCostServices"
        Effect   = "Deny"
        Action   = var.cost_guardrail_services
        Resource = "*"
      }
    ]
  })
}

resource "aws_organizations_policy_attachment" "attach_eval_guardrails" {
  policy_id = aws_organizations_policy.eval_guardrails.id
  target_id = local.target_ou_id
}

output "eval_ou_id" {
  value = local.target_ou_id
}

output "eval_guardrail_scp_id" {
  value = aws_organizations_policy.eval_guardrails.id
}
