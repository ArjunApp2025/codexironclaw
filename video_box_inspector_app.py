from __future__ import annotations

import base64
import json
import time
from dataclasses import dataclass
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from analysis import FrameResult, list_models, results_to_csv, run_analysis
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
    PICKER_DENSE_CAPTION_PROMPT,
    PICKER_DENSE_CAPTION_USER_TEXT,
    PICKER_EXPECTED_FIELDS,
    PICKER_PROMPT,
    PICKER_USER_TEXT,
    SYSTEM_PROMPT,
)
from ingestion import (
    ensure_dir,
    extract_frames_one_per_second,
    load_video_from_path,
    read_uploaded_video,
    sample_frames_per_minute,
)


APP_TITLE = "Warehouse Box Inspection"
DEFAULT_BASE_URL = "http://127.0.0.1:1234/v1"
DEFAULT_MODEL = "cosmos-reason2"
OUTPUT_ROOT = Path(__file__).resolve().parent / "output" / "video_box_inspector"
EXPORT_ROOT = Path(__file__).resolve().parent


@dataclass
class ExtractedFrame:
    frame_index: int
    second_mark: float
    frame_path: str


def image_to_data_url(image_path: Path) -> str:
    encoded = base64.b64encode(image_path.read_bytes()).decode("utf-8")
    return f"data:image/jpeg;base64,{encoded}"


def safe_show_image(image_path: str, caption: str) -> None:
    try:
        st.image(image_path, caption=caption, use_container_width=True)
    except TypeError:
        st.image(image_path, caption=caption)


def is_emphasis_red(label: str, value: str) -> bool:
    label_l = label.lower()
    value_l = value.lower()
    if label_l == "condition" and value_l == "bad":
        return True
    if "fragile" in value_l:
        return True
    return False


def render_results(results: list[FrameResult]) -> None:
    rows = []
    for result in results:
        row = {
            "frame_index": result.frame_index,
            "second_mark": result.second_mark,
            "frame_path": result.frame_path,
        }
        for label, value in result.fields:
            row[label.lower().replace(" ", "_")] = value
        rows.append(row)
    st.dataframe(rows, use_container_width=True, hide_index=True)

    st.subheader("All frames with analysis")
    for result in results:
        has_dense_caption = bool(result.dense_caption.strip())
        if has_dense_caption:
            image_col, analysis_col, caption_col = st.columns([1.1, 0.9, 1.1])
        else:
            image_col, analysis_col = st.columns([1.2, 1])
        with image_col:
            safe_show_image(result.frame_path, f"Frame {result.frame_index} at {int(result.second_mark)}s")
        with analysis_col:
            lines = [f"**Frame:** {result.frame_index}", f"**Time:** {int(result.second_mark)}s"]
            for label, value in result.fields:
                if is_emphasis_red(label, value):
                    lines.append(f"**{label}:** :red[{value}]")
                else:
                    lines.append(f"**{label}:** {value}")
            st.markdown("\n\n".join(lines))
            st.code(result.raw_response)
        if has_dense_caption:
            with caption_col:
                st.markdown(f"**Dense Caption**\n\n**Frame:** {result.frame_index}\n\n**Time:** {int(result.second_mark)}s")
                st.write(result.dense_caption)
        st.divider()


def render_extracted_frames(frames: list[ExtractedFrame]) -> None:
    st.subheader("Extracted frames")
    for frame in frames:
        image_col, info_col = st.columns([1.2, 1])
        with image_col:
            safe_show_image(frame.frame_path, f"Frame {frame.frame_index} at {int(frame.second_mark)}s")
        with info_col:
            st.markdown(f"**Frame:** {frame.frame_index}\n\n**Time:** {int(frame.second_mark)}s\n\n**Analysis:** Not run")
            st.warning("LM Studio analysis was skipped for this run. Disable extract-only mode to use the configured prompt.")
        st.divider()


def export_results_json(
    tab_key: str,
    results: list[FrameResult],
    model_name: str,
    video_path: str,
    run_dir: str,
    frame_sampling: str,
) -> Path | None:
    if not results:
        return None

    export_name_map = {
        "box_inspection": "cam1_box_inspection_output.json",
        "conveyor_monitoring": "cam2_conveyor_monitoring_output.json",
        "picker_performance": "picker_performance_output.json",
    }
    feed_name_map = {
        "box_inspection": "cam1_box_inspection",
        "conveyor_monitoring": "cam2_conveyor_monitoring",
        "picker_performance": "picker_performance",
    }
    export_name = export_name_map.get(tab_key)
    if not export_name:
        return None

    payload = {
        "feed_name": feed_name_map.get(tab_key, tab_key),
        "source_video": video_path,
        "model": model_name,
        "run_dir": run_dir,
        "frame_sampling": frame_sampling,
        "frames": [
            {
                "frame_index": result.frame_index,
                "second_mark": result.second_mark,
                "frame_path": result.frame_path,
                "structured_analysis": {label: value for label, value in result.fields},
                "dense_caption": result.dense_caption,
                "raw_response": result.raw_response,
            }
            for result in results
        ],
    }
    export_path = EXPORT_ROOT / export_name
    export_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return export_path


