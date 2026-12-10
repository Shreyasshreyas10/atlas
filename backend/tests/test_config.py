from pathlib import Path

from app import config
from app.config import Settings


def test_settings_load_project_env_independent_of_working_directory(monkeypatch, tmp_path: Path) -> None:
    project_env = tmp_path / "project" / ".env"
    working_dir = tmp_path / "backend-runner"
    project_env.parent.mkdir()
    working_dir.mkdir()
    project_env.write_text("LLM_MODEL=project-root-model\n", encoding="utf-8")
    (working_dir / ".env").write_text("LLM_MODEL=working-directory-model\n", encoding="utf-8")

    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.setitem(Settings.model_config, "env_file", project_env.resolve())
    monkeypatch.chdir(working_dir)

    assert Settings().llm_model == "project-root-model"


def test_application_env_file_is_absolute_project_root_path() -> None:
    assert config.ENV_FILE.is_absolute()
    assert config.ENV_FILE == (config.PROJECT_ROOT / ".env").resolve()
    assert Settings.model_config["env_file"] == config.ENV_FILE


def test_env_setting_names_excludes_values(monkeypatch, tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("LLM_MODEL=never-log-this-value\nANTHROPIC_API_KEY=secret-value\n", encoding="utf-8")
    monkeypatch.setattr(config, "ENV_FILE", env_file)

    assert config.env_setting_names() == ["ANTHROPIC_API_KEY", "LLM_MODEL"]
