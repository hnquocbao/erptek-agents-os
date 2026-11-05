"""Run against the live local Odoo (infra/odoo/run.sh start) with the non-admin agent key."""
import os
import xmlrpc.client

import pytest


def test_server_info(call):
    info = call("server_info")
    assert info["odoo_server_version"].startswith("19")
    assert info["transport"] == "json2"
    assert info["read_only"] is True
    assert "res.users" not in info["allowed_models"]


def test_list_partners(call):
    rows = call("search_records", model="res.partner", fields=["name", "email", "country_id"], limit=5)
    assert 0 < len(rows) <= 5
    assert set(rows[0]) <= {"id", "name", "email", "country_id"}


def test_list_products(call):
    rows = call("search_records", model="product.product", domain=[["list_price", ">", 0]],
                fields=["default_code", "name", "list_price", "qty_available"], limit=10)
    assert rows and "list_price" in rows[0]


def test_read_sale_order_with_lines(call):
    orders = call("search_records", model="sale.order", fields=["name"], limit=50)
    assert orders, "agent should see its own demo order"
    full = None
    for o in orders:
        rec = call("get_record", model="sale.order", id=o["id"])
        if rec["order_line"]:
            full = rec
            break
    assert full, "need an order with lines"
    assert {"name", "partner_id", "amount_total", "state", "order_line"} <= set(full)
    lines = call("search_records", model="sale.order.line", domain=[["order_id", "=", full["id"]]])
    assert {l["id"] for l in lines} == set(full["order_line"])


@pytest.mark.parametrize("model", ["res.users", "account.move", "ir.config_parameter"])
def test_forbidden_model_refused(call, model):
    with pytest.raises(RuntimeError, match="not allowlisted"):
        call("search_records", model=model, fields=["name"])
    with pytest.raises(RuntimeError, match="not allowlisted"):
        call("get_record", model=model, id=1)


def test_forbidden_field_refused(call):
    with pytest.raises(RuntimeError, match=r"vat.*not allowlisted"):
        call("search_records", model="res.partner", fields=["name", "vat"])
    with pytest.raises(RuntimeError, match="not allowlisted"):
        call("get_record", model="res.partner", id=1, fields=["vat"])


def test_forbidden_field_in_domain_refused(call):
    with pytest.raises(RuntimeError, match="domain field 'vat'"):
        call("search_records", model="res.partner", domain=[["vat", "!=", False]], fields=["name"])
    with pytest.raises(RuntimeError, match="dotted"):
        call("search_records", model="sale.order", domain=[["partner_id.vat", "=", "x"]], fields=["name"])


def test_limit_over_200_refused(call):
    with pytest.raises(RuntimeError, match="exceeds maximum"):
        call("search_records", model="res.partner", limit=500)


def test_default_search_returns_only_allowlisted_fields(call):
    rows = call("search_records", model="res.partner", limit=3)
    assert set(rows[0]) <= {"id", "name", "email", "phone", "city", "country_id"}


def test_odoo_record_rule_hides_other_salesperson_order(call):
    """Order S-HIDDEN-ADMIN is owned by admin; the agent has 'Own documents only' so Odoo hides it,
    even though sale.order is allowlisted. Admin (demo pw admin) confirms it really exists."""
    admin = xmlrpc.client.ServerProxy(os.environ["ODOO_URL"] + "/xmlrpc/2/common")
    uid = admin.authenticate(os.environ["ODOO_DB"], "admin", "admin", {})
    if not uid:
        pytest.skip("admin/admin not available to prove the order exists")
    obj = xmlrpc.client.ServerProxy(os.environ["ODOO_URL"] + "/xmlrpc/2/object")
    ids = obj.execute_kw(os.environ["ODOO_DB"], uid, "admin", "sale.order", "search", [[["name", "=", "S-HIDDEN-ADMIN"]]])
    assert ids, "seed order missing: rerun infra/odoo/run.sh agent-user"
    assert call("search_records", model="sale.order", domain=[["name", "=", "S-HIDDEN-ADMIN"]], fields=["name"]) == []
    with pytest.raises(RuntimeError, match="not found or not accessible"):
        call("get_record", model="sale.order", id=ids[0])


def test_agent_is_not_admin():
    """Independent proof via admin XML-RPC: agent user has no Settings/Administration group."""
    c = xmlrpc.client.ServerProxy(os.environ["ODOO_URL"] + "/xmlrpc/2/common")
    uid = c.authenticate(os.environ["ODOO_DB"], "admin", "admin", {})
    if not uid:
        pytest.skip("admin/admin not available")
    o = xmlrpc.client.ServerProxy(os.environ["ODOO_URL"] + "/xmlrpc/2/object")
    db = os.environ["ODOO_DB"]
    u = o.execute_kw(db, uid, "admin", "res.users", "search_read",
                     [[["login", "=", os.environ["ODOO_LOGIN"]]]], {"fields": ["all_group_ids"]})[0]
    names = [g["full_name"] for g in o.execute_kw(db, uid, "admin", "res.groups", "read", [u["all_group_ids"]], {"fields": ["full_name"]})]
    assert not any("Administration" in n or "Settings" in n for n in names), names
    assert any("Sales" in n for n in names) and any("Inventory" in n for n in names)


def test_xmlrpc_fallback_transport(monkeypatch):
    from odoo_mcp.odoo_client import OdooClient
    c = OdooClient(os.environ["ODOO_URL"], os.environ["ODOO_DB"], os.environ["ODOO_LOGIN"],
                   os.environ["AGENT_API_KEY"], transport="xmlrpc")
    rows = c.search_read("res.partner", [], ["name"], 2)
    assert len(rows) == 2 and c.detect_transport() == "xmlrpc"
