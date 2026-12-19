import json
import secrets
import sqlite3
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse


HOST = "127.0.0.1"
PORT = 8787
PUBLIC_DIR = Path(__file__).parent / "public"

ROLES = {
    "Marcus": {"modules": ("aia", "jobcenter"), "write": True},
    "Marcel": {"modules": ("jobcenter",), "write": True},
    "AIA": {"modules": ("aia",), "write": True},
    "Auditor": {"modules": ("aia", "jobcenter"), "write": False},
}

MODULE_DATA = {
    "aia": {
        "title": "AIA Pro",
        "records": ["Synthetischer Kundenbestand", "Synthetisches Bot-Modul", "Kein Live-Anschluss"],
    },
    "jobcenter": {
        "title": "Jobcenter",
        "records": ["Synthetische Bewerbung", "Synthetischer Termin", "Kein Live-Anschluss"],
    },
}


class DemoDatabase:
    def __init__(self, path: str = "agent_system_demo.db") -> None:
        self.path = path
        with sqlite3.connect(path) as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    owner TEXT NOT NULL,
                    module TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    key TEXT NOT NULL,
                    state TEXT NOT NULL,
                    result TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    owner TEXT NOT NULL,
                    action TEXT NOT NULL,
                    details TEXT NOT NULL
                );
                CREATE UNIQUE INDEX IF NOT EXISTS idx_job_owner_key
                ON jobs(owner, module, key);
                """
            )

    def find_job(self, owner: str, module: str, key: str):
        with sqlite3.connect(self.path) as connection:
            row = connection.execute(
                "SELECT id, owner, module, kind, key, state, result, created_at "
                "FROM jobs WHERE owner=? AND module=? AND key=?",
                (owner, module, key),
            ).fetchone()
        return self._job(row) if row else None

    def create_job(
        self,
        owner: str,
        module: str,
        kind: str,
        key: str,
        state: str,
        result: dict | None,
    ) -> dict:
        job = {
            "id": str(uuid.uuid4()),
            "owner": owner,
            "module": module,
            "kind": kind,
            "key": key,
            "state": state,
            "result": result,
            "created_at": "now",
        }
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "INSERT INTO jobs(id, owner, module, kind, key, state, result, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    job["id"],
                    owner,
                    module,
                    kind,
                    key,
                    state,
                    json.dumps(result) if result else None,
                    job["created_at"],
                ),
            )
            connection.execute(
                "INSERT INTO audit(owner, action, details) VALUES (?, ?, ?)",
                (owner, "job_created", json.dumps({"module": module, "kind": kind})),
            )
        return job

    def audit(self, owner: str, action: str, details: dict) -> None:
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "INSERT INTO audit(owner, action, details) VALUES (?, ?, ?)",
                (owner, action, json.dumps(details)),
            )

    @staticmethod
    def _job(row) -> dict:
        return {
            "id": row[0],
            "owner": row[1],
            "module": row[2],
            "kind": row[3],
            "key": row[4],
            "state": row[5],
            "result": json.loads(row[6]) if row[6] else None,
            "created_at": row[7],
        }


EXTERNAL_ACTIONS = {
    "mail.send",
    "application.submit",
    "payment",
    "repo.write",
    "settings.change",
}
ALLOWED_READ_ACTIONS = {"system.snapshot", "task.check"}


def submit_job(
    database: DemoDatabase,
    owner: str,
    module: str,
    key: str,
    kind: str,
) -> tuple[int, dict]:
    role = ROLES.get(owner)
    if role is None:
        return 401, {"error": "Authentication required"}
    if module not in role["modules"]:
        return 403, {"error": "Module access denied"}
    if not role["write"]:
        return 403, {"error": "Read-only role"}
    if not isinstance(key, str) or not 1 <= len(key) <= 100:
        return 400, {"error": "Invalid key"}

    existing = database.find_job(owner, module, key)
    if existing:
        if existing["kind"] != kind:
            return 409, {"error": "Idempotency conflict"}
        return 200, existing

    if kind in EXTERNAL_ACTIONS:
        job = database.create_job(owner, module, kind, key, "approval_required", None)
        database.audit(owner, "external_action_blocked", {"module": module, "kind": kind})
        return 200, job
    if kind not in ALLOWED_READ_ACTIONS:
        return 400, {"error": "Unknown job kind"}

    if kind == "system.snapshot":
        result = {
            "source_job": "system.snapshot",
            "module": module,
            "scope": "synthetic",
            "checked": "ok",
        }
    else:
        result = {
            "source_job": "task.check",
            "module": module,
            "scope": "synthetic",
            "checked": len(MODULE_DATA[module]["records"]),
        }
    job = database.create_job(owner, module, kind, key, "completed", result)
    database.audit(owner, "job_completed", {"module": module, "kind": kind})
    return 200, job


class AgentSystemServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def __init__(self, address, database: DemoDatabase, tokens: dict[str, str]):
        super().__init__(address, AgentRequestHandler)
        self.database = database
        self.tokens = tokens


def generate_tokens() -> dict[str, str]:
    return {name: secrets.token_urlsafe(18) for name in ROLES}


class AgentRequestHandler(BaseHTTPRequestHandler):
    server: AgentSystemServer

    def log_message(self, fmt, *args) -> None:
        return

    def _owner(self) -> str | None:
        authorization = self.headers.get("Authorization", "")
        if not authorization.startswith("Bearer "):
            return None
        token = authorization.removeprefix("Bearer ").strip()
        for name, assigned in self.server.tokens.items():
            if secrets.compare_digest(token, assigned):
                return name
        return None

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _static(self, path: str) -> None:
        relative = "index.html" if path == "/" else path.lstrip("/")
        file = (PUBLIC_DIR / relative).resolve()
        if PUBLIC_DIR.resolve() not in file.parents and file != PUBLIC_DIR.resolve():
            self._json(403, {"error": "Forbidden"})
            return
        if not file.is_file():
            self._json(404, {"error": "Not found"})
            return
        content = file.read_bytes()
        content_type = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript",
        }.get(file.suffix, "application/octet-stream")
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in ("/", "/style.css", "/app.js"):
            self._static(path)
            return
        if path == "/health":
            self._json(200, {"status": "healthy", "mode": "demo"})
            return
        owner = self._owner()
        if owner is None:
            self._json(401, {"error": "Authentication required"})
            return
        if path == "/api/v1/session":
            role = ROLES[owner]
            self._json(
                200,
                {
                    "owner": owner,
                    "modules": role["modules"],
                    "write": role["write"],
                    "demo": True,
                },
            )
            return
        if path.startswith("/api/v1/modules/"):
            module = path.removeprefix("/api/v1/modules/")
            role = ROLES[owner]
            if module not in role["modules"] or module not in MODULE_DATA:
                self._json(403, {"error": "Module access denied"})
                return
            self._json(
                200,
                {"module": module, "title": MODULE_DATA[module]["title"], "records": MODULE_DATA[module]["records"]},
            )
            return
        self._json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        owner = self._owner()
        if owner is None:
            self._json(401, {"error": "Authentication required"})
            return
        if not path.startswith("/api/v1/modules/") or not path.endswith("/jobs"):
            self._json(404, {"error": "Not found"})
            return
        module = path.removeprefix("/api/v1/modules/").removesuffix("/jobs")
        role = ROLES[owner]
        if module not in role["modules"]:
            self._json(403, {"error": "Module access denied"})
            return
        if not role["write"]:
            self._json(403, {"error": "Read-only role"})
            return
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length > 4096:
            self._json(413, {"error": "Payload too large"})
            return
        try:
            payload = json.loads(self.rfile.read(content_length))
        except json.JSONDecodeError:
            self._json(400, {"error": "Invalid JSON"})
            return
        if set(payload) != {"key", "kind"}:
            self._json(400, {"error": "Only key and kind are allowed"})
            return
        key = payload.get("key")
        kind = payload.get("kind")
        if not isinstance(key, str) or not 1 <= len(key) <= 100:
            self._json(400, {"error": "Invalid key"})
            return
        status, result = submit_job(
            self.server.database,
            owner,
            module,
            key,
            kind,
        )
        self._json(status, result)


def run(host: str = HOST, port: int = PORT) -> None:
    import os

    host = os.getenv("AIA_DEMO_HOST", host)
    port = int(os.getenv("AIA_DEMO_PORT", str(port)))
    database = DemoDatabase(os.getenv("AIA_DEMO_DB", "agent_system_demo.db"))
    tokens = generate_tokens()
    server = AgentSystemServer((host, port), database, tokens)
    print("AIA Zentrale Demo")
    print(f"URL: http://{host}:{port}")
    for owner, token in tokens.items():
        print(f"{owner}: {token}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run()
