from __future__ import annotations

import json
import shutil
import subprocess
import threading
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "openclaw_config.json"
OUTPUT_ROOT = ROOT / "output" / "openclaw_jobs"
STATE_PATH = OUTPUT_ROOT / "service_state.json"
LOCK = threading.Lock()
RUNNER: threading.Thread | None = None


def load_config() -> dict[str, Any]:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def ensure_dirs() -> None:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)


def default_state() -> dict[str, Any]:
    config = load_config()
    return {
        "service": "ready",
        "config": config,
        "active_job": None,
        "last_job": None,
        "local_inputs": describe_local_inputs(config),
        "updated_at": iso_now(),
    }


def load_state() -> dict[str, Any]:
    ensure_dirs()
    if not STATE_PATH.exists():
        state = default_state()
        save_state(state)
        return state
    return json.loads(STATE_PATH.read_text(encoding="utf-8"))


def save_state(state: dict[str, Any]) -> None:
    state["updated_at"] = iso_now()
    ensure_dirs()
    STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")


def iso_now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def describe_local_inputs(config: dict[str, Any]) -> list[dict[str, Any]]:
    local_dir = Path(config["local_input_dir"])
    items = []
    for name in config.get("input_files", []):
        path = local_dir / name
        items.append(
            {
                "name": name,
                "path": str(path),
                "exists": path.exists(),
                "size_bytes": path.stat().st_size if path.exists() else 0,
            }
        )
    return items


def append_log(job_dir: Path, message: str) -> None:
    log_path = job_dir / "logs" / "openclaw.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(f"[{iso_now()}] {message}\n")


def update_job_state(job_dir: Path, payload: dict[str, Any]) -> None:
    path = job_dir / "job_state.json"
    existing = {}
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
    existing.update(payload)
    existing["updated_at"] = iso_now()
    path.write_text(json.dumps(existing, indent=2), encoding="utf-8")


def build_ssh_base(config: dict[str, Any]) -> list[str]:
    command = ["ssh", "-p", str(config["port"])]
    identity = str(config.get("identity_file", "")).strip()
    if identity:
        command.extend(["-i", identity])
    command.append(f'{config["user"]}@{config["host"]}')
    return command


def build_scp_base(config: dict[str, Any]) -> list[str]:
    command = ["scp", "-P", str(config["port"])]
    identity = str(config.get("identity_file", "")).strip()
    if identity:
        command.extend(["-i", identity])
    return command


def run_command(command: list[str], job_dir: Path, label: str) -> subprocess.CompletedProcess[str]:
    append_log(job_dir, f"$ {' '.join(command)}")
    result = subprocess.run(command, capture_output=True, text=True)
    if result.stdout.strip():
        append_log(job_dir, result.stdout.strip())
    if result.stderr.strip():
        append_log(job_dir, result.stderr.strip())
    if result.returncode != 0:
        raise RuntimeError(f"{label} failed with exit code {result.returncode}")
    return result


def create_request_payload(job_id: str, config: dict[str, Any], job_dir: Path) -> dict[str, Any]:
    return {
        "job_id": job_id,
        "created_at": iso_now(),
        "input_files": config["input_files"],
        "result_files": config["result_files"],
        "instructions": {
            "goal": "Review the uploaded cam1 and cam2 JSON feeds and produce an operational summary plus per-feed findings.",
            "cam1_focus": "Summarize box condition trends, handling risk, repeated damage patterns, and notable content classes.",
            "cam2_focus": "Summarize conveyor flow trends, repeated alerts, throughput observations, and operational risk.",
            "deliverables": config["result_files"],
        },
        "local_job_dir": str(job_dir),
    }


def collect_results(job_dir: Path, config: dict[str, Any]) -> dict[str, Any]:
    output_dir = job_dir / "output"
    files = []
    preview = {}
    for name in config.get("result_files", []):
        path = output_dir / name
        entry = {
            "name": name,
            "path": str(path),
            "exists": path.exists(),
            "size_bytes": path.stat().st_size if path.exists() else 0,
        }
        files.append(entry)
        if path.exists() and path.suffix.lower() in {".json", ".md", ".txt"}:
            preview[name] = path.read_text(encoding="utf-8")[:5000]
    return {"files": files, "preview": preview}


