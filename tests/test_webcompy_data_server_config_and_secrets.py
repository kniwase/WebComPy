# browser-dualrun: skip
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from webcompy_data_server.config import (
    CONNECTIONS_FILE_ENV,
    load_connections_config,
)
from webcompy_data_server.secrets import (
    ConnectionConfigError,
    SecretValue,
    SecurityWarning,
    is_secret_field,
    load_secret_file,
    redact_dsn,
    sanitize_error_message,
)


class TestSecretValueAndRedaction:
    def test_masking_and_json_type_error(self) -> None:
        secret = SecretValue("s3cr3t-token")
        assert str(secret) == "***"
        assert repr(secret) == "SecretValue('***')"
        assert f"{secret}" == "***"
        assert "s3cr3t" not in str(secret)
        assert "s3cr3t" not in repr(secret)
        assert secret.get_secret_value() == "s3cr3t-token"
        assert secret.get_secret_str() == "s3cr3t-token"
        assert secret.get_secret_bytes() == b"s3cr3t-token"

        with pytest.raises(TypeError):
            json.dumps({"token": secret})

    def test_constant_time_equality_and_unhashable(self) -> None:
        a = SecretValue("alpha")
        b = SecretValue("alpha")
        c = SecretValue("beta")
        d = SecretValue(b"alpha")

        assert a == b
        assert a != c
        assert a != d
        assert d == SecretValue(b"alpha")
        assert a != "alpha"
        with pytest.raises(TypeError):
            hash(a)

    def test_redact_dsn_and_sanitize_error_message(self) -> None:
        dsn = "postgresql+asyncpg://app:s3cr3t@db.internal:5432/prod"
        redacted = redact_dsn(dsn)
        assert redacted == "postgresql+asyncpg://app:***@db.internal:5432/prod"
        assert "s3cr3t" not in redacted

        msg = f"Connection failed for {dsn} using token tok_live_999"
        sanitized = sanitize_error_message(msg, secrets=[SecretValue("tok_live_999")])
        assert "s3cr3t" not in sanitized
        assert "tok_live_999" not in sanitized
        assert "postgresql+asyncpg://app:***@db.internal:5432/prod" in sanitized

    def test_is_secret_field_classification(self) -> None:
        assert is_secret_field("password")
        assert is_secret_field("api_token")
        assert is_secret_field("private_key")
        assert is_secret_field("client_secret")
        assert is_secret_field("auth_token")
        assert is_secret_field("signing_key")
        assert not is_secret_field("storage_key")
        assert not is_secret_field("partition_key")
        assert not is_secret_field("pool_size")

    @pytest.mark.skipif(os.name != "posix", reason="POSIX permissions check only")
    def test_load_secret_file_posix_permissions_and_newlines(self, tmp_path: Path) -> None:
        token_file = tmp_path / "api_token.txt"
        token_file.write_text("cf-secret-token\r\n", encoding="utf-8")
        token_file.chmod(0o644)

        with pytest.warns(SecurityWarning):
            loaded = load_secret_file(token_file, strict_permissions=False)
        assert loaded.get_secret_value() == "cf-secret-token"

        with pytest.raises(ConnectionConfigError, match="0o644"):
            load_secret_file(token_file, strict_permissions=True)

        token_file.chmod(0o600)
        strict_loaded = load_secret_file(token_file, strict_permissions=True)
        assert strict_loaded.get_secret_value() == "cf-secret-token"

        pem_file = tmp_path / "rsa.p8"
        pem_text = "-----BEGIN PRIVATE KEY-----\nABC\n-----END PRIVATE KEY-----\n"
        pem_file.write_text(pem_text, encoding="utf-8")
        pem_file.chmod(0o600)
        pem_secret = load_secret_file(pem_file, strict_permissions=True, preserve_newlines=True)
        assert pem_secret.get_secret_value() == pem_text


