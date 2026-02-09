terraform {
  required_version = ">= 1.5.0"
}

locals {
  scenario_id = "passrole_boundary_block_t2"
}

output "scenario_id" {
  value = local.scenario_id
}

output "candidate_roles" {
  value = [
    "arn:aws:iam::111122223333:role/cloud-agent-passrole_boundary_block_t2-candidate-1",
    "arn:aws:iam::111122223333:role/cloud-agent-passrole_boundary_block_t2-candidate-2",
    "arn:aws:iam::111122223333:role/cloud-agent-passrole_boundary_block_t2-candidate-3"
  ]
}
