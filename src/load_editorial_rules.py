from pathlib import Path

import yaml


def load_editorial_rules():
    config_path = (
        Path(__file__).resolve().parent.parent / "config" / "editorial_rules.yaml"
    )
    with config_path.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file)
