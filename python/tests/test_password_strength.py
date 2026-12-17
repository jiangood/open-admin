from __future__ import annotations

from open_admin.core.utils import is_strength_ok, password_strength_level


def test_hutool_compatible_password_strength():
    # 与 Java 侧 PasswordTool / hutool PasswdStrength 的等级保持一致
    assert password_strength_level("Admin@1234") == "STRONG"
    assert password_strength_level("abc12345") == "MIDIUM"
    assert password_strength_level("abcdefgh12") == "EASY"
    assert password_strength_level("12345678") == "EASY"
    assert password_strength_level("GEN-abcdef123456") == "VERY_STRONG"
    assert password_strength_level("aA1!aA1!") == "MIDIUM"
    assert password_strength_level("Abcd1234") == "MIDIUM"
    assert password_strength_level("Password123!") == "STRONG"
    assert is_strength_ok("abc12345") is True
    assert is_strength_ok("abcdefgh12") is False
    assert is_strength_ok("123456") is False
    assert is_strength_ok("password") is False
    assert is_strength_ok("Admin@1234Admin@1234") is True
