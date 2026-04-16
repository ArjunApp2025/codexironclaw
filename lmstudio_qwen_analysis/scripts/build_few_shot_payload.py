from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROMPTS_DIR = ROOT / "prompts"
EXAMPLES_DIR = ROOT / "examples"


def main() -> None:
    print("Few-shot payload builder scaffold is ready.")
    print(f"Prompts dir: {PROMPTS_DIR}")
    print(f"Examples dir: {EXAMPLES_DIR}")
    print("Next step: provide prompt content and example pairs.")


if __name__ == "__main__":
    main()
