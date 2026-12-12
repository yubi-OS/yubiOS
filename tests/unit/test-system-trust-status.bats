#!/usr/bin/env bats
# Runs tests/unit/test_system_trust_status.py under the CI bats job (yubiOS-ci.yml only
# runs `bats tests/unit/`): System Trust probe states incl. the fvf46/fvf47 "Partial"
# owner-key regression, plus the gnome-control-center RPM pin checks.

@test "system-trust-status.sh probe + System Trust RPM pin unit tests (python unittest)" {
  [ -f tests/unit/test_system_trust_status.py ] || skip "repo checkout not available"
  command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
  run env PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tests/unit/test_system_trust_status.py
  echo "$output"
  [ "$status" -eq 0 ]
}
