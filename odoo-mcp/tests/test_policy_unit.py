import pytest
from odoo_mcp.policy import Policy, PolicyError
from pathlib import Path

P = Policy.load(Path(__file__).resolve().parents[1] / "policy" / "sales.yaml")


def test_limit_cap():
    assert P.check_limit(200) == 200
    with pytest.raises(PolicyError):
        P.check_limit(201)


@pytest.mark.parametrize("dom", [
    [["partner_id.vat", "=", "x"]],                 # dotted path
    [["vat", "=", "x"]],                            # not allowlisted
    [["name", "=like", "%"]],                       # operator not in list
    [["name", "child_of", 1]],                      # operator not in list
    ["!!"],                                         # junk logical
    [["name", "in", [[1]]]],                        # nested value
])
def test_bad_domains(dom):
    with pytest.raises(PolicyError):
        P.check_domain("res.partner", dom)


def test_good_domain():
    assert P.check_domain("res.partner", ["|", ["name", "ilike", "a"], ["id", "in", [1, 2]]])


@pytest.mark.parametrize("dom", [
    [["partner_id", "ilike", "VN0123"]],        # string search on many2one = name_search oracle
    [["partner_id", "=", "Acme"]],              # string value on many2one
    [["partner_id", "in", ["Acme"]]],           # string inside list
    [["order_line", "like", "x"]],              # one2many with text
    [["id", "=", "1"]],                         # id must be an int
])
def test_relational_fields_ids_only(dom):
    with pytest.raises(PolicyError):
        P.check_domain("sale.order", dom)


def test_relational_fields_accept_ids():
    assert P.check_domain("sale.order", [["partner_id", "in", [7, 8]]]) == [["partner_id", "in", [7, 8]]]
    assert P.check_domain("sale.order", [["partner_id", "=", False]])
