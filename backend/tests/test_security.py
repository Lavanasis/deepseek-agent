"""密码哈希与令牌摘要工具的单元测试。"""

from app.core.security import hash_password, hash_token, new_token, verify_password


def test_password_hash_roundtrip():
    stored = hash_password("Passw0rd!")

    assert stored.startswith("scrypt$")
    assert verify_password("Passw0rd!", stored)
    assert not verify_password("WrongPass1", stored)


def test_verify_password_rejects_malformed_hash():
    assert not verify_password("Passw0rd!", "not-a-valid-hash")


def test_tokens_are_random_but_hash_is_stable():
    token = new_token()

    assert token != new_token()
    assert hash_token(token) == hash_token(token)
    assert len(hash_token(token)) == 64