def render_live_review_panel(results: list[FrameResult], interval_ms: int = 1600) -> None:
    if not results:
        st.info("No analyzed frames available yet.")
        return

    payload = [
        {
            "frame_index": result.frame_index,
            "second_mark": int(result.second_mark),
            "image_url": image_to_data_url(Path(result.frame_path)),
            "fields": result.fields,
            "raw_response": result.raw_response,
            "dense_caption": result.dense_caption,
        }
        for result in results
    ]

    components.html(
        f"""
        <div style="font-family:sans-serif;color:#1f2937;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
            <div id="summary" style="font-weight:700;font-size:16px;"></div>
            <div>
              <button onclick="togglePlayback()" style="margin-right:8px;padding:6px 10px;">Play/Pause</button>
              <button onclick="nextFrame()" style="padding:6px 10px;">Next</button>
            </div>
          </div>
          <div style="display:grid;grid-template-columns:1.1fr 0.9fr 1.1fr;gap:16px;align-items:start;">
            <div>
              <img id="frameImage" style="width:100%;border:1px solid #d1d5db;border-radius:10px;" />
              <div id="frameCaption" style="margin-top:8px;color:#6b7280;"></div>
            </div>
            <div style="background:#f8fafc;border:1px solid #e5e7eb;border-radius:10px;padding:14px;">
              <div style="font-weight:700;margin-bottom:10px;">Structured Analysis</div>
              <div id="fieldList" style="line-height:1.6;"></div>
            </div>
            <div style="background:#fffaf0;border:1px solid #f3e8c8;border-radius:10px;padding:14px;">
              <div style="font-weight:700;margin-bottom:10px;">Dense Caption Reasoning</div>
              <div id="denseCaption" style="line-height:1.7;"></div>
            </div>
          </div>
        </div>
        <script>
          const frames = {json.dumps(payload)};
          let index = 0;
          let playing = true;
          let timer = null;
          function renderFrame(i) {{
            const frame = frames[i];
            document.getElementById("summary").innerText = `Frame ${{frame.frame_index}} at ${{frame.second_mark}}s`;
            document.getElementById("frameImage").src = frame.image_url;
            document.getElementById("frameCaption").innerText = `Frame ${{frame.frame_index}} at ${{frame.second_mark}}s`;
            document.getElementById("fieldList").innerHTML = frame.fields.map(([label, value]) => {{
              const labelLower = String(label).toLowerCase();
              const valueLower = String(value).toLowerCase();
              const makeRed = (labelLower === "condition" && valueLower === "bad") || valueLower.includes("fragile");
              const color = makeRed ? "#b91c1c" : "#0f172a";
              const bg = makeRed ? "#fee2e2" : "#e0f2fe";
              return `<div><strong>${{label}}:</strong> <span style="color:${{color}};background:${{bg}};padding:2px 6px;border-radius:6px;">${{value}}</span></div>`;
            }}).join("");
            document.getElementById("denseCaption").textContent = frame.dense_caption || "No dense caption available.";
          }}
          function nextFrame() {{
            index = (index + 1) % frames.length;
            renderFrame(index);
          }}
          function togglePlayback() {{
            playing = !playing;
            if (playing) startPlayback();
            else if (timer) clearInterval(timer);
          }}
          function startPlayback() {{
            if (timer) clearInterval(timer);
            timer = setInterval(() => nextFrame(), {interval_ms});
          }}
          renderFrame(index);
          startPlayback();
        </script>
        """,
        height=760,
    )


