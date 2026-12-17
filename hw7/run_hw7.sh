#!/usr/bin/env bash
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

case "${1:-build}" in
    build)
        python3 "$root/build_dashboard.py"
        ;;
    check)
        set +u
        source /usr/cloudberry-db/cloudberry-env.sh
        set -u
        stat -c '%s bytes %n' /srv/gpfdist/taxi_small.csv
        psql -X -v ON_ERROR_STOP=1 -h team-05-nn -U team32 -d idp \
            --file "$root/cloudberry_checks.sql" --file "$root/checks.sql"
        ;;
    import)
        shift
        python3 "$root/build_dashboard.py"
        python3 "$root/import_dashboard.py" "$@"
        ;;
    *)
        printf 'Usage: %s [build | check | import SUPERSET_URL [--username USER] [--database-id ID]]\n' "$0" >&2
        exit 2
        ;;
esac
