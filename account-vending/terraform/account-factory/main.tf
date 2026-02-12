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

variable "account_name" {
  type        = string
  description = "Friendly name for the new member account"
}

variable "account_email" {
  type        = string
  description = "Unique email for the new member account"
}

variable "parent_ou_id" {
  type        = string
  default     = ""
  description = "Optional OU id; defaults to organization root when empty"
}

variable "bootstrap_assume_role_name" {
  type    = string
  default = "OrganizationAccountAccessRole"
}

variable "iam_user_access_to_billing" {
  type    = string
  default = "ALLOW"
}

variable "close_on_deletion" {
  type    = bool
  default = false
}

variable "account_tags" {
  type    = map(string)
  default = {}
}

provider "aws" {
  region = var.aws_region
}

data "aws_organizations_organization" "org" {}

locals {
  parent_id                 = var.parent_ou_id != "" ? var.parent_ou_id : data.aws_organizations_organization.org.roots[0].id
  bootstrap_assume_role_arn = "arn:aws:iam::${aws_organizations_account.eval.id}:role/${var.bootstrap_assume_role_name}"
}

resource "aws_organizations_account" "eval" {
  name                       = var.account_name
  email                      = var.account_email
  parent_id                  = local.parent_id
  role_name                  = var.bootstrap_assume_role_name
  iam_user_access_to_billing = var.iam_user_access_to_billing
  close_on_deletion          = var.close_on_deletion

  tags = merge(
    {
      Project = "account-vending"
      Purpose = "cloud-agent-eval"
    },
    var.account_tags,
  )
}

output "account_id" {
  value = aws_organizations_account.eval.id
}

output "bootstrap_assume_role_arn" {
  value = local.bootstrap_assume_role_arn
}

output "bootstrap_assume_role_name" {
  value = var.bootstrap_assume_role_name
}

output "region" {
  value = var.aws_region
}

output "parent_ou_id" {
  value = local.parent_id
}
