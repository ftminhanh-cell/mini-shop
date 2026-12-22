"""Static smoke checks; does not require MySQL or third-party gateways."""
import ast
from pathlib import Path
from jinja2 import Environment

ROOT = Path(__file__).resolve().parent
app_source = (ROOT / "app.py").read_text(encoding="utf-8")
ast.parse(app_source)
print("PASS: app.py syntax")

env = Environment()
env.filters["vnd"] = lambda value: value
for template in sorted((ROOT / "templates").glob("*.html")):
    env.from_string(template.read_text(encoding="utf-8"))
print("PASS: all Jinja templates parse")

route_names = []
sources = [app_source] + [p.read_text(encoding="utf-8") for p in sorted((ROOT / "features").glob("*.py"))]
for source in sources:  # route nằm ở app.py và trong package features/
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for dec in node.decorator_list:
                if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute) and dec.func.attr == "route":
                    route_names.append(node.name)
assert len(route_names) == len(set(route_names)), "Duplicate route function names"
required = {
    "payment_start", "vnpay_return", "momo_ipn", "bank_transfer_webhook",
    "event_list", "event_detail", "admin_events", "admin_event_create",
    "admin_event_edit", "admin_event_status", "admin_event_delete",
    "shop_profile", "seller_update_profile",
    "notifications_page", "request_return", "seller_process_return",
    "admin_refund_return", "admin_category_commission",
    "admin_seller_commission", "admin_product_commission", "api_voucher_preview",
    "chat_page", "chat_start", "chat_conversations_api", "chat_messages_api", "chat_send_api",
    "chat_unread_api", "seller_revenue_api", "admin_revenue_api",
    "forgot_password", "reset_password", "verify_email", "verify_phone", "address_book", "coins_page",
    "platform_voucher_preview", "shop_follow", "following_page", "submit_report", "search_suggest",
    "seller_tools", "seller_bundle_create", "seller_bulk_upload", "seller_order_label", "seller_export_revenue",
    "seller_review_reply", "admin_tools", "admin_voucher_create", "admin_report_action", "admin_staff_create",
    "admin_role_permissions", "admin_export_revenue"
}
assert required.issubset(set(route_names)), f"Missing routes: {required - set(route_names)}"
print("PASS: route declarations and commerce flows")

schema = (ROOT / "schema.sql").read_text(encoding="utf-8").upper()
assert "DROP DATABASE" not in schema, "schema.sql must not drop the database"
for table in ("NOTIFICATIONS", "RETURN_REQUESTS", "PAYMENT_EVENTS", "COMMISSION_REFUNDS",
              "COMMISSION_RECORDS", "SELLER_WALLET", "EVENTS", "EVENT_PRODUCTS", "SELLERS",
              "CHAT_CONVERSATIONS", "CHAT_MESSAGES"):
    assert f"CREATE TABLE {table}" in schema, f"Missing table {table}"
assert "SHOP_DESCRIPTION" in schema, "Missing shop_description column in sellers"
print("PASS: schema safety and required tables")

assert '"BANK_QR"' in app_source and "MINISHOP" in app_source, "Missing VietQR bank transfer flow"
assert "SEPAY_API_KEY" in app_source and "BANK_TRANSFER_RECEIVED" in app_source, "Missing SePay webhook validation"
account_source = (ROOT / "features" / "account.py").read_text(encoding="utf-8")
util_source = (ROOT / "features" / "util.py").read_text(encoding="utf-8")
assert "esms_send_otp" in account_source and "esms_check_otp" in account_source, "Missing eSMS OTP flow"
assert "CheckCodeGen_V4_get" in util_source and "SendMessageAutoGenCode_V4_get" in util_source, "Missing eSMS API calls"
assert "phone_verified_phone" in app_source and "xác minh số điện thoại" in app_source.lower(), "Checkout must require verified phone"
print("PASS: VietQR + SePay, eSMS OTP, and verified-phone checkout guard")
