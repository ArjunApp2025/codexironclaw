from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "lmstudio_config.json"


def main() -> None:
    print("LM Studio Qwen analysis scaffold is ready.")
    print(f"Config: {CONFIG_PATH}")
    print("Next step: add prompts and few-shot examples, then implement the request pipeline.")


if __name__ == "__main__":
    main()