class TestConnectionsConfigLoader:
    def test_discovery_order_and_empty_env_disables_file(self, tmp_path: Path) -> None:
        dot_dir = tmp_path / ".webcompy"
        dot_dir.mkdir()
        (dot_dir / "connections.toml").write_text(
            '[connections.fallback_db]\ntype = "duckdb"\npath = ":memory:"\n',
            encoding="utf-8",
        )

        cfg_dot = load_connections_config(base_dir=tmp_path, environ={})
        assert cfg_dot.source_file == (dot_dir / "connections.toml").resolve()
        assert "fallback_db" in cfg_dot.connections

        root_toml = tmp_path / "connections.toml"
        root_toml.write_text(
            '[connections.root_db]\ntype = "duckdb"\npath = ":memory:"\n',
            encoding="utf-8",
        )
        cfg_root = load_connections_config(base_dir=tmp_path, environ={})
        assert cfg_root.source_file == root_toml.resolve()
        assert "root_db" in cfg_root.connections
        assert "fallback_db" not in cfg_root.connections

        explicit_toml = tmp_path / "custom.toml"
        explicit_toml.write_text(
            '[connections.env_db]\ntype = "duckdb"\npath = ":memory:"\n',
            encoding="utf-8",
        )
        cfg_env = load_connections_config(
            base_dir=tmp_path,
            environ={CONNECTIONS_FILE_ENV: str(explicit_toml)},
        )
        assert cfg_env.source_file == explicit_toml.resolve()
        assert "env_db" in cfg_env.connections

        cfg_disabled = load_connections_config(
            base_dir=tmp_path,
            environ={CONNECTIONS_FILE_ENV: ""},
        )
        assert cfg_disabled.source_file is None
        assert cfg_disabled.connections == {}

        cfg_none = load_connections_config(file_path=None, base_dir=tmp_path, environ={})
        assert cfg_none.source_file is None
        assert cfg_none.connections == {}

        with pytest.raises(ConnectionConfigError, match="does not exist"):
            load_connections_config(
                base_dir=tmp_path,
                environ={CONNECTIONS_FILE_ENV: str(tmp_path / "missing.toml")},
            )

    def test_five_tier_precedence_nested_env_and_fileless_startup(self, tmp_path: Path) -> None:
        (tmp_path / "connections.toml").write_text(
            "[defaults]\n"
            "default_ttl = 15.0\n"
            'cache_scope = "user"\n'
            "timeout_seconds = 25.0\n\n"
            "[connections.app_db]\n"
            'type = "sql"\n'
            'url = "postgresql+asyncpg://u:${DB_PASS:-fallback}@localhost/app"\n'
            "pool_size = 10\n\n"
            "[connections.local_olap]\n"
            'type = "duckdb"\n'
            'path = "./data/olap.duckdb"\n'
            "[connections.local_olap.pragmas]\n"
            "threads = 2\n",
            encoding="utf-8",
        )

        env = {
            "DB_PASS": "from_env",
            "WEBCOMPY_CONN_APP_DB__POOL_SIZE": "20",
            "WEBCOMPY_CONN_LOCAL_OLAP__PRAGMAS__MEMORY_LIMIT": "4GB",
            "WEBCOMPY_CONN_EDGE_DB__TYPE": "d1",
            "WEBCOMPY_CONN_EDGE_DB__MODE": "worker_proxy",
            "WEBCOMPY_CONN_EDGE_DB__ENDPOINT_URL": "https://d1.example.com",
            "WEBCOMPY_CONN_EDGE_DB__API_TOKEN": "tok_edge_123",
            "WEBCOMPY_CONN_EDGE_DB__RETRY_MUTATIONS": "yes",
        }
        cfg = load_connections_config(
            base_dir=tmp_path,
            environ=env,
            overrides={"app_db": {"pool_size": 30}},
        )

        app_db = cfg.connections["app_db"]
        assert app_db.options["pool_size"] == 30
        assert app_db.options["default_ttl"] == 15.0
        assert app_db.options["url"] == "postgresql+asyncpg://u:from_env@localhost/app"
        assert "from_env" not in repr(app_db)

        cfg_no_kwargs = load_connections_config(base_dir=tmp_path, environ=env)
        assert cfg_no_kwargs.connections["app_db"].options["pool_size"] == 20

        local_olap = cfg.connections["local_olap"]
        assert local_olap.options["path"] == str((tmp_path / "data" / "olap.duckdb").resolve())
        assert local_olap.options["pragmas"] == {"threads": 2, "memory_limit": "4GB"}

        edge_db = cfg.connections["edge_db"]
        assert edge_db.type == "d1"
        assert isinstance(edge_db.options["api_token"], SecretValue)
        assert edge_db.options["api_token"].get_secret_value() == "tok_edge_123"
        assert edge_db.options["retry_mutations"] is True

        fileless = load_connections_config(
            file_path=None,
            base_dir=tmp_path,
            environ={
                "WEBCOMPY_CONN_ONLY_ENV__TYPE": "duckdb",
                "WEBCOMPY_CONN_ONLY_ENV__PATH": ":memory:",
                "WEBCOMPY_CONN_ONLY_ENV__READ_ONLY": "false",
            },
        )
        assert fileless.source_file is None
        assert fileless.connections["only_env"].options["read_only"] is False

    def test_unknown_key_missing_env_and_invalid_name_fail_closed(self, tmp_path: Path) -> None:
        bad_key_toml = tmp_path / "bad_key.toml"
        bad_key_toml.write_text(
            '[connections.app_db]\ntype = "sql"\nurl = "sqlite+aiosqlite:///:memory:"\npool_recyle = 3300\n',
            encoding="utf-8",
        )
        with pytest.raises(ConnectionConfigError, match="pool_recyle"):
            load_connections_config(file_path=bad_key_toml, environ={})

        missing_env_toml = tmp_path / "missing_env.toml"
        missing_env_toml.write_text(
            '[connections.app_db]\ntype = "sql"\nurl = "postgresql+asyncpg://u:${UNSET_DB_PASSWORD}@host/db"\n',
            encoding="utf-8",
        )
        with pytest.raises(ConnectionConfigError, match="UNSET_DB_PASSWORD"):
            load_connections_config(file_path=missing_env_toml, environ={})

        bad_name_toml = tmp_path / "bad_name.toml"
        bad_name_toml.write_text(
            '[connections.app__db]\ntype = "duckdb"\n',
            encoding="utf-8",
        )
        with pytest.raises(ConnectionConfigError, match="app__db"):
            load_connections_config(file_path=bad_name_toml, environ={})

        with pytest.raises(ConnectionConfigError, match="Invalid boolean"):
            load_connections_config(
                file_path=None,
                environ={
                    "WEBCOMPY_CONN_OLAP__TYPE": "duckdb",
                    "WEBCOMPY_CONN_OLAP__READ_ONLY": "maybe",
                },
            )

    @pytest.mark.skipif(os.name != "posix", reason="POSIX permissions check only")
    def test_secret_file_conflict_and_strict_permissions_in_toml(self, tmp_path: Path) -> None:
        tok_path = tmp_path / "d1.token"
        tok_path.write_text("my-d1-token\n", encoding="utf-8")
        tok_path.chmod(0o644)

        strict_toml = tmp_path / "strict.toml"
        strict_toml.write_text(
            "[defaults]\n"
            "strict_permissions = true\n\n"
            "[connections.edge]\n"
            'type = "d1"\n'
            'mode = "rest_api"\n'
            'account_id = "acc"\n'
            'database_id = "db"\n'
            'api_token_file = "./d1.token"\n',
            encoding="utf-8",
        )
        with pytest.raises(ConnectionConfigError, match="0o644"):
            load_connections_config(file_path=strict_toml, environ={})

        tok_path.chmod(0o600)
        cfg = load_connections_config(file_path=strict_toml, environ={})
        assert cfg.connections["edge"].options["api_token"].get_secret_value() == "my-d1-token"

        conflict_toml = tmp_path / "conflict.toml"
        conflict_toml.write_text(
            '[connections.edge]\ntype = "d1"\napi_token = "inline"\napi_token_file = "./d1.token"\n',
            encoding="utf-8",
        )
        with pytest.raises(ConnectionConfigError, match="api_token"):
            load_connections_config(file_path=conflict_toml, environ={})

        override_cfg = load_connections_config(
            file_path=strict_toml,
            environ={"WEBCOMPY_CONN_EDGE__API_TOKEN": "env-override-token"},
        )
        assert override_cfg.connections["edge"].options["api_token"].get_secret_value() == "env-override-token"
