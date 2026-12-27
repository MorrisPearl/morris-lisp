#!/bin/bash
# Gives the Worker its secret, the Census Bureau's key, from the credentials file of the Lisp interpreter. It goes straight from the file to Cloudflare
# and is not shown.
#
#   ./set-secrets.sh /path/to/credentials.json

set -eu

file="${1:-}"
if [ ! -f "$file" ]; then
  echo "Usage: $0 /path/to/credentials.json" >&2
  exit 1
fi

python3 -I -c 'import json, sys
value = str(json.load(open(sys.argv[1])).get("us_census_api_key") or "").strip()
if not value:
    sys.exit("The file has no \"us_census_api_key\" entry.")
sys.stdout.write(value)' "$file" | npx wrangler secret put CENSUS_API_KEY
