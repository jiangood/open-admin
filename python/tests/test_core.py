from __future__ import annotations

from types import SimpleNamespace

import bcrypt

from open_admin.core.security import verify_password
from open_admin.core.utils import get_client_ip
from open_admin.database import normalize_database_url


def test_client_ip_uses_last_forwarded_and_prefers_real_ip():
    def request(headers=None, host="10.0.0.9"):
        return SimpleNamespace(headers=headers or {}, client=SimpleNamespace(host=host))

    assert get_client_ip(request({"x-forwarded-for": "1.2.3.4, 5.6.7.8"})) == "5.6.7.8"
    assert get_client_ip(request({"x-forwarded-for": "1.2.3.4, 5.6.7.8", "x-real-ip": "9.9.9.9"})) == "9.9.9.9"
    assert get_client_ip(request({"x-forwarded-for": "1.2.3.4, unknown"})) == "1.2.3.4"
    assert get_client_ip(request()) == "10.0.0.9"


def test_database_url_normalization():
    assert normalize_database_url("mysql://u:p@h/db") == "mysql+pymysql://u:p@h/db"
    assert normalize_database_url("mysql+pymysql://u:p@h/db") == "mysql+pymysql://u:p@h/db"
    assert normalize_database_url("sqlite:///tmp/a.db") == "sqlite:///tmp/a.db"


def test_java_bcrypt_2a_hash_compatible():
    java_style_hash = bcrypt.hashpw(b"Secret@123", bcrypt.gensalt(prefix=b"2a")).decode()
    assert java_style_hash.startswith("$2a$")
    assert verify_password("Secret@123", java_style_hash) is True
