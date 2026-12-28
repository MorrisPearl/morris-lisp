#!/bin/bash
# Gives the Worker its secrets, the keys of the Census Bureau and the Bureau of Labor Statistics, from the credentials file of the Lisp interpreter. Each goes
# straight from the file to Cloudflare and is not shown.
#
#   ./set-secrets.sh /path/to/credentials.json

set -eu

file="${1:-}"
if [ ! -f "$file" ]; then
  echo "Usage: $0 /path/to/credentials.json" >&2
  exit 1
fi

# $1: the file's entry; $2: the name of the Worker's secret
put() {
  python3 -I -c 'import json, sys
value = str(json.load(open(sys.argv[1])).get(sys.argv[2]) or "").strip()
if not value:
    sys.exit("The file has no \"%s\" entry." % sys.argv[2])
sys.stdout.write(value)' "$file" "$1" | npx wrangler secret put "$2"
}

put us_census_api_key CENSUS_API_KEY
put bureau_of_labor_statistics_api_key BLS_API_KEY
