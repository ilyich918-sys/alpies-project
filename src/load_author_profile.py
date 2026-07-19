from pathlib import Path

import yaml


def load_author_profile():
    config_path = (
        Path(__file__).resolve().parent.parent / "config" / "author_profile.yaml"
    )
    with config_path.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file)
