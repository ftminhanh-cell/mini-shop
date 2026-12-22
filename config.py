import os

def _load_dotenv():
    """Tự động đọc file .env nếu có mà không cần cài thêm thư viện ngoài."""
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

_load_dotenv()

# ==============================================================================
# CẤU HÌNH KẾT NỐI MYSQL
# Nếu MySQL của bạn có đặt mật khẩu cho user 'root', hãy điền vào 'password' bên dưới
# (Laragon mặc định password là "", MySQL Workbench thường là mật khẩu bạn đặt lúc cài)
# ==============================================================================
DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "port": int(os.environ.get("DB_PORT", 3306)),
    "user": os.environ.get("DB_USER", "root"),
    "password": os.environ.get("DB_PASSWORD", ""),
    "database": os.environ.get("DB_NAME", "mini_shop_db"),
    "charset": "utf8mb4",
    "collation": "utf8mb4_unicode_ci",
    "autocommit": False,
}

SECRET_KEY = os.environ.get("SECRET_KEY", "mini-shop-super-secret-key-2026")
DEBUG_MODE = os.environ.get("FLASK_DEBUG", "1") == "1"
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "static", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
PLATFORM_COMMISSION_RATE = 0.05  # Phí hoa hồng sàn 5%
