from eng_spec import config


def test_paths_point_inside_project():
    assert config.DATA_DIR.parent == config.PROJECT_ROOT
    assert (config.PROJECT_ROOT / "pyproject.toml").exists()
