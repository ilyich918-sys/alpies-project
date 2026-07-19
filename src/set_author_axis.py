import sys
from pathlib import Path

import yaml


def set_author_axis(axis_name, axis_value):
    config_path = Path(__file__).resolve().parent.parent / "config" / "author_profile.yaml"
    with config_path.open("r", encoding="utf-8") as file:
        profile = yaml.safe_load(file)

    axes = profile.get("worldview_axes", {})
    if axis_name not in axes:
        available = ", ".join(sorted(axes.keys()))
        raise ValueError(f"Unknown axis '{axis_name}'. Available axes: {available}")

    try:
        axis_value = int(axis_value)
    except ValueError as error:
        raise ValueError("Axis value must be an integer from 1 to 10") from error

    if axis_value < 1 or axis_value > 10:
        raise ValueError("Axis value must be between 1 and 10")

    old_value = axes[axis_name].get("value")
    axes[axis_name]["value"] = axis_value

    with config_path.open("w", encoding="utf-8") as file:
        yaml.safe_dump(profile, file, allow_unicode=True, sort_keys=False)

    return old_value, axis_value, axes[axis_name]


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python3 src/set_author_axis.py <axis_name> <value>")
        sys.exit(1)

    axis_name = sys.argv[1]
    axis_value = sys.argv[2]

    try:
        old_value, new_value, axis_meta = set_author_axis(axis_name, axis_value)
    except ValueError as error:
        print(error)
        sys.exit(1)

    print(f"Updated {axis_name}: {old_value} -> {new_value}")
    print(
        f"Scale: {axis_meta.get('low_label', '')} -> {axis_meta.get('high_label', '')}"
    )
    interpretation = axis_meta.get("interpretation")
    if interpretation:
        print(f"Meaning: {interpretation}")
