import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path


class CaseStore:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.init()

    @contextmanager
    def connection(self, immediate=False):
        con = sqlite3.connect(self.path, timeout=15)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        con.execute("PRAGMA busy_timeout=5000")
        if immediate:
            con.execute("BEGIN IMMEDIATE")
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def init(self):
        with self.connection() as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute(
                """CREATE TABLE IF NOT EXISTS cases(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL,
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                type TEXT NOT NULL,
                severity INTEGER NOT NULL,
                description TEXT NOT NULL,
                stage TEXT NOT NULL,
                ambulance_id TEXT,
                hospital_id INTEGER,
                eta REAL,
                route_to_patient TEXT,
                route_to_hospital TEXT,
                nlu_confidence REAL NOT NULL DEFAULT 0,
                nlu_keywords TEXT
                )"""
            )
            con.execute(
                """CREATE TABLE IF NOT EXISTS audit_log(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id INTEGER NOT NULL,
                created_at REAL NOT NULL,
                action TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT ''
                )"""
            )
            cols = {row["name"] for row in con.execute("PRAGMA table_info(cases)").fetchall()}
            optional = {
                "route_to_patient": "TEXT",
                "route_to_hospital": "TEXT",
                "nlu_confidence": "REAL NOT NULL DEFAULT 0",
                "nlu_keywords": "TEXT",
            }
            for name, definition in optional.items():
                if name not in cols:
                    con.execute(f"ALTER TABLE cases ADD COLUMN {name} {definition}")

    @staticmethod
    def decode(row):
        item = dict(row)
        for key in ("route_to_patient", "route_to_hospital"):
            try:
                item[key] = json.loads(item.get(key)) if item.get(key) else []
            except (TypeError, ValueError, json.JSONDecodeError):
                item[key] = []
        try:
            item["nlu_keywords"] = json.loads(item.get("nlu_keywords")) if item.get("nlu_keywords") else []
        except (TypeError, ValueError, json.JSONDecodeError):
            item["nlu_keywords"] = []
        return item

    def create_case(self, lat, lon, description, triage):
        now = time.time()
        with self.connection() as con:
            cur = con.execute(
                """INSERT INTO cases(
                created_at,updated_at,lat,lon,type,severity,description,stage,
                nlu_confidence,nlu_keywords
                ) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (
                    now,
                    now,
                    lat,
                    lon,
                    triage["type"],
                    triage["sev"],
                    description,
                    "pending",
                    triage["conf"],
                    json.dumps(triage["keywords"], ensure_ascii=False),
                ),
            )
            cid = cur.lastrowid
            self.log(con, cid, "created", "Nguoi dung gui yeu cau ho tro.")
        return self.get(cid)

    def get(self, cid):
        with self.connection() as con:
            row = con.execute("SELECT * FROM cases WHERE id=?", (cid,)).fetchone()
            if not row:
                return None
            item = self.decode(row)
            item["history"] = [
                dict(history)
                for history in con.execute(
                    "SELECT created_at,action,note FROM audit_log WHERE case_id=? ORDER BY id",
                    (cid,),
                ).fetchall()
            ]
            return item

    def rows(self, limit=200):
        with self.connection() as con:
            return [
                self.decode(row)
                for row in con.execute(
                    "SELECT * FROM cases ORDER BY id DESC LIMIT ?", (limit,)
                ).fetchall()
            ]

    @staticmethod
    def log(con, cid, action, note=""):
        con.execute(
            "INSERT INTO audit_log(case_id,created_at,action,note) VALUES(?,?,?,?)",
            (cid, time.time(), action, note),
        )

