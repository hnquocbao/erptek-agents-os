"""Create the non-admin agent user + API key. Run via:
   ./run.sh agent-user  (writes the key to ../../odoo-mcp/.env)
Prints a line  AGENT_API_KEY=<key>  on stdout. Idempotent for the user; always mints a new key.
Also seeds one sale order owned by another salesperson (admin) for the record-rule test."""
LOGIN = "agent.sales@erptek.local"
env = env  # noqa  provided by odoo shell
G = lambda x: env.ref(x)
groups = [G("sales_team.group_sale_salesman"), G("stock.group_stock_user")]  # own docs + inventory user
user = env["res.users"].with_context(no_reset_password=True).search([("login", "=", LOGIN)])
if not user:
    user = env["res.users"].with_context(no_reset_password=True).create({
        "name": "Agent Sales (MCP)", "login": LOGIN, "email": LOGIN,
        "group_ids": [(6, 0, [g.id for g in groups])],
    })
assert not user.has_group("base.group_system"), "agent must not be admin"
assert not user.has_group("base.group_erp_manager"), "agent must not be settings manager"
# an order owned by someone else -> hidden by "own documents only" rule
admin = env.ref("base.user_admin")
partner = env["res.partner"].search([("customer_rank", ">=", 0)], limit=1)
if not env["sale.order"].search([("name", "=", "S-HIDDEN-ADMIN")]):
    so = env["sale.order"].create({"partner_id": partner.id, "user_id": admin.id})
    so.name = "S-HIDDEN-ADMIN"
# an order owned by the agent
if not env["sale.order"].search([("user_id", "=", user.id)]):
    prod = env["product.product"].search([("sale_ok", "=", True)], limit=1)
    env["sale.order"].create({"partner_id": partner.id, "user_id": user.id,
        "order_line": [(0, 0, {"product_id": prod.id, "product_uom_qty": 2})]})
env.cr.commit()
key = env["res.users.apikeys"].with_user(user).sudo()._generate(None, "mcp-spike", None)
env.cr.commit()
print("AGENT_API_KEY=" + key)
