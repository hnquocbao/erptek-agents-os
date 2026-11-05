"""Minimal read-only Odoo client. The only RPC method it can ever call is search_read:
no write/create/unlink and no raw execute_kw are exposed."""
from __future__ import annotations

import xmlrpc.client
from typing import Any

import httpx

READ_METHOD = "search_read"  # the single hard-coded Odoo method


class OdooError(Exception):
    pass


class OdooClient:
    def __init__(self, url: str, db: str, login: str, api_key: str, transport: str = "auto", timeout: float = 30):
        self.url = url.rstrip("/")
        self.db, self.login, self._key = db, login, api_key
        self.requested = transport
        self.transport: str | None = None if transport == "auto" else transport
        self._http = httpx.Client(timeout=timeout)
        self._uid: int | None = None
        self._version: dict | None = None

    # ---- version / transport detection --------------------------------------------------
    def version(self) -> dict:
        if self._version is None:
            r = self._http.post(f"{self.url}/web/webclient/version_info", json={},
                                headers={"Content-Type": "application/json"})
            r.raise_for_status()
            self._version = r.json().get("result", {})
        return self._version

    def detect_transport(self) -> str:
        if self.transport:
            return self.transport
        try:
            self._json2("res.partner", {"domain": [], "fields": ["id"], "limit": 1})
            self.transport = "json2"
        except OdooError as e:
            if getattr(e, "status", None) in (404, 405):  # route missing: Odoo < 19
                self.transport = "xmlrpc"
            else:
                raise
        return self.transport

    # ---- transports ------------------------------------------------------------------------
    def _json2(self, model: str, kwargs: dict) -> list[dict]:
        r = self._http.post(
            f"{self.url}/json/2/{model}/{READ_METHOD}",
            json=kwargs,
            headers={"Authorization": f"bearer {self._key}", "X-Odoo-Database": self.db},
        )
        if r.status_code == 200:
            return r.json()
        try:
            msg = r.json().get("message", r.text[:200])
        except Exception:
            msg = r.text[:200]
        err = OdooError(f"Odoo JSON-2 HTTP {r.status_code}: {msg}")
        err.status = r.status_code  # type: ignore[attr-defined]
        raise err

    def _xmlrpc(self, model: str, kwargs: dict) -> list[dict]:
        try:
            if self._uid is None:
                common = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/common")
                self._uid = common.authenticate(self.db, self.login, self._key, {})
                if not self._uid:
                    raise OdooError("Odoo XML-RPC authentication failed")
            obj = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/object")
            kw = dict(kwargs)
            domain = kw.pop("domain", [])
            return obj.execute_kw(self.db, self._uid, self._key, model, READ_METHOD, [domain], kw)
        except xmlrpc.client.Fault as f:
            raise OdooError(f"Odoo XML-RPC fault: {str(f.faultString).splitlines()[-1][:200]}") from f

    # ---- the one public read primitive ---------------------------------------------------
    def search_read(self, model: str, domain: list, fields: list[str], limit: int) -> list[dict]:
        kwargs = {"domain": domain, "fields": fields, "limit": limit}
        if self.detect_transport() == "json2":
            return self._json2(model, kwargs)
        return self._xmlrpc(model, kwargs)
