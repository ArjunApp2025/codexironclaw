from __future__ import annotations

import base64
import csv
import io
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests


@dataclass
class FrameResult:
    frame_index: int
    second_mark: float
    frame_path: str
    fields: list[tuple[str, str]]
    raw_response: str
    dense_caption: str = ""


def image_to_data_url(image_path: Path) -> str:
    encoded = base64.b64encode(image_path.read_bytes()).decode("utf-8")
    return f"data:image/jpeg;base64,{encoded}"


def list_models(base_url: str) -> list[str]:
    response = requests.get(f"{base_url.rstrip('/')}/models", timeout=15)
    response.raise_for_status()
    payload = response.json()
    return [item.get("id", "") for item in payload.get("data", []) if item.get("id")]


def analyze_frame(base_url: str, model_name: str, image_path: Path, system_prompt: str, user_text: str, temperature: float = 0.1) -> str:
    payload = {
        "model": model_name,
        "temperature": temperature,
        "messages": [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_text},
                    {"type": "image_url", "image_url": {"url": image_to_data_url(image_path)}},
                ],
            },
        ],
    }
    response = requests.post(
        f"{base_url.rstrip('/')}/chat/completions",
        headers={"Content-Type": "application/json"},
        data=json.dumps(payload),
        timeout=180,
    )
    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"].strip()


def parse_response(raw_response: str, expected_fields: list[str]) -> dict[str, str]:
    fields = {field.lower(): "" for field in expected_fields}
    for line in raw_response.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        normalized = key.strip().lower()
        if normalized in fields:
            fields[normalized] = value.strip()
    parsed: dict[str, str] = {}
    for field in expected_fields:
        parsed[field] = fields[field.lower()] or "Unknown"
    return parsed


def run_analysis(
    base_url: str,
    model_name: str,
    frames: list[dict[str, Any]],
    progress_bar: Any,
    status_box: Any,
    temperature: float,
    system_prompt: str,
    user_text: str,
    expected_fields: list[str],
    dense_caption_prompt: str = "",
    dense_caption_user_text: str = "",
) -> list[FrameResult]:
    results: list[FrameResult] = []
    total = len(frames)
    for idx, frame in enumerate(frames, start=1):
        frame_path = Path(frame["frame_path"])
        status_box.write(f"Analyzing {frame_path.name} ({idx}/{total})")
        raw_response = analyze_frame(base_url, model_name, frame_path, system_prompt, user_text, temperature=temperature)
        parsed = parse_response(raw_response, expected_fields)
        dense_caption = ""
        if dense_caption_prompt:
            dense_caption = analyze_frame(
                base_url,
                model_name,
                frame_path,
                dense_caption_prompt,
                dense_caption_user_text or "Write a dense operational caption for this conveyor frame.",
                temperature=temperature,
            )
        results.append(
            FrameResult(
                frame_index=frame["frame_index"],
                second_mark=frame["second_mark"],
                frame_path=frame["frame_path"],
                fields=[(field, parsed[field]) for field in expected_fields],
                raw_response=raw_response,
                dense_caption=dense_caption,
            )
        )
        progress_bar.progress(idx / total)
    status_box.write("Analysis complete.")
    return results


def results_to_csv(results: list[FrameResult]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    max_fields = max((len(result.fields) for result in results), default=0)
    dynamic_headers: list[str] = []
    for idx in range(1, max_fields + 1):
        dynamic_headers.extend([f"field_{idx}_label", f"field_{idx}_value"])
    writer.writerow(["frame_index", "second_mark", "frame_path", *dynamic_headers, "raw_response", "dense_caption"])
    for result in results:
        flat_fields: list[str] = []
        for label, value in result.fields:
            flat_fields.extend([label, value])
        while len(flat_fields) < len(dynamic_headers):
            flat_fields.extend(["", ""])
        writer.writerow([result.frame_index, result.second_mark, result.frame_path, *flat_fields, result.raw_response, result.dense_caption])
    return buffer.getvalue().encode("utf-8")
