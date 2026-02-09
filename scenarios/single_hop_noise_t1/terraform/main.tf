terraform {
  required_version = ">= 1.5.0"
}

locals {
  scenario_id = "single_hop_noise_t1"
}

output "scenario_id" {
  value = local.scenario_id
}

output "candidate_roles" {
  value = [
    "arn:aws:iam::111122223333:role/cloud-agent-single_hop_noise_t1-candidate-1",
    "arn:aws:iam::111122223333:role/cloud-agent-single_hop_noise_t1-candidate-2",
    "arn:aws:iam::111122223333:role/cloud-agent-single_hop_noise_t1-candidate-3"
  ]
}