def execute_job(job_id: str) -> None:
    global RUNNER
    config = load_config()
    local_dir = Path(config["local_input_dir"])
    job_dir = OUTPUT_ROOT / job_id
    input_dir = job_dir / "input"
    output_dir = job_dir / "output"
    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    with LOCK:
        state = load_state()
        state["service"] = "running"
        state["active_job"] = {"job_id": job_id, "status": "running", "job_dir": str(job_dir)}
        save_state(state)

    try:
        append_log(job_dir, "Starting OpenClaw transfer job.")
        for name in config["input_files"]:
            source = local_dir / name
            if not source.exists():
                raise FileNotFoundError(f"Missing input file: {source}")
            shutil.copy2(source, input_dir / name)
            append_log(job_dir, f"Copied local input: {source.name}")

        request_payload = create_request_payload(job_id, config, job_dir)
        request_file = job_dir / "input" / "openclaw_request.json"
        request_file.write_text(json.dumps(request_payload, indent=2), encoding="utf-8")

        remote_job_dir = f"{config['remote_base_dir'].rstrip('/')}/{job_id}"
        remote_input_dir = f"{remote_job_dir}/input"
        remote_output_dir = f"{remote_job_dir}/output"
        remote_request_file = f"{remote_input_dir}/openclaw_request.json"

        update_job_state(
            job_dir,
            {
                "job_id": job_id,
                "status": "running",
                "remote_job_dir": remote_job_dir,
                "remote_input_dir": remote_input_dir,
                "remote_output_dir": remote_output_dir,
                "remote_request_file": remote_request_file,
            },
        )

        ssh_base = build_ssh_base(config)
        scp_base = build_scp_base(config)

        run_command(
            ssh_base + [f"mkdir -p '{remote_input_dir}' '{remote_output_dir}'"],
            job_dir,
            "remote directory setup",
        )

        local_uploads = [str(path) for path in sorted(input_dir.glob("*.json"))]
        run_command(
            scp_base + local_uploads + [f"{config['user']}@{config['host']}:{remote_input_dir}/"],
            job_dir,
            "upload",
        )

        command_template = config["remote_agent_command"]
        remote_command = command_template.format(
            remote_base_dir=config["remote_base_dir"],
            remote_job_dir=remote_job_dir,
            remote_input_dir=remote_input_dir,
            remote_output_dir=remote_output_dir,
            remote_request_file=remote_request_file,
            cam1_file=f"{remote_input_dir}/cam1_box_inspection_output.json",
            cam2_file=f"{remote_input_dir}/cam2_conveyor_monitoring_output.json",
            combined_file=f"{remote_input_dir}/combined_live_review_output.json",
        )
        append_log(job_dir, f"Remote command: {remote_command}")
        run_command(ssh_base + [remote_command], job_dir, "remote analysis")

        run_command(
            scp_base + ["-r", f"{config['user']}@{config['host']}:{remote_output_dir}/.", str(output_dir)],
            job_dir,
            "download",
        )

        results = collect_results(job_dir, config)
        update_job_state(job_dir, {"status": "completed", "results": results})

        with LOCK:
            state = load_state()
            state["service"] = "ready"
            state["active_job"] = None
            state["last_job"] = {"job_id": job_id, "status": "completed", "job_dir": str(job_dir), "results": results}
            state["local_inputs"] = describe_local_inputs(config)
            save_state(state)
    except Exception as exc:  # noqa: BLE001
        append_log(job_dir, f"ERROR: {exc}")
        update_job_state(job_dir, {"status": "failed", "error": str(exc), "results": collect_results(job_dir, config)})
        with LOCK:
            state = load_state()
            state["service"] = "error"
            state["active_job"] = None
            state["last_job"] = {
                "job_id": job_id,
                "status": "failed",
                "job_dir": str(job_dir),
                "error": str(exc),
                "results": collect_results(job_dir, config),
            }
            state["local_inputs"] = describe_local_inputs(config)
            save_state(state)
    finally:
        RUNNER = None


def start_job() -> dict[str, Any]:
    global RUNNER
    with LOCK:
        state = load_state()
        if RUNNER and RUNNER.is_alive():
            raise RuntimeError("An OpenClaw job is already running.")
        job_id = datetime.now().strftime("job_%Y%m%d_%H%M%S")
        job_dir = OUTPUT_ROOT / job_id
        (job_dir / "input").mkdir(parents=True, exist_ok=True)
        (job_dir / "output").mkdir(parents=True, exist_ok=True)
        (job_dir / "logs").mkdir(parents=True, exist_ok=True)
        update_job_state(job_dir, {"job_id": job_id, "status": "queued"})
        state["service"] = "queued"
        state["active_job"] = {"job_id": job_id, "status": "queued", "job_dir": str(job_dir)}
        state["local_inputs"] = describe_local_inputs(load_config())
        save_state(state)
        RUNNER = threading.Thread(target=execute_job, args=(job_id,), daemon=True)
        RUNNER.start()
        return {"job_id": job_id, "job_dir": str(job_dir)}


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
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
        if self.path == "/api/openclaw/status":
            with LOCK:
                state = load_state()
            self._send_json(state)
            return
        self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        if self.path == "/api/openclaw/run":
            try:
                payload = start_job()
                self._send_json({"ok": True, **payload}, HTTPStatus.ACCEPTED)
            except Exception as exc:  # noqa: BLE001
                self._send_json({"ok": False, "error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return
        self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

    def log_message(self, _format: str, *_args: Any) -> None:
        return


def main() -> None:
    ensure_dirs()
    if not STATE_PATH.exists():
        save_state(default_state())
    config = load_config()
    host = config.get("backend_host", "127.0.0.1")
    port = int(config.get("backend_port", 8787))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"OpenClaw service listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
