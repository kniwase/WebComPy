# browser-dualrun: skip
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from webcompy_server.data.config import (
    CONNECTIONS_FILE_ENV,
    load_connections_config,
)
from webcompy_server.data.secrets import (
    ConnectionConfigError,
    SecretValue,
    SecurityWarning,
    is_secret_field,
    load_secret_file,
    redact_dsn,
    sanitize_error_message,
)


class TestSecretValueAndRedaction:
    @pytest.mark.spec("TEST-DATASRV-002")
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

    @pytest.mark.spec("TEST-DATASRV-001")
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

    @pytest.mark.spec("TEST-DATASRV-002")
    def test_redact_dsn_and_sanitize_error_message(self) -> None:
        dsn = "postgresql+asyncpg://app:s3cr3t@db.internal:5432/prod"
        redacted = redact_dsn(dsn)
        assert redacted == "postgresql+asyncpg://app:***@db.internal:5432/prod"
        assert "s3cr3t" not in redacted

        msg = f"Connection failed for {dsn} using token tok_live_999"
        sanitized = sanitize_error_message(msg, secrets=[SecretValue("tok"), SecretValue("tok_live_999")])
        assert "s3cr3t" not in sanitized
        assert "tok_live_999" not in sanitized
        assert "_live_999" not in sanitized
        assert "postgresql+asyncpg://app:***@db.internal:5432/prod" in sanitized

    @pytest.mark.spec("TEST-CONFIG-003")
    def test_is_secret_field_classification(self) -> None:
        assert is_secret_field("password")
        assert is_secret_field("api_token")
        assert is_secret_field("private_key")
        assert is_secret_field("client_secret")
        assert is_secret_field("auth_token")
        assert is_secret_field("signing_key")
        assert not is_secret_field("storage_key")
        assert not is_secret_field("partition_key")
        assert not is_secret_field("timeout_seconds")

    @pytest.mark.spec("TEST-DATASRV-006")
    def test_load_secret_file_posix_permissions_and_newlines(self, tmp_path: Path) -> None:
        if os.name != "posix":
            pytest.fail("POSIX permissions check only")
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
    @pytest.mark.spec("TEST-DATASRV-001")
    def test_optional_discovery_and_empty_env_disables_file(self, tmp_path: Path) -> None:
        cfg_absent = load_connections_config(base_dir=tmp_path, environ={})
        assert cfg_absent.source_file is None
        assert cfg_absent.connections == {}

        root_toml = tmp_path / "connections.toml"
        root_toml.write_text(
            '[connections.root_db]\ntype = "sqlite"\npath = ":memory:"\n',
            encoding="utf-8",
        )
        cfg_root = load_connections_config(base_dir=tmp_path, environ={})
        assert cfg_root.source_file == root_toml.resolve()
        assert "root_db" in cfg_root.connections

        explicit_toml = tmp_path / "custom.toml"
        explicit_toml.write_text(
            '[connections.env_db]\ntype = "sqlite"\npath = ":memory:"\n',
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

    @pytest.mark.spec("TEST-DATASRV-001")
    def test_three_tier_precedence_uppercase_merge_env_interpolation_and_fileless_startup(self, tmp_path: Path) -> None:
        (tmp_path / "connections.toml").write_text(
            "[defaults]\n"
            "default_ttl = 15.0\n"
            'cache_scope = "user"\n'
            'timeout_seconds = "${DEFAULT_TIMEOUT:-30}"\n\n'
            "[connections.AppDB]\n"
            'type = "sqlite"\n'
            'path = "./data/${DB_NAME:-app.db}"\n'
            "timeout_seconds = 30.0\n"
            'max_workers = "${APP_WORKERS:-4}"\n',
            encoding="utf-8",
        )

        env = {
            "APP_WORKERS": "6",
            "WEBCOMPY_CONN_APPDB__TIMEOUT_SECONDS": "15",
            "WEBCOMPY_CONN_LOCAL__TYPE": "sqlite",
            "WEBCOMPY_CONN_LOCAL__PATH": ":memory:",
            "WEBCOMPY_CONN_LOCAL__READ_ONLY": "false",
        }
        cfg = load_connections_config(
            base_dir=tmp_path,
            environ=env,
            overrides={"AppDB": {"timeout_seconds": 10.0}},
        )

        app_db = cfg.connections["AppDB"]
        assert app_db.options["timeout_seconds"] == 10.0
        assert app_db.options["default_ttl"] == 15.0
        assert app_db.options["max_workers"] == 6
        assert app_db.options["path"] == str((tmp_path / "data" / "app.db").resolve())

        cfg_no_kwargs = load_connections_config(base_dir=tmp_path, environ=env)
        assert cfg_no_kwargs.connections["AppDB"].options["timeout_seconds"] == 15.0

        local_db = cfg.connections["local"]
        assert local_db.type == "sqlite"
        assert local_db.options["path"] == ":memory:"
        assert local_db.options["read_only"] is False

        fileless = load_connections_config(
            file_path=None,
            base_dir=tmp_path,
            environ={
                "WEBCOMPY_CONN_ONLY_ENV__TYPE": "SQLITE",
                "WEBCOMPY_CONN_ONLY_ENV__PATH": ":memory:",
                "WEBCOMPY_CONN_ONLY_ENV__READ_ONLY": "false",
            },
        )
        assert fileless.source_file is None
        assert fileless.connections["only_env"].type == "sqlite"
        assert fileless.connections["only_env"].options["read_only"] is False

    @pytest.mark.spec("TEST-DATASRV-001")
    def test_unknown_key_missing_env_nested_env_and_invalid_name_fail_closed(self, tmp_path: Path) -> None:
        bad_key_toml = tmp_path / "bad_key.toml"
        bad_key_toml.write_text(
            '[connections.app_db]\ntype = "sqlite"\npath = ":memory:"\ntimeot_seconds = 10\n',
            encoding="utf-8",
        )
        with pytest.raises(ConnectionConfigError, match="timeot_seconds"):
            load_connections_config(file_path=bad_key_toml, environ={})

        missing_env_toml = tmp_path / "missing_env.toml"
        missing_env_toml.write_text(
            '[connections.app_db]\ntype = "sqlite"\npath = "${UNSET_DB_PASSWORD}"\n',
            encoding="utf-8",
        )
        with pytest.raises(ConnectionConfigError, match="UNSET_DB_PASSWORD"):
            load_connections_config(file_path=missing_env_toml, environ={})

        bad_name_toml = tmp_path / "bad_name.toml"
        bad_name_toml.write_text(
            '[connections.app__db]\ntype = "sqlite"\n',
            encoding="utf-8",
        )
        with pytest.raises(ConnectionConfigError, match="app__db"):
            load_connections_config(file_path=bad_name_toml, environ={})

        with pytest.raises(ConnectionConfigError, match="expected flat"):
            load_connections_config(
                file_path=None,
                environ={
                    "WEBCOMPY_CONN_OLAP__TYPE": "sqlite",
                    "WEBCOMPY_CONN_OLAP__PRAGMAS__JOURNAL_MODE": "WAL",
                },
            )

        with pytest.raises(ConnectionConfigError, match="Invalid boolean"):
            load_connections_config(
                file_path=None,
                environ={
                    "WEBCOMPY_CONN_OLAP__TYPE": "sqlite",
                    "WEBCOMPY_CONN_OLAP__READ_ONLY": "maybe",
                },
            )

    @pytest.mark.spec("TEST-DATASRV-002")
    def test_secret_file_conflict_and_strict_permissions_in_toml(self, tmp_path: Path) -> None:
        if os.name != "posix":
            pytest.fail("POSIX permissions check only")
        tok_path = tmp_path / "api.token"
        tok_path.write_text("my-secret-token\n", encoding="utf-8")
        tok_path.chmod(0o644)

        custom_schemas = {"custom_http": {"api_token": SecretValue, "endpoint": str}}

        strict_toml = tmp_path / "strict.toml"
        strict_toml.write_text(
            "[defaults]\n"
            "strict_permissions = true\n\n"
            "[connections.edge]\n"
            'type = "custom_http"\n'
            'endpoint = "https://db.example.com"\n'
            'api_token_file = "./api.token"\n',
            encoding="utf-8",
        )
        with pytest.raises(ConnectionConfigError, match="0o644"):
            load_connections_config(file_path=strict_toml, environ={}, schemas=custom_schemas)

        tok_path.chmod(0o600)
        cfg = load_connections_config(file_path=strict_toml, environ={}, schemas=custom_schemas)
        assert cfg.connections["edge"].options["api_token"].get_secret_value() == "my-secret-token"

        conflict_toml = tmp_path / "conflict.toml"
        conflict_toml.write_text(
            '[connections.edge]\ntype = "custom_http"\napi_token = "inline"\napi_token_file = "./api.token"\n',
            encoding="utf-8",
        )
        with pytest.raises(ConnectionConfigError, match="api_token"):
            load_connections_config(file_path=conflict_toml, environ={}, schemas=custom_schemas)

        override_cfg = load_connections_config(
            file_path=strict_toml,
            environ={"WEBCOMPY_CONN_EDGE__API_TOKEN": "env-override-token"},
            schemas=custom_schemas,
        )
        assert override_cfg.connections["edge"].options["api_token"].get_secret_value() == "env-override-token"


class TestConsolidatedDataServerContracts:
    @pytest.mark.spec("TEST-DATASRV-003")
    def test_connector_registry_resolves_builtins_registered_and_entry_points(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import importlib.metadata

        from webcompy_server.data import (
            CONNECTOR_ENTRY_POINT_GROUP,
            AsyncClientConnection,
            BaseConnection,
            ConnectorRegistry,
            DBAPIConnection,
            SQLiteConnection,
            register_connector,
        )

        assert CONNECTOR_ENTRY_POINT_GROUP == "webcompy_server.data.connectors"

        registry = ConnectorRegistry(discover_entry_points=False)
        assert registry.resolve("sqlite") is SQLiteConnection
        assert registry.resolve("dbapi") is DBAPIConnection
        assert registry.resolve("async_client") is AsyncClientConnection

        class CustomConnector(BaseConnection[object]):
            connector_type = "custom_test"

            async def open(self) -> None:
                return None

            async def close(self) -> None:
                return None

        registry.register("custom_local_test", CustomConnector)
        assert registry.resolve("custom_local_test") is CustomConnector

        register_connector("custom_default_test", CustomConnector)
        from webcompy_server.data.registry import get_default_registry

        assert get_default_registry().resolve("custom_default_test") is CustomConnector

        class FakeEntryPoint:
            name = "clickhouse"

            def load(self) -> type[BaseConnection[object]]:
                return CustomConnector

        def fake_entry_points(*, group: str = "") -> list[FakeEntryPoint]:
            return [FakeEntryPoint()] if group == "webcompy_server.data.connectors" else []

        monkeypatch.setattr(importlib.metadata, "entry_points", fake_entry_points)
        ep_registry = ConnectorRegistry()
        assert ep_registry.resolve("clickhouse") is CustomConnector

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-DATASRV-010")
    async def test_server_testing_doubles_isolate_ambient_config_and_query_memory(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from dataclasses import dataclass

        from webcompy.di import DIScope
        from webcompy_server.data.testing import (
            FakeConnection,
            InMemorySQLiteConnection,
            RecordedCall,
            create_test_data_plugin,
        )

        @dataclass(frozen=True)
        class ItemRow:
            id: int
            label: str

        monkeypatch.setenv("WEBCOMPY_CONN_AMBIENT__TYPE", "sqlite")
        monkeypatch.setenv("WEBCOMPY_CONN_AMBIENT__PATH", ":memory:")

        fake_conn = FakeConnection(name="fake", query_results={"SELECT 1": {"ok": True}})
        plugin = create_test_data_plugin(connections={"fake": fake_conn})
        scope = DIScope()
        await plugin.on_startup(scope)
        try:
            assert plugin.config is not None
            assert plugin.config.connections == {}
            assert set(plugin.connections) == {"fake"}
        finally:
            await plugin.on_shutdown(scope)

        result = await fake_conn.execute_query_sql("SELECT 1", {}, dict)
        assert result == {"ok": True}
        assert len(fake_conn.calls) == 1
        assert isinstance(fake_conn.calls[0], RecordedCall)
        assert fake_conn.calls[0].sql == "SELECT 1"

        mem_conn = InMemorySQLiteConnection(
            name="mem",
            schema_sql=(
                "CREATE TABLE items (id INTEGER PRIMARY KEY, label TEXT);"
                "INSERT INTO items (id, label) VALUES (1, 'alpha');"
            ),
        )
        await mem_conn.open()
        try:
            rows = await mem_conn.execute_query_sql("SELECT id, label FROM items ORDER BY id", {}, list[ItemRow])
            assert rows == [ItemRow(id=1, label="alpha")]
        finally:
            await mem_conn.close()

    @pytest.mark.spec("TEST-DATACTR-007")
    def test_lazy_pyarrow_import_and_actionable_error_message(self) -> None:
        import json
        import subprocess
        import sys

        repo_root = Path(__file__).resolve().parents[3]
        fresh_proc = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import json, sys, webcompy_server.data\n"
                    "drivers = ('pyarrow', 'sqlite3', 'sqlalchemy', 'duckdb', 'snowflake')\n"
                    "print(json.dumps({d: d in sys.modules for d in drivers}))\n"
                ),
            ],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=False,
        )
        assert fresh_proc.returncode == 0, fresh_proc.stderr
        assert json.loads(fresh_proc.stdout.strip()) == {
            "pyarrow": False,
            "sqlite3": False,
            "sqlalchemy": False,
            "duckdb": False,
            "snowflake": False,
        }

        blocked_proc = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import asyncio, sqlite3, sys\n"
                    "from webcompy.data import ArrowTableBytes\n"
                    "from webcompy_server.data import DBAPIConnection\n"
                    "class BlockPyArrow:\n"
                    "    def find_spec(self, fullname, path, target=None):\n"
                    "        if fullname == 'pyarrow' or fullname.startswith('pyarrow.'):\n"
                    "            raise ImportError('blocked pyarrow')\n"
                    "        return None\n"
                    "sys.meta_path.insert(0, BlockPyArrow())\n"
                    "async def main():\n"
                    "    conn = DBAPIConnection(name='b', factory=lambda: sqlite3.connect(':memory:', check_same_thread=False))\n"
                    "    await conn.open()\n"
                    "    try:\n"
                    "        await conn.execute_query_sql('SELECT 1 AS n', {}, ArrowTableBytes)\n"
                    "    finally:\n"
                    "        await conn.close()\n"
                    "try:\n"
                    "    asyncio.run(main())\n"
                    "except ImportError as exc:\n"
                    "    assert 'webcompy-server[arrow]' in str(exc), str(exc)\n"
                    "    print('OK')\n"
                    "else:\n"
                    "    raise AssertionError('Expected ImportError when pyarrow is blocked')\n"
                ),
            ],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=False,
        )
        assert blocked_proc.returncode == 0, blocked_proc.stderr
        assert blocked_proc.stdout.strip() == "OK"

