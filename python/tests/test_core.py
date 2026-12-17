from __future__ import annotations

import bcrypt

from open_admin.core.security import verify_password
from open_admin.database import normalize_database_url


def test_database_url_normalization():
    assert normalize_database_url("mysql://u:p@h/db") == "mysql+pymysql://u:p@h/db"
    assert normalize_database_url("mysql+pymysql://u:p@h/db") == "mysql+pymysql://u:p@h/db"
    assert normalize_database_url("sqlite:///tmp/a.db") == "sqlite:///tmp/a.db"


def test_java_bcrypt_2a_hash_compatible():
    java_style_hash = bcrypt.hashpw(b"Secret@123", bcrypt.gensalt(prefix=b"2a")).decode()
    assert java_style_hash.startswith("$2a$")
    assert verify_password("Secret@123", java_style_hash) is True