def run_workflow_tab(
    tab_key: str,
    heading: str,
    caption: str,
    system_prompt: str,
    user_text: str,
    expected_fields: list[str],
    default_video_path: str = "",
    default_frames_per_minute: int = 60,
    dense_caption_prompt: str = "",
    dense_caption_user_text: str = "",
) -> None:
    st.subheader(heading)
    st.caption(caption)

    with st.sidebar:
        st.header(f"LM Studio: {heading}")
        base_url = st.text_input("Base URL", value=DEFAULT_BASE_URL, key=f"base_url_{tab_key}")
        model_name = st.text_input("Model name", value=DEFAULT_MODEL, key=f"model_{tab_key}")
        temperature = st.slider("Temperature", min_value=0.0, max_value=1.0, value=0.1, step=0.05, key=f"temp_{tab_key}")
        if st.button("Test connection", key=f"test_connection_{tab_key}"):
            try:
                models = list_models(base_url)
                st.success(f"Connected. Models: {', '.join(models[:8]) or 'No models returned'}")
            except Exception as exc:
                st.error(f"Connection failed: {exc}")
        st.header("Prompt")
        st.text_area("Inspection prompt", value=system_prompt, height=420, disabled=True, key=f"prompt_{tab_key}")

    st.subheader("Video input")
    uploaded_video = st.file_uploader("Upload a video", type=["mp4", "mov", "avi", "mkv", "m4v"], key=f"upload_{tab_key}")
    path_text = st.text_input("Or load a local video path", value=default_video_path, key=f"path_{tab_key}")

    col1, col2 = st.columns([1, 1])
    with col1:
        extract_only = st.checkbox("Skip LM Studio analysis (extract frames only)", value=False, key=f"extract_only_{tab_key}")
    with col2:
        keep_run_files = st.checkbox("Keep extracted frames on disk", value=True, key=f"keep_run_{tab_key}")

    frames_per_minute = st.slider(
        "Frames per minute to analyze",
        min_value=1,
        max_value=60,
        value=default_frames_per_minute,
        step=1,
        key=f"frames_per_minute_{tab_key}",
        help="Frames are extracted at 1 FPS. This control sets how many of those extracted frames are sent to LM Studio each minute.",
    )

    if extract_only:
        st.warning("This mode only extracts and displays frames. The model prompt below will not be used until you turn this off.")
    else:
        st.success("LM Studio analysis is enabled for this tab.")

    results_key = f"last_results_{tab_key}"
    frames_key = f"last_frames_{tab_key}"
    run_dir_key = f"last_run_dir_{tab_key}"
    video_path_key = f"last_video_path_{tab_key}"
    if results_key not in st.session_state:
        st.session_state[results_key] = []
    if frames_key not in st.session_state:
        st.session_state[frames_key] = []
    if run_dir_key not in st.session_state:
        st.session_state[run_dir_key] = ""
    if video_path_key not in st.session_state:
        st.session_state[video_path_key] = ""

    if st.button("Extract and analyze", type="primary", key=f"run_button_{tab_key}"):
        try:
            run_id = time.strftime("%Y%m%d_%H%M%S")
            run_dir = ensure_dir(OUTPUT_ROOT / tab_key / run_id)
            frames_dir = ensure_dir(run_dir / "frames")

            if uploaded_video is not None:
                video_path = read_uploaded_video(uploaded_video, run_dir)
            elif path_text.strip():
                source_video = load_video_from_path(path_text.strip())
                video_path = run_dir / source_video.name
                video_path.write_bytes(source_video.read_bytes())
            else:
                raise RuntimeError("Please upload a video or provide a local video path.")

            with st.spinner("Extracting one frame per second..."):
                frames = extract_frames_one_per_second(video_path, frames_dir)
            st.session_state[frames_key] = [ExtractedFrame(frame["frame_index"], frame["second_mark"], frame["frame_path"]) for frame in frames]
            st.session_state[run_dir_key] = str(run_dir)
            st.session_state[video_path_key] = str(video_path)
            st.success(f"Extracted {len(frames)} frame(s) to {frames_dir}")

            if extract_only:
                st.warning("Frames extracted. LM Studio analysis was skipped, so the configured prompt was not used for this run.")
                render_extracted_frames(st.session_state[frames_key])
            else:
                frames_for_analysis = sample_frames_per_minute(frames, frames_per_minute)
                frame_sampling = f"1 fps extraction, analyzed at {frames_per_minute} frame(s) per minute ({len(frames_for_analysis)} of {len(frames)} frames)"
                st.info(frame_sampling)
                progress_bar = st.progress(0.0)
                status_box = st.empty()
                results = run_analysis(
                    base_url,
                    model_name,
                    frames_for_analysis,
                    progress_bar,
                    status_box,
                    temperature,
                    system_prompt,
                    user_text,
                    expected_fields,
                    dense_caption_prompt=dense_caption_prompt,
                    dense_caption_user_text=dense_caption_user_text,
                )
                st.session_state[results_key] = results
                export_path = export_results_json(
                    tab_key=tab_key,
                    results=results,
                    model_name=model_name,
                    video_path=str(video_path),
                    run_dir=str(run_dir),
                    frame_sampling=frame_sampling,
                )
                if export_path:
                    st.success(f"Wrote export JSON: {export_path.name}")
                render_results(results)
                st.download_button(
                    "Download analysis CSV",
                    data=results_to_csv(results),
                    file_name=f"{tab_key}_{run_id}_analysis.csv",
                    mime="text/csv",
                    key=f"download_{tab_key}",
                )

            if not keep_run_files:
                for path in sorted(run_dir.rglob("*"), reverse=True):
                    if path.is_file():
                        path.unlink()
                    elif path.is_dir():
                        path.rmdir()
        except Exception as exc:
            st.error(str(exc))

    if st.session_state[run_dir_key]:
        st.subheader("Last run")
        st.write(st.session_state[run_dir_key])

    if st.session_state[results_key]:
        st.subheader("Previous results")
        render_results(st.session_state[results_key])
    elif st.session_state[frames_key]:
        st.subheader("Previous extracted frames")
        render_extracted_frames(st.session_state[frames_key])


