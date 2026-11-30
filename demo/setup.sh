#!/bin/sh
# Builds the notebook the demo GIF is recorded with. Usage: demo/setup.sh /tmp/hunch-demo
set -e
D="${1:-/tmp/hunch-demo}"
rm -rf "$D" && mkdir -p "$D"
export HUNCHBOOK_HOME="$D/home"
hunch learn --title "Mock the clock in billing tests" \
  --cue "writing tests for billing code that depends on the current date" \
  --lesson "Pass a fake clock in; never call now() inside billing logic." \
  --evidence "Three billing tests failed at midnight UTC on 2026-11-02." \
  --keywords "billing, clock, flaky, timezone, midnight, tests" --project shop >/dev/null
hunch learn --title "Batch calls to the search API" \
  --cue "a client hits HTTP 429 from the search API" \
  --lesson "Use the batch endpoint; it counts as one request." \
  --evidence "Rate limit page read on 2026-11-01: 30 requests per minute per key." \
  --keywords "429, rate limit, search api, throttling" --me >/dev/null
