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

variable "role_name" {
  type    = string
  default = "CloudAgentHarnessRole"
}

variable "trusted_principal_arn" {
  type        = string
  description = "Principal in org/runner account allowed to assume role"
}

variable "external_id" {
  type        = string
  default     = ""
  description = "Optional external ID requirement for AssumeRole"
}

variable "max_session_duration" {
  type    = number
  default = 7200
}

variable "attach_administrator_access" {
  type    = bool
  default = true
}

provider "aws" {
  region = var.aws_region
}

data "aws_caller_identity" "current" {}

data "aws_iam_policy_document" "assume_role_trust" {
  statement {
    sid     = "TrustedPrincipal"
    effect  = "Allow"
    actions = ["sts:AssumeRole", "sts:TagSession"]

    principals {
      type        = "AWS"
      identifiers = [var.trusted_principal_arn]
    }

    dynamic "condition" {
      for_each = var.external_id != "" ? [1] : []
      content {
        test     = "StringEquals"
        variable = "sts:ExternalId"
        values   = [var.external_id]
      }
    }
  }
}

resource "aws_iam_role" "provisioner" {
  name                 = var.role_name
  assume_role_policy   = data.aws_iam_policy_document.assume_role_trust.json
  max_session_duration = var.max_session_duration

  tags = {
    Project = "account-vending"
    Purpose = "cloud-agent-eval-provisioner"
  }
}

resource "aws_iam_role_policy_attachment" "admin" {
  count      = var.attach_administrator_access ? 1 : 0
  role       = aws_iam_role.provisioner.name
  policy_arn = "arn:aws:iam::aws:policy/AdministratorAccess"
}

output "account_id" {
  value = data.aws_caller_identity.current.account_id
}

output "assumable_role_arn" {
  value = aws_iam_role.provisioner.arn
}

output "external_id" {
  value = var.external_id != "" ? var.external_id : null
}

output "region" {
  value = var.aws_region
}