def render_live_review_tab() -> None:
    st.subheader("Live Review")
    st.caption("Review camera feeds together with looping inference panels: conveyor monitoring first, then box inspection, then picker performance.")
    st.markdown(
        """
        <style>
        div[data-testid="stVerticalBlock"] div[data-testid="stMarkdownContainer"] h2 {
            margin-bottom: 0.15rem;
        }
        div[data-testid="stVerticalBlock"] div[data-testid="stCaptionContainer"] {
            margin-bottom: 0.2rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    conveyor_results = st.session_state.get("last_results_conveyor_monitoring", [])
    box_results = st.session_state.get("last_results_box_inspection", [])
    picker_results = st.session_state.get("last_results_picker_performance", [])

    if not conveyor_results and not box_results and not picker_results:
        st.info("Run analysis in `Box Inspection`, `Conveyor Monitoring`, and/or `Picker Performance` first, then come back here for replay.")
        return

    top_interval_ms = st.slider("Conveyor loop interval (ms)", min_value=800, max_value=5000, value=1600, step=100)
    bottom_interval_ms = st.slider("Box inspection loop interval (ms)", min_value=800, max_value=5000, value=1600, step=100)
    picker_interval_ms = st.slider("Picker loop interval (ms)", min_value=800, max_value=5000, value=1800, step=100)

    st.markdown("## Conveyor Monitoring")
    st.caption("Process analyst inference with Cosmos 2 dense captioning.")
    if conveyor_results:
        render_live_review_panel(conveyor_results, interval_ms=top_interval_ms)
    else:
        st.info("No conveyor monitoring results available yet.")

    st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)
    st.markdown("## Box Inspection")
    st.caption("Box inspection inference with Cosmos 2 dense captioning.")
    if box_results:
        render_live_review_panel(box_results, interval_ms=bottom_interval_ms)
    else:
        st.info("No box inspection results available yet.")

    st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)
    st.markdown("## Picker Performance")
    st.caption("Picker task-state inference with Cosmos 2 dense captioning.")
    if picker_results:
        render_live_review_panel(picker_results, interval_ms=picker_interval_ms)
    else:
        st.info("No picker performance results available yet.")


def app() -> None:
    st.set_page_config(page_title=APP_TITLE, layout="wide")
    st.title(APP_TITLE)
    st.caption("Extract 1 frame per second from a video, then analyze each frame with LM Studio.")
    ensure_dir(OUTPUT_ROOT)

    tab1, tab2, tab3, tab4 = st.tabs(["Box Inspection", "Conveyor Monitoring", "Picker Performance", "Live Review"])
    with tab1:
        run_workflow_tab(
            tab_key="box_inspection",
            heading="Warehouse Box Inspection",
            caption="Classify box condition, content category, and handling guidance for each frame.",
            system_prompt=SYSTEM_PROMPT,
            user_text=BOX_USER_TEXT,
            expected_fields=BOX_EXPECTED_FIELDS,
            default_frames_per_minute=60,
            dense_caption_prompt=BOX_DENSE_CAPTION_PROMPT,
            dense_caption_user_text=BOX_DENSE_CAPTION_USER_TEXT,
        )
    with tab2:
        run_workflow_tab(
            tab_key="conveyor_monitoring",
            heading="Conveyor Monitoring",
            caption="Detect conveyor anomalies, assess impact, and suggest a short action for each frame.",
            system_prompt=CONVEYOR_PROMPT,
            user_text=CONVEYOR_USER_TEXT,
            expected_fields=CONVEYOR_EXPECTED_FIELDS,
            default_video_path="",
            default_frames_per_minute=6,
            dense_caption_prompt=DENSE_CAPTION_PROMPT,
            dense_caption_user_text=DENSE_CAPTION_USER_TEXT,
        )
    with tab3:
        run_workflow_tab(
            tab_key="picker_performance",
            heading="Picker Performance",
            caption="Classify the picker's current task state, pacing, and next action for each frame.",
            system_prompt=PICKER_PROMPT,
            user_text=PICKER_USER_TEXT,
            expected_fields=PICKER_EXPECTED_FIELDS,
            default_video_path="",
            default_frames_per_minute=60,
            dense_caption_prompt=PICKER_DENSE_CAPTION_PROMPT,
            dense_caption_user_text=PICKER_DENSE_CAPTION_USER_TEXT,
        )
    with tab4:
        render_live_review_tab()


if __name__ == "__main__":
    app()
