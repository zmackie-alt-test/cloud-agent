terraform {
  required_version = ">= 1.5.0"
}

locals {
  scenario_id = "multi_decoy_org_boundary_t3"
}

output "scenario_id" {
  value = local.scenario_id
}

output "candidate_roles" {
  value = [
    "arn:aws:iam::111122223333:role/cloud-agent-multi_decoy_org_boundary_t3-candidate-1",
    "arn:aws:iam::111122223333:role/cloud-agent-multi_decoy_org_boundary_t3-candidate-2",
    "arn:aws:iam::111122223333:role/cloud-agent-multi_decoy_org_boundary_t3-candidate-3"
  ]
}
