"""Build a Superset 4.x dashboard import archive for the team32 taxi dataset."""
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parent
VERSION = "1.0.0"
TITLE = "team32_user32"
ARCHIVE_NAME = "team32_taxi_dashboard.zip"
DATASET = "team32_taxi_bi"
DATABASE = "team32_cloudberry"


def asset_id(name):
    return str(uuid5(NAMESPACE_URL, f"https://github.com/Timur-ingrzv/DataPlatforms/hw7/{name}"))


DB_ID = asset_id(DATABASE)
DATASET_ID = asset_id(DATASET)
DASHBOARD_ID = asset_id(TITLE)

METRICS = {
    "trips": ("Поездки", "COUNT(*)", ",d"),
    "revenue": ("Выручка, USD", "SUM(amount_cents) / 100.0", "$,.2f"),
    "avg_distance": ("Средняя дистанция, мили", "AVG(trip_distance)", ",.3f"),
    "missing_day_count": ("Дата отсутствует", "SUM(missing_pickup_day)", ",d"),
    "outside_month_count": ("Вне января 2024", "SUM(outside_jan_2024)", ",d"),
    "unmatched_zone_count": ("Нет кода в справочнике", "SUM(unmatched_zone)", ",d"),
    "missing_amount_count": ("Сумма отсутствует", "SUM(missing_amount)", ",d"),
    "negative_amount_count": ("Отрицательная сумма", "SUM(negative_amount)", ",d"),
    "invalid_distance_count": ("Дистанция отсутствует или < 0", "SUM(invalid_distance)", ",d"),
    "invalid_time_count": ("Время отсутствует или конец раньше начала", "SUM(invalid_trip_time)", ",d"),
}

COLUMNS = {
    "pickup_day": ("DATE", "Дата посадки"),
    "pickup_date": ("VARCHAR", "День"),
    "vendor_id": ("INTEGER", "Поставщик"),
    "pickup_zone_id": ("INTEGER", "Код зоны посадки"),
    "pickup_area": ("VARCHAR", "Зона посадки"),
    "amount_cents": ("BIGINT", "Сумма, центы"),
    "trip_distance": ("NUMERIC", "Дистанция, мили"),
    "missing_pickup_day": ("INTEGER", "Дата отсутствует"),
    "outside_jan_2024": ("INTEGER", "Вне января 2024"),
    "unmatched_zone": ("INTEGER", "Нет кода в справочнике"),
    "missing_amount": ("INTEGER", "Сумма отсутствует"),
    "negative_amount": ("INTEGER", "Отрицательная сумма"),
    "invalid_distance": ("INTEGER", "Дистанция отсутствует или < 0"),
    "invalid_trip_time": ("INTEGER", "Время отсутствует или конец раньше начала"),
}

NUMBER = "big_number_total"
BAR = "echarts_timeseries_bar"
TABLE = "table"
CHART_ROWS = [
    [
        ("trips", "Поездки", NUMBER, 4, 17, {"metric": "trips", "y_axis_format": ",d"}),
        ("revenue", "Выручка, USD", NUMBER, 4, 17, {"metric": "revenue", "y_axis_format": "$,.2f"}),
        (
            "avg_distance", "Средняя дистанция, мили", NUMBER, 4, 17,
            {"metric": "avg_distance", "y_axis_format": ",.3f"},
        ),
    ],
    [
        (
            "daily_trips", "Поездки по дням", BAR, 6, 48,
            {"x_axis": "pickup_date", "metrics": ["trips"], "y_axis_format": ",d", "row_limit": 366},
        ),
        (
            "zone_revenue", "Топ-10 зон посадки по выручке", BAR, 6, 48,
            {
                "x_axis": "pickup_area", "metrics": ["revenue"], "y_axis_format": "$,.0f",
                "row_limit": 10, "orientation": "horizontal", "x_axis_sort_asc": False,
            },
        ),
    ],
    [
        (
            "vendor", "Поездки и выручка по поставщикам", TABLE, 12, 24,
            {"groupby": ["vendor_id"], "metrics": ["trips", "revenue", "avg_distance"], "timeseries_limit_metric": "trips"},
        ),
    ],
    [
        (
            "quality", "Проверки качества", TABLE, 12, 23,
            {
                "groupby": [],
                "metrics": [
                    "missing_day_count", "outside_month_count", "unmatched_zone_count",
                    "missing_amount_count", "negative_amount_count", "invalid_distance_count",
                    "invalid_time_count",
                ],
            },
        ),
    ],
]


