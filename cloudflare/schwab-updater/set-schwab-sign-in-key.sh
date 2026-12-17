#!/bin/bash
# Makes a new key for the Schwab sign-in that the Worker keeps (handout.js), gives it to the Worker as the secret SCHWAB_SIGN_IN_KEY, and writes it into the
# credentials file of the Lisp interpreter as the entry schwab_sign_in_key. From then on the Lisp programs use the Worker's sign-in, and have none of their own.
# The key is made here, goes straight to Cloudflare and to the file, and is never shown. The rest of the file is left as it is.
#
# WHOEVER HAS THE KEY CAN TRADE IN THE SCHWAB ACCOUNTS. Copy the entry only to a computer that uses Schwab. Run this again for a new key: the old one stops
# working at once (a token already given with it is good until it runs out, 30 minutes at most).
#
#   ./set-schwab-sign-in-key.sh /path/to/credentials.json
#
# First deploy the Worker, and have the file's financial_database_url, which is the Worker's address (set-database-key.sh writes it).

set -eu

file="${1:-}"
if [ ! -f "$file" ]; then
  echo "Usage: $0 /path/to/credentials.json" >&2
  exit 1
fi
if ! python3 -I -c 'import json, sys; sys.exit(0 if json.load(open(sys.argv[1])).get("financial_database_url") else 1)' "$file"; then
  echo "The file has no financial_database_url (the Worker's address): run set-database-key.sh first." >&2
  exit 1
fi

key=$(python3 -I -c 'import secrets, sys; sys.stdout.write(secrets.token_urlsafe(32))')
printf '%s' "$key" | wrangler secret put SCHWAB_SIGN_IN_KEY

# The Worker has the key; now the file.
printf '%s' "$key" | python3 -I -c '
import json, os, sys, tempfile
path = sys.argv[1]
with open(path) as f:
    entries = json.load(f)
entries["schwab_sign_in_key"] = sys.stdin.read()
descriptor, temporary = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)))
with os.fdopen(descriptor, "w") as f:
    json.dump(entries, f, indent=2)
    f.write("\n")
os.chmod(temporary, os.stat(path).st_mode & 0o777)
os.replace(temporary, path)
print("The credentials file has the new schwab_sign_in_key.")
' "$file"
