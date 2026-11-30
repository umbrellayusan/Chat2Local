"""Chat2Local Cloud License & Selector Hot-Update Module.

Drop-in Flask Blueprint + SQLite store ready to mount on https://crypto-winter.xyz
(connect directly to service/wallet_payments.py Base USDC settlement).
"""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import secrets
import sqlite3
import time

PLANS = {
    "weekly": {"id": "weekly", "title": "Weekly Pass (7 Days)", "price_usdc": "1.99", "duration_days": 7},
    "monthly": {"id": "monthly", "title": "Monthly Pro (30 Days)", "price_usdc": "4.99", "duration_days": 30},
    "annual": {"id": "annual", "title": "Annual Pro (365 Days)", "price_usdc": "19.99", "duration_days": 365},
    "founder_v1": {"id": "founder_v1", "title": "Founder v1.x Pass", "price_usdc": "39.99", "duration_days": 3650},
}


class BridgeLicenseStore:
    def __init__(self, db_path: str | Path, default_selectors_path: str | Path | None = None):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.default_selectors_path = Path(default_selectors_path) if default_selectors_path else None
        self._init_db()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS bridge_licenses (
                    license_key TEXT PRIMARY KEY,
                    owner_ref TEXT NOT NULL,
                    plan_id TEXT NOT NULL,
                    price_usdc TEXT NOT NULL,
                    order_ref TEXT,
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    last_verified_at INTEGER DEFAULT 0
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS bridge_selectors (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    version TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    updated_at INTEGER NOT NULL
                )
                """
            )

    def issue_license(self, owner_ref: str, plan_id: str, order_ref: str = "") -> dict:
        if plan_id not in PLANS:
            raise ValueError(f"Unsupported plan_id: {plan_id}")
        plan = PLANS[plan_id]
        now = int(time.time())
        expires_at = now + int(plan["duration_days"]) * 86400
        key = f"C2L-PRO-{secrets.token_hex(4).upper()}-{secrets.token_hex(4).upper()}-{secrets.token_hex(4).upper()}"
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO bridge_licenses (
                    license_key, owner_ref, plan_id, price_usdc, order_ref,
                    status, created_at, expires_at
                ) VALUES (?, ?, ?, ?, ?, 'active', ?, ?)
                """,
                (key, owner_ref, plan_id, plan["price_usdc"], order_ref, now, expires_at),
            )
        return {
            "license_key": key,
            "owner_ref": owner_ref,
            "plan": plan_id,
            "price_usdc": plan["price_usdc"],
            "order_ref": order_ref,
            "created_at": now,
            "expires_at": expires_at,
        }

    def revoke_license(self, license_key: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE bridge_licenses SET status = 'revoked' WHERE license_key = ?",
                (license_key.strip(),),
            )
            return cur.rowcount > 0

    def set_selectors(self, payload: dict) -> None:
        version = str(payload.get("version") or int(time.time()))
        raw = json.dumps(payload, ensure_ascii=False)
        now = int(time.time())
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO bridge_selectors (id, version, payload_json, updated_at)
                VALUES (1, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    version = excluded.version,
                    payload_json = excluded.payload_json,
                    updated_at = excluded.updated_at
                """,
                (version, raw, now),
            )

    def get_selectors(self) -> dict:
        with self._conn() as conn:
            row = conn.execute("SELECT payload_json FROM bridge_selectors WHERE id = 1").fetchone()
            if row:
                return json.loads(row["payload_json"])
        if self.default_selectors_path and self.default_selectors_path.exists():
            return json.loads(self.default_selectors_path.read_text(encoding="utf-8"))
        return {"version": "empty", "platforms": {}}

    def verify_license(self, license_key: str) -> dict:
        key = license_key.strip()
        if not key:
            return {"ok": False, "error": "License key is required"}
        now = int(time.time())
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM bridge_licenses WHERE license_key = ?",
                (key,),
            ).fetchone()
            if not row:
                return {"ok": False, "error": "License key not found"}
            if row["status"] != "active":
                return {"ok": False, "error": f"License is {row['status']}"}
            if int(row["expires_at"]) <= now:
                return {"ok": False, "error": "License expired"}
            conn.execute(
                "UPDATE bridge_licenses SET last_verified_at = ? WHERE license_key = ?",
                (now, key),
            )
        days_left = max(1, int((int(row["expires_at"]) - now + 86399) // 86400))
        return {
            "ok": True,
            "plan": row["plan_id"],
            "expires_at": int(row["expires_at"]),
            "days_left": days_left,
            "selectors": self.get_selectors(),
        }

    def list_licenses(self) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM bridge_licenses ORDER BY created_at DESC").fetchall()
            return [dict(r) for r in rows]


def create_blueprint(store: BridgeLicenseStore):
    from flask import Blueprint, jsonify, request

    bp = Blueprint("bridge_license", __name__, url_prefix="/api/bridge")

    @bp.get("/plans")
    def get_plans():
        return jsonify({"ok": True, "currency": "USDC", "network": "base", "plans": list(PLANS.values())})

    @bp.post("/verify")
    def verify():
        data = request.get_json(silent=True) or {}
        result = store.verify_license(str(data.get("license_key", "")))
        return jsonify(result), (200 if result.get("ok") else 401)

    @bp.get("/selectors")
    def selectors():
        key = request.headers.get("X-License-Key", "").strip()
        if not key:
            return jsonify({"ok": False, "error": "Pro license required for hot selector sync"}), 401
        res = store.verify_license(key)
        if not res.get("ok"):
            return jsonify(res), 401
        return jsonify({"ok": True, "selectors": res["selectors"]})

    return bp


def main():
    parser = argparse.ArgumentParser(description="Chat2Local License Operator CLI")
    parser.add_argument("--db", default="bridge_licenses.db", help="SQLite DB path")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_issue = sub.add_parser("issue", help="Issue a new Pro license key")
    p_issue.add_argument("--owner", required=True, help="Wallet address or username")
    p_issue.add_argument("--plan", choices=list(PLANS.keys()), default="monthly")
    p_issue.add_argument("--order", default="", help="USDC order reference / tx hash")

    p_revoke = sub.add_parser("revoke", help="Revoke an existing license key")
    p_revoke.add_argument("license_key")

    sub.add_parser("list", help="List all licenses")

    args = parser.parse_args()
    default_sel = Path(__file__).resolve().parent.parent / "extension" / "selectors.default.json"
    store = BridgeLicenseStore(args.db, default_selectors_path=default_sel)

    if args.cmd == "issue":
        print(json.dumps(store.issue_license(args.owner, args.plan, args.order), ensure_ascii=False, indent=2))
    elif args.cmd == "revoke":
        print(json.dumps({"ok": store.revoke_license(args.license_key)}))
    elif args.cmd == "list":
        print(json.dumps(store.list_licenses(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
