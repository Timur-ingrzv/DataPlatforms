#!/usr/bin/env bash
set -eo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source /usr/cloudberry-db/cloudberry-env.sh
set -u
PSQL=(psql -X -h team-05-nn -U team32 -d idp -v ON_ERROR_STOP=1)
CSV=/srv/gpfdist/team32/taxi_small.csv

echo 'Шаг 1. Подключение'
[[ $(id -un) == team32 ]] || { echo 'Запустите от пользователя team32' >&2; exit 1; }
"${PSQL[@]}" -c 'SELECT current_user, current_database();'
IDENTITY=$("${PSQL[@]}" -Atc "SELECT current_user = 'team32' AND current_database() = 'idp';")
[[ $IDENTITY == t ]] || exit 1

echo 'Шаг 2. Подготовка CSV'
cp /srv/gpfdist/taxi_small.csv "$CSV"
chmod 644 "$CSV"
SOURCE_ROWS=$(python3 - "$CSV" <<'PY'
import csv
import sys
with open(sys.argv[1], newline="") as source:
    reader = csv.reader(source)
    header = next(reader)
    assert header == ["pickup_day", "pickup_zone_id", "passenger_count", "trip_distance",
                      "amount_cents", "vendor_id", "pickup_at", "dropoff_at"]
    print(sum(1 for row in reader))
PY
)
RAW_BYTES=$(stat -c %s "$CSV")
printf 'Строк CSV: %s\nРазмер CSV, байт: %s\n' "$SOURCE_ROWS" "$RAW_BYTES"

echo 'Шаги 3–8. Загрузка, распределение, аналитика, витрина и статистика'
"${PSQL[@]}" -v source_rows="$SOURCE_ROWS" -f "$SCRIPT_DIR/queries.sql"

echo 'Удаление временного CSV'
rm -- "$CSV"
test ! -e "$CSV"
echo 'CSV удалён. Внутренняя таблица и витрина сохранены.'
