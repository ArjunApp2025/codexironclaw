from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import cv2


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def read_uploaded_video(uploaded_file: Any, run_dir: Path) -> Path:
    video_path = run_dir / uploaded_file.name
    video_path.write_bytes(uploaded_file.getbuffer())
    return video_path


def load_video_from_path(path_text: str) -> Path:
    video_path = Path(path_text).expanduser().resolve()
    if not video_path.exists():
        raise FileNotFoundError(f"Video path does not exist: {video_path}")
    return video_path


def frame_filename(second_mark: float, frame_index: int) -> str:
    return f"frame_{frame_index:04d}_{int(second_mark):05d}s.jpg"


def extract_frames_one_per_second(video_path: Path, frames_dir: Path) -> list[dict[str, Any]]:
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise RuntimeError(f"Unable to open video: {video_path}")

    fps = capture.get(cv2.CAP_PROP_FPS) or 0.0
    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration = frame_count / fps if fps > 0 else 0
    timestamps = list(range(0, max(1, math.ceil(duration))))
    if not timestamps:
        timestamps = [0]

    extracted: list[dict[str, Any]] = []
    for frame_index, second_mark in enumerate(timestamps, start=1):
        capture.set(cv2.CAP_PROP_POS_MSEC, max(0, second_mark * 1000))
        ok, frame = capture.read()
        if not ok:
            continue
        frame_path = frames_dir / frame_filename(second_mark, frame_index)
        cv2.imwrite(str(frame_path), frame)
        extracted.append(
            {
                "frame_index": frame_index,
                "second_mark": float(second_mark),
                "frame_path": str(frame_path),
            }
        )

    capture.release()

    if not extracted:
        raise RuntimeError("No frames were extracted from the video.")
    return extracted


def sample_every_nth_frame(frames: list[dict[str, Any]], n: int) -> list[dict[str, Any]]:
    if n <= 1:
        return frames
    sampled = [frame for idx, frame in enumerate(frames, start=1) if idx % n == 0]
    if not sampled and frames:
        sampled = [frames[-1]]
    return sampled


def sample_frames_per_minute(frames: list[dict[str, Any]], frames_per_minute: int) -> list[dict[str, Any]]:
    if not frames:
        return []
    if frames_per_minute >= 60:
        return frames
    if frames_per_minute <= 0:
        return [frames[0]]

    interval_seconds = 60.0 / frames_per_minute
    next_target = 0.0
    sampled: list[dict[str, Any]] = []
    for frame in frames:
        second_mark = float(frame.get("second_mark", 0.0))
        if second_mark + 1e-9 >= next_target:
            sampled.append(frame)
            next_target += interval_seconds

    if not sampled:
        sampled = [frames[0]]
    return sampled
