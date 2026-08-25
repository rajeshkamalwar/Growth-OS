#!/usr/bin/env bash
set -euo pipefail

base_url="${1:-http://127.0.0.1:8000}"

expect_status() {
  local path="$1"
  local expected="$2"
  local actual
  actual="$(curl --fail-with-body --silent --show-error --output /dev/null --write-out '%{http_code}' "${base_url}${path}")"
  if [[ "$actual" != "$expected" ]]; then
    printf 'smoke: FAIL: %s returned %s, expected %s\n' "$path" "$actual" "$expected" >&2
    exit 1
  fi
}

expect_status /health 200
expect_status /ready 200
expect_status /onboarding 200
expect_status /dashboard 200
expect_status /website-intelligence 200
expect_status /geo-intelligence 200
expect_status /social-strategy 200
expect_status /authority-opportunities 200
expect_status /growth-orchestrator 200

printf 'smoke: PASS: %s\n' "$base_url"
