#!/bin/sh
set -e

# The public demo only (ADR 0018). Build the database from nothing, load the shared sample
# content, then serve. Like a preview's, this migrates and seeds at boot, which production must
# never do, and seeding wipes every table, so it refuses to start anywhere else.
if [ "$APP_ENV" != "demo" ]; then
    echo "entrypoint-demo.sh only runs with APP_ENV=demo" >&2
    exit 1
fi

flask db upgrade
flask seed-demo

exec /bin/sh /app/entrypoint.sh