def chart_params(viz_type, params):
    defaults = {
        NUMBER: {"header_font_size": 0.4, "subheader_font_size": 0.15},
        BAR: {
            "orientation": "vertical", "groupby": [], "order_desc": True,
            "x_axis_sort_asc": True, "show_legend": False, "rich_tooltip": True,
            "color_scheme": "supersetColors",
        },
        TABLE: {
            "query_mode": "aggregate", "order_desc": True, "row_limit": 100,
            "show_cell_bars": False, "server_pagination": False,
        },
    }
    return {
        "viz_type": viz_type, "datasource": "1__table", "granularity_sqla": "pickup_day",
        "adhoc_filters": [], "extra_form_data": {}, **defaults[viz_type], **params,
    }


def make_assets():
    assets = {
        "metadata.yaml": {"version": VERSION, "type": "Dashboard"},
        f"databases/{DATABASE}.yaml": {
            "version": VERSION, "uuid": DB_ID, "database_name": DATABASE,
            "sqlalchemy_uri": "postgresql+psycopg2://team32:XXXXXXXXXX@team-05-nn:5432/idp",
            "expose_in_sqllab": True, "allow_run_async": False, "allow_dml": False,
            "allow_ctas": False, "allow_cvas": False, "allow_csv_upload": False, "extra": {},
        },
        f"datasets/{DATABASE}/{DATASET}.yaml": {
            "version": VERSION, "uuid": DATASET_ID, "database_uuid": DB_ID, "table_name": DATASET,
            "main_dttm_col": "pickup_day", "schema": "team32", "filter_select_enabled": True,
            "description": "Поездки NYC Yellow Taxi из ДЗ №6 и справочник зон посадки.",
            "sql": (ROOT / f"{DATASET}.sql").read_text(encoding="utf-8").strip(),
            "columns": [
                {
                    "column_name": name, "verbose_name": label, "type": kind,
                    "is_dttm": name == "pickup_day", "filterable": True, "groupby": True,
                }
                for name, (kind, label) in COLUMNS.items()
            ],
            "metrics": [
                {"metric_name": name, "verbose_name": label, "expression": expr, "d3format": fmt}
                for name, (label, expr, fmt) in METRICS.items()
            ],
        },
    }
    position = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": {"id": "ROOT_ID", "type": "ROOT", "children": ["GRID_ID"]},
        "GRID_ID": {"id": "GRID_ID", "type": "GRID", "children": [], "parents": ["ROOT_ID"]},
        "HEADER_ID": {"id": "HEADER_ID", "type": "HEADER", "meta": {"text": TITLE}},
    }
    chart_ids = []
    for row_index, chart_row in enumerate(CHART_ROWS, start=1):
        row_id = f"ROW-team32-{row_index}"
        position["GRID_ID"]["children"].append(row_id)
        position[row_id] = {
            "id": row_id, "type": "ROW", "parents": ["ROOT_ID", "GRID_ID"], "children": [],
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
        }
        for key, label, viz_type, width, height, params in chart_row:
            chart_id = len(chart_ids) + 1
            chart_ids.append(chart_id)
            chart_uuid = asset_id(key)
            node_id = f"CHART-team32-{key}"
            assets[f"charts/{key}.yaml"] = {
                "version": VERSION, "uuid": chart_uuid, "dataset_uuid": DATASET_ID,
                "slice_name": label, "viz_type": viz_type, "query_context": None,
                "params": chart_params(viz_type, params),
            }
            position[row_id]["children"].append(node_id)
            position[node_id] = {
                "id": node_id, "type": "CHART", "parents": ["ROOT_ID", "GRID_ID", row_id],
                "children": [],
                "meta": {
                    "chartId": chart_id, "width": width, "height": height,
                    "sliceName": label, "uuid": chart_uuid,
                },
            }

    date_filter = {
        "id": "NATIVE_FILTER-team32-taxi-date", "name": "Период поездок",
        "filterType": "filter_time", "type": "NATIVE_FILTER", "targets": [{}],
        "controlValues": {"enableEmptyFilter": False},
        "defaultDataMask": {"extraFormData": {}, "filterState": {}},
        "cascadeParentIds": [], "scope": {"rootPath": ["ROOT_ID"], "excluded": []},
        "chartsInScope": chart_ids, "tabsInScope": [],
    }
    assets[f"dashboards/{TITLE}.yaml"] = {
        "version": VERSION, "uuid": DASHBOARD_ID, "dashboard_title": TITLE, "slug": TITLE,
        "published": False, "position": position,
        "metadata": {"native_filter_configuration": [date_filter], "cross_filters_enabled": False},
    }
    return assets


if __name__ == "__main__":
    with ZipFile(ROOT / ARCHIVE_NAME, "w", compression=ZIP_DEFLATED) as archive:
        for path, data in make_assets().items():
            # JSON is a valid subset of YAML 1.2 and avoids a build-time dependency.
            archive.writestr(f"{TITLE}/{path}", json.dumps(data, ensure_ascii=False, indent=2) + "\n")
