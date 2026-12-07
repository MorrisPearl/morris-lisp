#!/bin/bash
# Makes a new key for the Worker's read-only API (what the Lisp programs read the database through), gives it to the Worker as the secret DATABASE_KEY, and
# writes it into the credentials file of the Lisp interpreter, with the Worker's address, as the entries financial_database_key and financial_database_url.
# The key is made here, goes straight to Cloudflare and to the file, and is never shown. The rest of the file is left as it is. Run it again for a new key (the
# old one stops working at once; copy the new entries to every computer that reads the database).
#
#   ./set-database-key.sh /path/to/credentials.json [https://schwab-updater.your-name.workers.dev]
#
# The address is the one `wrangler deploy` printed. Without it, the file's Schwab_Callback_URL (the same address, with /schwab/callback after it) is used, or
# the file's financial_database_url if it has one already.

set -eu

file="${1:-}"
address="${2:-}"
if [ ! -f "$file" ]; then
  echo "Usage: $0 /path/to/credentials.json [https://schwab-updater.your-name.workers.dev]" >&2
  exit 1
fi

key=$(python3 -I -c 'import secrets, sys; sys.stdout.write(secrets.token_urlsafe(32))')
printf '%s' "$key" | wrangler secret put DATABASE_KEY

# The Worker has the key; now the file.
printf '%s' "$key" | python3 -I -c '
import json, os, sys, tempfile
path, address = sys.argv[1], sys.argv[2]
key = sys.stdin.read()
with open(path) as f:
    entries = json.load(f)
if not address:
    address = entries.get("financial_database_url") or entries.get("Schwab_Callback_URL", "").split("/schwab/callback")[0]
if not address:
    sys.exit("The Worker has its key, but the file has no address for it: run this again with the address (https://schwab-updater.your-name.workers.dev).")
entries["financial_database_key"] = key
entries["financial_database_url"] = address.rstrip("/")
descriptor, temporary = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)))
with os.fdopen(descriptor, "w") as f:
    json.dump(entries, f, indent=2)
    f.write("\n")
os.chmod(temporary, os.stat(path).st_mode & 0o777)
os.replace(temporary, path)
print("The credentials file has the new financial_database_key and financial_database_url (" + address.rstrip("/") + ").")
' "$file" "$address"
