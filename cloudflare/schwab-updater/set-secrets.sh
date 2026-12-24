#!/bin/bash
# Gives the Worker the nine secrets it uses, one at a time, from the credentials file of the Lisp interpreter. A key goes straight from the file to Cloudflare
# (`wrangler secret put` reads it from this pipe): it is not shown, and the rest of the file, with its other keys, stays here.
#
#   ./set-secrets.sh /path/to/credentials.json
#
# ADMIN_PASSWORD, the password of the page, is not in that file: set it with `wrangler secret put ADMIN_PASSWORD`.

set -u

file="${1:-}"
if [ ! -f "$file" ]; then
  echo "Usage: $0 /path/to/credentials.json" >&2
  exit 1
fi

# put SECRET ENTRY: the Worker's secret SECRET gets the credentials file's entry ENTRY.
put() {
  local value
  value=$(python3 -I -c 'import json, sys
value = json.load(open(sys.argv[1])).get(sys.argv[2])
if value is None or not str(value).strip():
    sys.exit(1)
sys.stdout.write(str(value).strip())' "$file" "$2") || { echo "The file has no \"$2\" entry: $1 not set." >&2; return 1; }
  printf '%s' "$value" | wrangler secret put "$1"
}

put SCHWAB_CLIENT_ID Schwab_Client_ID
put SCHWAB_CLIENT_SECRET Schwab_Client_Secret
put FINRA_CLIENT_ID finra_client_id
put FINRA_CLIENT_SECRET finra_client_secret
put FRED_API_KEY fred_api_key
put FMP_API_KEY fmp_api_key
put BLS_API_KEY bureau_of_labor_statistics_api_key
# For the month's company-screen and the insiders' purchases: who is asking, as the SEC wants every request to say, and this Worker's own address, where the container reads the database
put SEC_USER_AGENT sec_user_agent
put WORKER_URL financial_database_url
