from __future__ import annotations

import json
import re
import shutil
import threading
import urllib.error
import urllib.request
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


ROOT = Path("/Users/aravindhan.ramak/Developer/FY 2026/Warehouse images")
PIPELINE_ROOT = ROOT / "lmstudio_qwen_analysis"
CONFIG_PATH = PIPELINE_ROOT / "config" / "lmstudio_config.json"
STATE_PATH = PIPELINE_ROOT / "outputs" / "pipeline_state.json"
TEAMS_NOTIFY_URL = "http://127.0.0.1:5001/notify"
LOCK = threading.Lock()
RUNNER: threading.Thread | None = None


def iso_now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def load_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def load_config() -> dict[str, Any]:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def ensure_dirs() -> None:
    (PIPELINE_ROOT / "inputs").mkdir(parents=True, exist_ok=True)
    (PIPELINE_ROOT / "outputs").mkdir(parents=True, exist_ok=True)


def load_state() -> dict[str, Any]:
    ensure_dirs()
    if not STATE_PATH.exists():
        state = default_state()
        save_state(state)
        return state
    return json.loads(STATE_PATH.read_text(encoding="utf-8"))


def save_state(state: dict[str, Any]) -> None:
    state["updated_at"] = iso_now()
    STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")


def safe_json_loads(text: str) -> dict[str, Any]:
    try:
        value = json.loads(text)
        return value if isinstance(value, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def prompt_bundle() -> dict[str, str]:
    return {
        "soul": load_text(PIPELINE_ROOT / "SOUL.md"),
        "prompt": load_text(PIPELINE_ROOT / "prompts" / "supply_chain_triage_agent.md"),
        "input_schema": load_text(PIPELINE_ROOT / "INPUT_SCHEMA.md"),
        "output_schema": load_text(PIPELINE_ROOT / "OUTPUT_SCHEMA.md"),
        "examples": load_text(PIPELINE_ROOT / "examples" / "supply_chain_triage_examples.json"),
    }


def describe_sources(config: dict[str, Any]) -> list[dict[str, Any]]:
    items = []
    for source in config.get("source_files", []):
        path = Path(source)
        items.append(
            {
                "name": path.name,
                "path": str(path),
                "exists": path.exists(),
                "size_bytes": path.stat().st_size if path.exists() else 0,
            }
        )
    return items


def describe_outputs(config: dict[str, Any]) -> list[dict[str, Any]]:
    output_dir = Path(config["output_dir"])
    items = []
    for name in config.get("output_files", []):
        path = output_dir / name
        items.append(
            {
                "name": name,
                "path": str(path),
                "exists": path.exists(),
                "size_bytes": path.stat().st_size if path.exists() else 0,
            }
        )
    return items


def prompt_ready() -> bool:
    bundle = prompt_bundle()
    return all(bundle.values())


def default_state() -> dict[str, Any]:
    config = load_config()
    return {
        "service": "ready",
        "model": config["model"],
        "endpoint": config["base_url"],
        "prompt_ready": prompt_ready(),
        "active_job": None,
        "last_job": None,
        "sources": describe_sources(config),
        "outputs": describe_outputs(config),
        "updated_at": iso_now(),
    }


def call_lmstudio(config: dict[str, Any], title: str, content: str) -> str:
    bundle = prompt_bundle()
    trimmed_content = content[:8000]
    system_prompt = "\n\n".join(
        [
            bundle["soul"],
            bundle["prompt"],
            "You are analyzing JSON exported from warehouse monitoring workflows.",
            "Return concise operational analysis grounded only in the provided JSON.",
            "You must return all required fields.",
            "Return exactly one plain JSON object and nothing else.",
        ]
    )
    user_prompt = "\n\n".join(
        [
            f"File: {title}",
            "Analyze this JSON and return exactly one JSON object.",
            "Required fields: issue_id, human_intervention_needed, reason, severity, confidence, recommended_next_action.",
            "Use human_intervention_needed as needed or not_needed.",
            "If this file is a monitoring export rather than a single issue record, treat the file itself as the issue context.",
            "Do not use markdown fences.",
            "Do not omit severity, confidence, or recommended_next_action.",
            "Confidence must be a number from 0.0 to 1.0.",
            "Severity must be one of: critical, high, medium, low.",
            "JSON:",
            trimmed_content,
        ]
    )
    payload = {
        "model": config["model"],
        "temperature": config.get("temperature", 0.1),
        "max_tokens": config.get("max_tokens", 1200),
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    request = urllib.request.Request(
        f"{config['base_url'].rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"LM Studio HTTP {exc.code}: {details}") from exc
    return result["choices"][0]["message"]["content"]


def call_combined_lmstudio(config: dict[str, Any], json_1: str, json_2: str) -> str:
    bundle = prompt_bundle()
    system_prompt = "\n\n".join(
        [
            bundle["prompt"],
            "Return exactly one plain JSON object and nothing else.",
            "Do not use markdown fences.",
            "You must return every required top-level key and every nested key.",
            "Do not omit empty arrays or nested objects.",
            "If uncertain, still fill each field conservatively using the provided JSON evidence.",
        ]
    )
    user_prompt = "\n\n".join(
        [
            "IMPORTANT: Return a single JSON object with these exact keys:",
            "summary, overall_state, supervisor_action_needed, severity, primary_issue, reason, supervisor_actions, evidence_summary, decision",
            "The evidence_summary object must contain exactly: json_1_summary, json_2_summary, cross_json_pattern, localized_or_systemic",
            "The decision object must contain exactly: recommended_supervisor_response, recommended_timing, confidence",
            "Input JSON 1:",
            json_1[:7000],
            "Input JSON 2:",
            json_2[:7000],
        ]
    )
    payload = {
        "model": config["model"],
        "temperature": config.get("temperature", 0.1),
        "max_tokens": config.get("max_tokens", 1200),
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    request = urllib.request.Request(
        f"{config['base_url'].rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"LM Studio HTTP {exc.code}: {details}") from exc
    return result["choices"][0]["message"]["content"]


def parse_model_json(raw_text: str, fallback_issue_id: str) -> dict[str, Any]:
    text = raw_text.strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        text = match.group(0)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            intervention = parsed.get("human_intervention_needed", "needed")
            if isinstance(intervention, bool):
                intervention = "needed" if intervention else "not_needed"
            intervention = str(intervention).lower().strip()
            if intervention not in {"needed", "not_needed"}:
                intervention = "needed"
            return {
                "issue_id": parsed.get("issue_id", fallback_issue_id),
                "human_intervention_needed": intervention,
                "reason": parsed.get("reason", "No reason returned."),
                "severity": parsed.get("severity", "medium"),
                "confidence": float(parsed.get("confidence", 0.5)),
                "recommended_next_action": parsed.get("recommended_next_action", "Review analysis output."),
                "raw_response": raw_text,
            }
    except Exception:  # noqa: BLE001
        pass

    return {
        "issue_id": fallback_issue_id,
        "human_intervention_needed": "needed",
        "reason": "Model response was not valid JSON. Manual review required.",
        "severity": "high",
        "confidence": 0.2,
        "recommended_next_action": "Review the raw response and retry.",
        "raw_response": raw_text,
    }


def summarize_cam1(cam1: dict[str, Any]) -> dict[str, Any]:
    frames = cam1.get("frames") or []
    if not frames:
        return {
            "summary": "No box inspection frames were available.",
            "bad_count": 0,
            "manual_count": 0,
            "fragile_count": 0,
            "issue_labels": [],
        }

    bad_count = 0
    manual_count = 0
    fragile_count = 0
    content_labels: list[str] = []
    for frame in frames:
        analysis = frame.get("structured_analysis") or {}
        condition = str(analysis.get("Condition", "")).strip().lower()
        content = str(analysis.get("Content Inside", "")).strip()
        handling = str(analysis.get("Handling", "")).strip().lower()
        if condition == "bad":
            bad_count += 1
        if condition == "manual check":
            manual_count += 1
        if "fragile" in content.lower() or "fragile" in handling:
            fragile_count += 1
        if content:
            content_labels.append(content)

    top_labels = ", ".join(sorted(set(content_labels[:6] or content_labels))[:3]) if content_labels else "unspecified contents"
    summary = (
        f"Box inspection reviewed {len(frames)} sampled frames with {bad_count} bad boxes, "
        f"{manual_count} manual-check cases, and {fragile_count} fragile-handling references. "
        f"Observed contents include {top_labels}."
    )
    issues = []
    if bad_count:
        issues.append("damaged boxes detected")
    if manual_count:
        issues.append("multiple manual checks required")
    if fragile_count:
        issues.append("fragile handling present")
    return {
        "summary": summary,
        "bad_count": bad_count,
        "manual_count": manual_count,
        "fragile_count": fragile_count,
        "issue_labels": issues,
    }


def summarize_cam2(cam2: dict[str, Any]) -> dict[str, Any]:
    frames = cam2.get("frames") or []
    if not frames:
        return {
            "summary": "No conveyor monitoring frames were available.",
            "alert_frames": 0,
            "slow_frames": 0,
            "abnormal_states": [],
        }

    alert_frames = 0
    slow_frames = 0
    states: list[str] = []
    for frame in frames:
        analysis = frame.get("structured_analysis") or {}
        alert = str(analysis.get("Alert", "None")).strip().lower()
        speed = str(analysis.get("Speed", "")).strip().lower()
        state = str(analysis.get("Flow State", "")).strip()
        if alert and alert != "none":
            alert_frames += 1
        if speed == "slow":
            slow_frames += 1
        if state:
            states.append(state)

    dominant_states = ", ".join(sorted(set(states))[:3]) if states else "unspecified flow"
    summary = (
        f"Conveyor monitoring reviewed {len(frames)} sampled frames with {alert_frames} alert frames "
        f"and {slow_frames} slow-speed frames. Dominant flow states observed: {dominant_states}."
    )
    return {
        "summary": summary,
        "alert_frames": alert_frames,
        "slow_frames": slow_frames,
        "abnormal_states": sorted(set(states)),
    }


def build_fallback_combined_decision(cam1: dict[str, Any], cam2: dict[str, Any], raw_text: str) -> dict[str, Any]:
    cam1_summary = summarize_cam1(cam1)
    cam2_summary = summarize_cam2(cam2)
    bad_count = cam1_summary["bad_count"]
    manual_count = cam1_summary["manual_count"]
    fragile_count = cam1_summary["fragile_count"]
    alert_frames = cam2_summary["alert_frames"]
    slow_frames = cam2_summary["slow_frames"]

    supervisor_action_needed = any([bad_count, manual_count >= 2, alert_frames >= 2, slow_frames >= 2])
    severity = "normal"
    overall_state = "stable"
    primary_issue = "no significant issue"
    timing = "monitor_only"
    response = "Continue monitoring operations."
    actions = ["Continue monitoring dashboard trends"]
    reason = "Both feeds appear operational with no sustained risk pattern."
    cross_pattern = "No persistent cross-feed disruption pattern is evident."
    localized = "unclear"

    if supervisor_action_needed:
        severity = "watch"
        overall_state = "mildly_unstable"
        timing = "soon"
        response = "Review the affected feed and confirm conditions remain controlled."
        actions = ["Review both camera summaries", "Verify upstream feed consistency", "Confirm damaged or flagged boxes are inspected"]
        reason = "Repeated slow-flow or inspection exceptions are present across the sampled outputs."
        primary_issue = "mixed signals"
        cross_pattern = "Conveyor flow warnings and box inspection exceptions appear together, indicating a recurring but not yet critical operational issue."
        localized = "systemic" if alert_frames >= 2 and (bad_count or manual_count) else "localized"

    if alert_frames >= 3 or slow_frames >= 3:
        primary_issue = "slow flow"
        reason = "Conveyor monitoring shows repeated slow or alert conditions across sampled frames."
        actions = ["Check upstream feed rate", "Inspect conveyor pacing", "Monitor downstream accumulation"]

    if bad_count >= 2:
        primary_issue = "mixed signals" if primary_issue == "slow flow" else "feed inconsistency"
        reason = "Box inspection includes damaged or manual-check cases that need operator confirmation."
        actions = ["Inspect flagged boxes", "Confirm handling instructions are followed", "Review packaging quality checks"]

    if alert_frames >= 4 or bad_count >= 3:
        severity = "action_needed"
        overall_state = "unstable"
        timing = "soon"
        response = "Supervisor should review both conveyor behavior and flagged box conditions."

    return {
        "summary": "Warehouse monitoring indicates minor instability requiring review." if supervisor_action_needed else "Warehouse monitoring appears stable with no immediate supervisor action required.",
        "overall_state": overall_state,
        "supervisor_action_needed": supervisor_action_needed,
        "severity": severity,
        "primary_issue": primary_issue,
        "reason": reason,
        "supervisor_actions": actions,
        "evidence_summary": {
            "json_1_summary": cam1_summary["summary"],
            "json_2_summary": cam2_summary["summary"],
            "cross_json_pattern": cross_pattern,
            "localized_or_systemic": localized,
        },
        "decision": {
            "recommended_supervisor_response": response,
            "recommended_timing": timing,
            "confidence": 0.66,
        },
        "raw_response": raw_text,
    }


def merge_decision_with_fallback(parsed: dict[str, Any], fallback: dict[str, Any], raw_text: str) -> dict[str, Any]:
    evidence = parsed.get("evidence_summary") if isinstance(parsed.get("evidence_summary"), dict) else {}
    decision = parsed.get("decision") if isinstance(parsed.get("decision"), dict) else {}
    merged_evidence = {
        "json_1_summary": evidence.get("json_1_summary") or evidence.get("json1_summary") or fallback["evidence_summary"]["json_1_summary"],
        "json_2_summary": evidence.get("json_2_summary") or evidence.get("json2_summary") or fallback["evidence_summary"]["json_2_summary"],
        "cross_json_pattern": evidence.get("cross_json_pattern") or evidence.get("cross_pattern") or fallback["evidence_summary"]["cross_json_pattern"],
        "localized_or_systemic": evidence.get("localized_or_systemic") or evidence.get("scope") or fallback["evidence_summary"]["localized_or_systemic"],
    }
    merged_decision = {
        "recommended_supervisor_response": decision.get("recommended_supervisor_response") or decision.get("response") or fallback["decision"]["recommended_supervisor_response"],
        "recommended_timing": decision.get("recommended_timing") or decision.get("timing") or fallback["decision"]["recommended_timing"],
        "confidence": decision.get("confidence", fallback["decision"]["confidence"]),
    }
    return {
        "summary": parsed.get("summary") or fallback["summary"],
        "overall_state": parsed.get("overall_state") or fallback["overall_state"],
        "supervisor_action_needed": parsed.get("supervisor_action_needed", fallback["supervisor_action_needed"]),
        "severity": parsed.get("severity") or fallback["severity"],
        "primary_issue": parsed.get("primary_issue") or fallback["primary_issue"],
        "reason": parsed.get("reason") if parsed.get("reason") and parsed.get("reason") != "No reason returned." else fallback["reason"],
        "supervisor_actions": parsed.get("supervisor_actions") or fallback["supervisor_actions"],
        "evidence_summary": merged_evidence,
        "decision": merged_decision,
        "raw_response": raw_text,
    }


def parse_combined_decision(raw_text: str, cam1: dict[str, Any], cam2: dict[str, Any]) -> dict[str, Any]:
    fallback = build_fallback_combined_decision(cam1, cam2, raw_text)
    text = raw_text.strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        text = match.group(0)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return merge_decision_with_fallback(parsed, fallback, raw_text)
    except Exception:  # noqa: BLE001
        pass
    return fallback


def build_notification_message(decision: dict[str, Any]) -> str:
    actions = decision.get("supervisor_actions") or []
    actions_text = "\n".join(f"- {item}" for item in actions[:3]) if actions else "- Review dashboard"
    return "\n".join(
        [
            "Warehouse Supervisor Alert",
            f"State: {decision.get('overall_state', 'unknown')}",
            f"Severity: {decision.get('severity', 'unknown')}",
            f"Supervisor Action Needed: {decision.get('supervisor_action_needed', True)}",
            f"Primary Issue: {decision.get('primary_issue', 'unknown')}",
            f"Summary: {decision.get('summary', '')}",
            f"Reason: {decision.get('reason', '')}",
            "Recommended Actions:",
            actions_text,
            f"Timing: {decision.get('decision', {}).get('recommended_timing', 'soon')}",
            f"Confidence: {decision.get('decision', {}).get('confidence', '')}",
        ]
    )


def send_teams_notification(decision: dict[str, Any]) -> dict[str, Any]:
    message = build_notification_message(decision)
    payload = {"message": message}
    request = urllib.request.Request(
        TEAMS_NOTIFY_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            body = response.read().decode("utf-8")
            parsed = json.loads(body) if body else {}
            return {"ok": True, "status_code": response.status, "response": parsed}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


def build_combined_text(analyses: list[dict[str, Any]]) -> str:
    lines = []
    for item in analyses:
        lines.append(f"Issue ID: {item['issue_id']}")
        lines.append(f"Human Action Needed: {item['human_intervention_needed']}")
        lines.append(f"Severity: {item['severity']}")
        lines.append(f"Reason: {item['reason']}")
        lines.append(f"Recommended Next Action: {item['recommended_next_action']}")
        lines.append("")
    return "\n".join(lines).strip()


def stage_inputs(config: dict[str, Any]) -> list[Path]:
    input_dir = Path(config["input_dir"])
    staged = []
    for source in config.get("source_files", []):
        source_path = Path(source)
        if source_path.exists():
            target = input_dir / source_path.name
            shutil.copy2(source_path, target)
            staged.append(target)
    return staged


def write_outputs(config: dict[str, Any], combined_decision: dict[str, Any], notification: dict[str, Any]) -> dict[str, Any]:
    output_dir = Path(config["output_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)

    summary = {
        "generated_at": iso_now(),
        "model": config["model"],
        "endpoint": config["base_url"],
        "files_processed": [Path(path).name for path in config.get("source_files", [])],
        "status": "completed",
        "combined_decision": combined_decision,
        "teams_notification": notification,
    }
    (output_dir / "openclaw_cosmos_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (output_dir / "openclaw_supervisor_decision.json").write_text(json.dumps(combined_decision, indent=2), encoding="utf-8")

    preview = {}
    for item in describe_outputs(config):
        path = Path(item["path"])
        if path.exists() and path.suffix.lower() in {".json", ".md", ".txt"}:
            preview[item["name"]] = path.read_text(encoding="utf-8")[:5000]
    return {
        "files": describe_outputs(config),
        "preview": preview,
        "combined_decision": combined_decision,
        "combined_text": json.dumps(combined_decision, indent=2),
        "teams_notification": notification,
    }


def run_job(job_id: str) -> None:
    global RUNNER
    config = load_config()
    try:
        with LOCK:
            state = load_state()
            state["service"] = "running"
            state["active_job"] = {"job_id": job_id, "status": "running"}
            save_state(state)

        staged = stage_inputs(config)
        if len(staged) < 2:
            raise RuntimeError("Need two JSON source files for consolidated analysis.")
        cam1_data = safe_json_loads(staged[0].read_text(encoding="utf-8"))
        cam2_data = safe_json_loads(staged[1].read_text(encoding="utf-8"))
        raw_result = call_combined_lmstudio(
            config,
            json.dumps(cam1_data, indent=2),
            json.dumps(cam2_data, indent=2),
        )
        combined_decision = parse_combined_decision(raw_result, cam1_data, cam2_data)
        notification = send_teams_notification(combined_decision)
        results = write_outputs(config, combined_decision, notification)

        with LOCK:
            state = load_state()
            state["service"] = "ready"
            state["active_job"] = None
            state["last_job"] = {"job_id": job_id, "status": "completed", "results": results}
            state["sources"] = describe_sources(config)
            state["outputs"] = describe_outputs(config)
            save_state(state)
    except Exception as exc:  # noqa: BLE001
        with LOCK:
            state = load_state()
            state["service"] = "error"
            state["active_job"] = None
            state["last_job"] = {"job_id": job_id, "status": "failed", "error": str(exc)}
            state["sources"] = describe_sources(config)
            state["outputs"] = describe_outputs(config)
            save_state(state)
    finally:
        RUNNER = None


def start_run() -> dict[str, Any]:
    global RUNNER
    with LOCK:
        if RUNNER and RUNNER.is_alive():
            raise RuntimeError("LM Studio analysis is already running.")
        job_id = datetime.now().strftime("lm_job_%Y%m%d_%H%M%S")
        RUNNER = threading.Thread(target=run_job, args=(job_id,), daemon=True)
        RUNNER.start()
        return {"job_id": job_id}


class Handler(BaseHTTPRequestHandler):
    def _send(self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/api/lmstudio/status":
            with LOCK:
                state = load_state()
            self._send(state)
            return
        self._send({"error": "Not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        if self.path == "/api/lmstudio/run":
            try:
                result = start_run()
                self._send({"ok": True, **result}, HTTPStatus.ACCEPTED)
            except Exception as exc:  # noqa: BLE001
                self._send({"ok": False, "error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return
        self._send({"error": "Not found"}, HTTPStatus.NOT_FOUND)

    def log_message(self, _format: str, *_args: Any) -> None:
        return


def main() -> None:
    ensure_dirs()
    if not STATE_PATH.exists():
        save_state(default_state())
    server = ThreadingHTTPServer(("127.0.0.1", 8791), Handler)
    print("LM Studio pipeline service listening on http://127.0.0.1:8791")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
