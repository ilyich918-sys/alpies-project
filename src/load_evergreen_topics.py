from pathlib import Path

import yaml


def load_evergreen_topics():
    config_path = (
        Path(__file__).resolve().parent.parent / "config" / "evergreen_topics.yaml"
    )
    with config_path.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file)
