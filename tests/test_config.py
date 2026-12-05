import pytest

from sqlagent.config import Settings


def make(**overrides) -> Settings:
    values = dict(shop_owner_password="owner-secret", agent_ro_password="agent-secret")
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_conninfo_uses_role_password():
    s = make()
    assert "user=agent_ro" in s.conninfo("agent_ro")
    assert "password=agent-secret" in s.conninfo("agent_ro")
    assert "password=owner-secret" in s.conninfo("shop_owner")


def test_unknown_role_rejected():
    with pytest.raises(ValueError):
        make().conninfo("postgres")


def test_secrets_hidden_in_repr():
    assert "agent-secret" not in repr(make())
