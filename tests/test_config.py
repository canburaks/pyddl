from __future__ import annotations

from pyddl.config import load_config


def test_load_config_from_pyproject(tmp_path):
    config_path = tmp_path / "pyproject.toml"
    config_path.write_text(
        """
[tool.pyddl]
model_packages = ["example.models"]
migrations_dir = "schemas"
database_url_env = "TEST_DATABASE_URL"
postgres_schema = "app"
""",
        encoding="utf-8",
    )

    config = load_config(config_path)

    assert config.model_packages == ("example.models",)
    assert config.migrations_dir == tmp_path / "schemas"
    assert config.database_url_env == "TEST_DATABASE_URL"
    assert config.postgres_schema == "app"
