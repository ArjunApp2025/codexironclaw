from __future__ import annotations

import json
from pathlib import Path

from analysis import run_analysis
from few_shot_prompting import (
    BOX_DENSE_CAPTION_PROMPT,
    BOX_DENSE_CAPTION_USER_TEXT,
    BOX_EXPECTED_FIELDS,
    BOX_USER_TEXT,
    CONVEYOR_EXPECTED_FIELDS,
    CONVEYOR_PROMPT,
    CONVEYOR_USER_TEXT,
    DENSE_CAPTION_PROMPT,
    DENSE_CAPTION_USER_TEXT,
    SYSTEM_PROMPT,
)
from ingestion import sample_every_nth_frame


ROOT = Path(__file__).resolve().parent
OUTPUT_ROOT = ROOT / "output" / "video_box_inspector"
BASE_URL = "http://127.0.0.1:1234/v1"
MODEL_NAME = "cosmos-reason2-2b"


class DummyProgress:
    def progress(self, _value: float) -> None:
        pass


class DummyStatus:
    def write(self, _value: str) -> None:
        pass


def latest_run_dir(name: str) -> Path:
    base = OUTPUT_ROOT / name
    candidates = [p for p in base.iterdir() if p.is_dir()]
    if not candidates:
        raise FileNotFoundError(f"No runs found under {base}")
    return sorted(candidates)[-1]


def load_frames(run_dir: Path) -> list[dict[str, object]]:
    frames_dir = run_dir / "frames"
    frames = []
    for idx, frame_path in enumerate(sorted(frames_dir.glob("frame_*.jpg")), start=1):
        parts = frame_path.stem.split("_")
        second_mark = 0.0
        if len(parts) >= 3 and parts[2].endswith("s"):
            second_mark = float(parts[2][:-1])
        frames.append(
            {
                "frame_index": idx,
                "second_mark": second_mark,
                "frame_path": str(frame_path.resolve()),
            }
        )
    if not frames:
        raise RuntimeError(f"No frames found in {frames_dir}")
    return frames


def find_video(run_dir: Path) -> str:
    for path in sorted(run_dir.iterdir()):
        if path.is_file() and path.suffix.lower() in {".mp4", ".mov", ".avi", ".mkv", ".m4v"}:
            return str(path.resolve())
    return ""


def result_to_dict(result) -> dict[str, object]:
    structured = {label: value for label, value in result.fields}
    return {
        "frame_index": result.frame_index,
        "second_mark": result.second_mark,
        "frame_path": result.frame_path,
        "structured_analysis": structured,
        "dense_caption": result.dense_caption,
        "raw_response": result.raw_response,
    }


def analyze_box_inspection(run_dir: Path) -> dict[str, object]:
    all_frames = load_frames(run_dir)
    frames = sample_every_nth_frame(all_frames, 3)
    results = run_analysis(
        BASE_URL,
        MODEL_NAME,
        frames,
        DummyProgress(),
        DummyStatus(),
        0.1,
        SYSTEM_PROMPT,
        BOX_USER_TEXT,
        BOX_EXPECTED_FIELDS,
        dense_caption_prompt=BOX_DENSE_CAPTION_PROMPT,
        dense_caption_user_text=BOX_DENSE_CAPTION_USER_TEXT,
    )
    return {
        "feed_name": "cam1_box_inspection",
        "source_video": find_video(run_dir),
        "model": MODEL_NAME,
        "run_dir": str(run_dir.resolve()),
        "frame_sampling": f"1 fps extraction, sampled every 3rd frame for export ({len(frames)} of {len(all_frames)} frames)",
        "frames": [result_to_dict(r) for r in results],
    }


def analyze_conveyor(run_dir: Path) -> dict[str, object]:
    all_frames = load_frames(run_dir)
    frames = sample_every_nth_frame(all_frames, 10)
    results = run_analysis(
        BASE_URL,
        MODEL_NAME,
        frames,
        DummyProgress(),
        DummyStatus(),
        0.1,
        CONVEYOR_PROMPT,
        CONVEYOR_USER_TEXT,
        CONVEYOR_EXPECTED_FIELDS,
        dense_caption_prompt=DENSE_CAPTION_PROMPT,
        dense_caption_user_text=DENSE_CAPTION_USER_TEXT,
    )
    return {
        "feed_name": "cam2_conveyor_monitoring",
        "source_video": find_video(run_dir),
        "model": MODEL_NAME,
        "run_dir": str(run_dir.resolve()),
        "frame_sampling": f"1 fps extraction, sampled every 10th frame for export ({len(frames)} of {len(all_frames)} frames)",
        "frames": [result_to_dict(r) for r in results],
    }


def write_json(path: Path, payload: dict[str, object]) -> None:
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def main() -> None:
    cam1_run = latest_run_dir("box_inspection")
    cam2_run = latest_run_dir("conveyor_monitoring")

    cam1_payload = analyze_box_inspection(cam1_run)
    cam2_payload = analyze_conveyor(cam2_run)
    combined_payload = {
        "format": "openclaw_live_review_v1",
        "cam1_box_inspection": cam1_payload,
        "cam2_conveyor_monitoring": cam2_payload,
    }

    write_json(ROOT / "cam1_box_inspection_output.json", cam1_payload)
    write_json(ROOT / "cam2_conveyor_monitoring_output.json", cam2_payload)
    write_json(ROOT / "combined_live_review_output.json", combined_payload)

    print("Wrote:")
    print(ROOT / "cam1_box_inspection_output.json")
    print(ROOT / "cam2_conveyor_monitoring_output.json")
    print(ROOT / "combined_live_review_output.json")


if __name__ == "__main__":
    main()
