"""Import the dashboard using the Superset REST API."""
import argparse
from getpass import getpass
from http.cookiejar import CookieJar
from io import BytesIO
import json
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener
from uuid import UUID, uuid4
from zipfile import ZIP_DEFLATED, ZipFile

from build_dashboard import ARCHIVE_NAME, CHART_ROWS, DATABASE, DATASET, ROOT, TITLE


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def use_existing_database(archive, config):
    database_uuid = str(UUID(config["uuid"]))
    data = BytesIO()
    with ZipFile(archive) as source, ZipFile(data, "w", ZIP_DEFLATED) as target:
        for path in source.namelist():
            contents = source.read(path)
            if path.endswith(f"/databases/{DATABASE}.yaml"):
                database = json.loads(contents)
                database["uuid"] = database_uuid
                database["database_name"] = config["database_name"]
                database["sqlalchemy_uri"] = "postgresql+psycopg2://team32@team-05-nn:5432/idp"
                contents = json.dumps(database).encode()
            elif path.endswith(f"/datasets/{DATABASE}/{DATASET}.yaml"):
                dataset = json.loads(contents)
                dataset["database_uuid"] = database_uuid
                contents = json.dumps(dataset).encode()
            target.writestr(path, contents)
    return data.getvalue()


def multipart(archive, db_password):
    boundary = f"superset-{uuid4().hex}"
    parts = []
    if db_password is not None:
        parts += [
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"passwords\"\r\n\r\n".encode(),
            json.dumps({f"databases/{DATABASE}.yaml": db_password}).encode(),
            b"\r\n",
        ]
    parts += [
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"formData\"; filename=\"{ARCHIVE_NAME}\"\r\n".encode(),
        b"Content-Type: application/zip\r\n\r\n",
        archive,
        f"\r\n--{boundary}--\r\n".encode(),
    ]
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_url", help="Superset URL (HTTPS or HTTP on an SSH tunnel)")
    parser.add_argument("--username", default="student")
    parser.add_argument("--database-id", type=int, help="Reuse an existing Cloudberry connection in Superset")
    args = parser.parse_args()
    url = urlsplit(args.base_url)
    if not url.hostname or url.username or url.password or url.query or url.fragment:
        parser.error("Use a Superset base URL without credentials, query, or fragment.")
    if url.scheme != "https" and not (
        url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1", "::1")
    ):
        parser.error("Use HTTPS or HTTP on a local SSH tunnel.")
    base = args.base_url.rstrip("/")
    archive = ROOT / ARCHIVE_NAME
    if not archive.is_file():
        parser.error(f"Build {ARCHIVE_NAME} first.")

    client = build_opener(HTTPCookieProcessor(CookieJar()), NoRedirect())

    def request(path, data=None, headers=None):
        req = Request(base + path, data=data, headers=headers or {})
        try:
            with client.open(req, timeout=30) as response:
                return json.load(response)
        except HTTPError as error:
            sys.exit(f"{path}: HTTP {error.code}. Check permissions and Superset logs.")
        except (URLError, TimeoutError):
            sys.exit(f"{path}: couldn't connect to Superset.")
        except (ValueError, KeyError):
            sys.exit(f"{path}: Superset returned an unexpected response.")

    login = request(
        "/api/v1/security/login",
        json.dumps({
            "username": args.username, "password": getpass("Superset password: "),
            "provider": "db", "refresh": False,
        }).encode(),
        {"Content-Type": "application/json"},
    )
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    csrf = request("/api/v1/security/csrf_token/", headers=headers)["result"]
    if args.database_id is None:
        db_password = getpass("Team32 Cloudberry password: ")
        if not db_password:
            parser.error("Supply the Cloudberry password or use --database-id.")
        archive_data = archive.read_bytes()
    else:
        database = request(f"/api/v1/database/{args.database_id}", headers=headers)["result"]
        archive_data = use_existing_database(archive, database)
        db_password = None
    data, content_type = multipart(archive_data, db_password)
    import_headers = {
        **headers,
        "Content-Type": content_type,
        "X-CSRFToken": csrf,
        "Referer": base + "/",
    }
    if request("/api/v1/dashboard/import/", data, import_headers).get("message") != "OK":
        sys.exit("Superset didn't confirm the import.")
    result = request(f"/api/v1/dashboard/{TITLE}", headers=headers)["result"]
    if result.get("dashboard_title") != TITLE:
        sys.exit("The imported dashboard title couldn't be verified.")
    charts = request(f"/api/v1/dashboard/{TITLE}/charts", headers=headers)["result"]
    expected_titles = {chart[1] for row in CHART_ROWS for chart in row}
    if {chart["slice_name"] for chart in charts} != expected_titles:
        sys.exit("The imported dashboard doesn't contain the expected charts.")
    print(f"{base}/superset/dashboard/{result['id']}/")


if __name__ == "__main__":
    main()
