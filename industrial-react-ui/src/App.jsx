import React, { useEffect, useMemo, useState } from "react";

function useJsonData(path, required = true) {
  const [state, setState] = useState({ data: null, error: "", loading: true });

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const response = await fetch(path);
        if (!response.ok) {
          if (!required && response.status === 404) {
            if (!cancelled) setState({ data: null, error: "", loading: false });
            return;
          }
          throw new Error(`Failed to load ${path}`);
        }
        const text = await response.text();
        const trimmed = text.trim();
        const contentType = response.headers.get("content-type") || "";
        const looksLikeHtml = trimmed.startsWith("<!doctype") || trimmed.startsWith("<html");
        if (!required && (looksLikeHtml || (!contentType.includes("application/json") && !trimmed.startsWith("{")))) {
          if (!cancelled) setState({ data: null, error: "", loading: false });
          return;
        }
        const data = JSON.parse(text);
        if (!cancelled) setState({ data, error: "", loading: false });
      } catch (error) {
        if (!cancelled) {
          setState({ data: null, error: error.message || String(error), loading: false });
        }
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [path, required]);

  return state;
}

function countFiles(frames) {
  return Array.isArray(frames) ? frames.length : 0;
}

function useOpenClawStatus(baseUrl) {
  const [state, setState] = useState({ data: null, error: "", loading: true });

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const response = await fetch(`${baseUrl}/api/openclaw/status`);
        if (!response.ok) {
          throw new Error(`Failed to load OpenClaw status from ${baseUrl}`);
        }
        const data = await response.json();
        if (!cancelled) {
          setState({ data, error: "", loading: false });
        }
      } catch (error) {
        if (!cancelled) {
          setState({ data: null, error: error.message || String(error), loading: false });
        }
      }
    }

    load();
    const id = window.setInterval(load, 3000);
    return () => {
      cancelled = true;
      window.clearInterval(id);
    };
  }, [baseUrl]);

  return state;
}

function useLmStudioStatus(baseUrl) {
  const [state, setState] = useState({ data: null, error: "", loading: true });

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const response = await fetch(`${baseUrl}/api/lmstudio/status`);
        if (!response.ok) {
          throw new Error(`Failed to load LM Studio status from ${baseUrl}`);
        }
        const data = await response.json();
        if (!cancelled) {
          setState({ data, error: "", loading: false });
        }
      } catch (error) {
        if (!cancelled) {
          setState({ data: null, error: error.message || String(error), loading: false });
        }
      }
    }

    load();
    const id = window.setInterval(load, 3000);
    return () => {
      cancelled = true;
      window.clearInterval(id);
    };
  }, [baseUrl]);

  return state;
}

function normalizeFrames(payload) {
  return payload?.frames || [];
}

function resolveFrameSrc(framePath) {
  return `/assets/${framePath.split("/Warehouse images/").pop()}`;
}

function valueClass(label, value) {
  const lowerLabel = String(label || "").toLowerCase();
  const lowerValue = String(value || "").toLowerCase();
  const isNormalLike = [
    "none",
    "normal",
    "normal flow",
    "good",
    "on pace",
    "pick",
    "scan",
    "no action required",
  ].includes(lowerValue);
  const isWarnLike =
    lowerValue.includes("check") ||
    lowerValue.includes("wait") ||
    lowerValue.includes("delay") ||
    lowerValue.includes("review") ||
    lowerValue.includes("slow") ||
    lowerValue.includes("tight") ||
    lowerValue.includes("long") ||
    lowerValue.includes("congestion") ||
    lowerValue.includes("starved") ||
    lowerValue.includes("underfeeding") ||
    lowerValue.includes("system") ||
    lowerValue.includes("replenish");
  if ((lowerLabel === "condition" && lowerValue === "bad") || lowerValue.includes("fragile")) {
    return "value-bad";
  }
  if ((lowerLabel.includes("alert") && !isNormalLike) || (isWarnLike && !isNormalLike)) {
    return "value-warn";
  }
  return "value-normal";
}

function StatCard({ label, value, tone = "neutral" }) {
  return (
    <div className={`stat-card stat-${tone}`}>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
    </div>
  );
}

function ResultPreview({ name, content }) {
  return (
    <div className="panel surface-mid">
      <div className="panel-title">{name}</div>
      <pre className="result-pre">{content || "No preview available."}</pre>
    </div>
  );
}

function PipelineStatusCard({ title, tone = "neutral", children }) {
  return (
    <section className={`panel pipeline-card tone-${tone}`}>
      <div className="panel-title">{title}</div>
      {children}
    </section>
  );
}

function FrameCard({ frame, title, compact = false }) {
  const structured = frame.structured_analysis || {};
  const observation = structured.Observation || structured.Action || "";
  const structuredEntries = Object.entries(structured).filter(([label]) => {
    if (!compact || title !== "FlowWatch Agent") return true;
    return !["Speed", "Action"].includes(label);
  });
  return (
    <section className={`frame-panel ${compact ? "frame-panel-compact" : ""}`}>
      <div className="frame-head">
        <div>
          <div className="panel-kicker">{title}</div>
          {!compact ? <h3>Frame {frame.frame_index}</h3> : null}
        </div>
        {!compact ? <div className="time-chip">{frame.second_mark}s</div> : null}
      </div>
      <div className={`triple-grid ${compact ? "triple-grid-compact" : ""}`}>
        <div className="panel surface-dark frame-image-panel">
          <img className={`frame-image ${compact ? "frame-image-compact" : ""}`} src={resolveFrameSrc(frame.frame_path)} alt={`Frame ${frame.frame_index}`} />
        </div>
        <div className="panel surface-mid">
          <div className="panel-title">Agent analysis</div>
          {observation ? <p className="brief-observation">{observation}</p> : null}
          <div className="field-stack">
            {structuredEntries.map(([label, value]) => (
              <div className="field-row" key={label}>
                <span className="field-label">{label}</span>
                <span className={`field-value ${valueClass(label, value)}`}>{value}</span>
              </div>
            ))}
          </div>
        </div>
        <div className="panel surface-accent">
          <div className="panel-title">Cosmos 2 Dense Caption</div>
          <p className="dense-caption">{frame.dense_caption}</p>
        </div>
      </div>
    </section>
  );
}

function FeedView({ payload, title, subtitle }) {
  if (!payload) {
    return (
      <div className="feed-view">
        <section className="hero-strip">
          <div>
            <div className="panel-kicker">{title}</div>
            <h2>{subtitle}</h2>
          </div>
          <div className="hero-stats">
            <StatCard label="Frames" value="0" tone="neutral" />
            <StatCard label="Model" value="Waiting" tone="neutral" />
            <StatCard label="Sampling" value="Not exported" tone="neutral" />
          </div>
        </section>
        <div className="empty-state">
          No picker export is available yet. Run the picker analysis in the Streamlit app first so it creates
          `picker_performance_output.json`, then restart the React dashboard with `./start.sh`.
        </div>
      </div>
    );
  }

  const frames = normalizeFrames(payload);
  const [selectedIndex, setSelectedIndex] = useState(0);
  const selectedFrame = frames[selectedIndex] || null;

  useEffect(() => {
    setSelectedIndex(0);
  }, [payload]);

  return (
    <div className="feed-view">
      <section className="hero-strip">
        <div>
          <div className="panel-kicker">{title}</div>
          <h2>{subtitle}</h2>
        </div>
        <div className="hero-stats">
          <StatCard label="Frames" value={frames.length} tone="neutral" />
          <StatCard label="Model" value={payload?.model || "N/A"} tone="neutral" />
          <StatCard label="Sampling" value={payload?.frame_sampling || "N/A"} tone="neutral" />
        </div>
      </section>

      <section className="timeline-bar">
        {frames.map((frame, index) => (
          <button
            key={`${title}-${frame.frame_index}`}
            className={`timeline-chip ${index === selectedIndex ? "active" : ""}`}
            onClick={() => setSelectedIndex(index)}
          >
            {frame.frame_index}
          </button>
        ))}
      </section>

      {selectedFrame ? <FrameCard frame={selectedFrame} title={title} /> : <div className="empty-state">No frames available.</div>}
    </div>
  );
}

function LiveReview({ combined, picker }) {
  const conveyorFrames = combined?.cam2_conveyor_monitoring?.frames || [];
  const boxFrames = combined?.cam1_box_inspection?.frames || [];
  const pickerFrames = picker?.frames || [];
  const [conveyorIndex, setConveyorIndex] = useState(0);
  const [boxIndex, setBoxIndex] = useState(0);
  const [pickerIndex, setPickerIndex] = useState(0);

  useEffect(() => {
    if (!conveyorFrames.length) return;
    const id = window.setInterval(() => {
      setConveyorIndex((current) => (current + 1) % conveyorFrames.length);
    }, 1800);
    return () => window.clearInterval(id);
  }, [conveyorFrames.length]);

  useEffect(() => {
    if (!boxFrames.length) return;
    const id = window.setInterval(() => {
      setBoxIndex((current) => (current + 1) % boxFrames.length);
    }, 2100);
    return () => window.clearInterval(id);
  }, [boxFrames.length]);

  useEffect(() => {
    if (!pickerFrames.length) return;
    const id = window.setInterval(() => {
      setPickerIndex((current) => (current + 1) % pickerFrames.length);
    }, 1950);
    return () => window.clearInterval(id);
  }, [pickerFrames.length]);

  return (
    <div className="live-review">
      <section className="stacked-section">
        <div className="section-head">
          <div className="panel-kicker">Agent 1</div>
          <h2>FlowWatch Agent</h2>
        </div>
        {conveyorFrames[conveyorIndex] ? (
          <FrameCard frame={conveyorFrames[conveyorIndex]} title="FlowWatch Agent" compact />
        ) : (
          <div className="empty-state">No conveyor monitoring frames available.</div>
        )}
      </section>
      <section className="stacked-section compact-gap">
        <div className="section-head">
          <div className="panel-kicker">Agent 2</div>
          <h2>BoxIQ Agent</h2>
        </div>
        {boxFrames[boxIndex] ? (
          <FrameCard frame={boxFrames[boxIndex]} title="BoxIQ Agent" compact />
        ) : (
          <div className="empty-state">No box inspection frames available.</div>
        )}
      </section>
      <section className="stacked-section compact-gap">
        <div className="section-head">
          <div className="panel-kicker">Agent 3</div>
          <h2>PickerPulse Agent</h2>
        </div>
        {pickerFrames[pickerIndex] ? (
          <FrameCard frame={pickerFrames[pickerIndex]} title="PickerPulse Agent" compact />
        ) : (
          <div className="empty-state">No picker performance frames available.</div>
        )}
      </section>
    </div>
  );
}

function OpenClawPanel({ serviceUrl }) {
  const status = useOpenClawStatus(serviceUrl);
  const [running, setRunning] = useState(false);
  const data = status.data;
  const config = data?.config || {};
  const activeJob = data?.active_job;
  const lastJob = data?.last_job;
  const localInputs = data?.local_inputs || [];
  const previews = lastJob?.results?.preview || {};

  async function startRun() {
    setRunning(true);
    try {
      const response = await fetch(`${serviceUrl}/api/openclaw/run`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) {
        throw new Error(payload.error || "Failed to start OpenClaw job");
      }
    } catch (error) {
      window.alert(String(error.message || error));
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="feed-view">
      <section className="hero-strip">
        <div>
          <div className="panel-kicker">Automation Layer</div>
          <h2>VisionX OpenClaw Relay</h2>
        </div>
        <div className="hero-stats">
          <StatCard label="Backend" value={status.loading ? "Loading" : status.error ? "Offline" : "Online"} tone={status.error ? "warn" : "good"} />
          <StatCard label="Remote Host" value={config.host ? `${config.user}@${config.host}:${config.port}` : "N/A"} tone="neutral" />
          <StatCard label="Service State" value={data?.service || "Unknown"} tone={data?.service === "error" ? "warn" : "good"} />
        </div>
      </section>

      {status.error ? <div className="empty-state error-state">OpenClaw backend is not reachable: {status.error}</div> : null}

      <div className="dual-grid">
        <section className="panel surface-dark">
          <div className="panel-title">Connection And Job Control</div>
          <div className="field-stack">
            <div className="field-row">
              <span className="field-label">Remote Base Dir</span>
              <span className="field-value value-normal">{config.remote_base_dir || "Not configured"}</span>
            </div>
            <div className="field-row">
              <span className="field-label">Local Input Folder</span>
              <span className="field-value value-normal">{config.local_input_dir || "Not configured"}</span>
            </div>
            <div className="field-row">
              <span className="field-label">Remote Agent Command</span>
              <span className="field-value value-normal command-wrap">{config.remote_agent_command || "Not configured"}</span>
            </div>
          </div>
          <div className="button-row">
            <button className="action-button" onClick={startRun} disabled={running || Boolean(activeJob) || Boolean(status.error)}>
              {running ? "Starting..." : activeJob ? "Job Running" : "Push JSON And Run OpenClaw"}
            </button>
          </div>
        </section>

        <section className="panel surface-mid">
          <div className="panel-title">Local Input Files</div>
          <div className="field-stack">
            {localInputs.map((item) => (
              <div className="field-row" key={item.name}>
                <span className="field-label">{item.name}</span>
                <span className={`field-value ${item.exists ? "value-normal" : "value-warn"}`}>
                  {item.exists ? `Ready · ${item.size_bytes} bytes` : "Missing"}
                </span>
              </div>
            ))}
          </div>
        </section>
      </div>

      <div className="dual-grid">
        <section className="panel surface-accent">
          <div className="panel-title">Active Job Status</div>
          {activeJob ? (
            <div className="field-stack">
              <div className="field-row">
                <span className="field-label">Job Id</span>
                <span className="field-value value-normal">{activeJob.job_id}</span>
              </div>
              <div className="field-row">
                <span className="field-label">Status</span>
                <span className="field-value value-warn">{activeJob.status}</span>
              </div>
              <div className="field-row">
                <span className="field-label">Job Dir</span>
                <span className="field-value value-normal command-wrap">{activeJob.job_dir}</span>
              </div>
            </div>
          ) : (
            <div className="empty-state">No active OpenClaw job.</div>
          )}
        </section>

        <section className="panel surface-dark">
          <div className="panel-title">Last Job</div>
          {lastJob ? (
            <div className="field-stack">
              <div className="field-row">
                <span className="field-label">Job Id</span>
                <span className="field-value value-normal">{lastJob.job_id}</span>
              </div>
              <div className="field-row">
                <span className="field-label">Status</span>
                <span className={`field-value ${lastJob.status === "failed" ? "value-bad" : "value-normal"}`}>{lastJob.status}</span>
              </div>
              <div className="field-row">
                <span className="field-label">Job Dir</span>
                <span className="field-value value-normal command-wrap">{lastJob.job_dir}</span>
              </div>
              {lastJob.error ? (
                <div className="field-row">
                  <span className="field-label">Error</span>
                  <span className="field-value value-bad command-wrap">{lastJob.error}</span>
                </div>
              ) : null}
            </div>
          ) : (
            <div className="empty-state">No completed OpenClaw jobs yet.</div>
          )}
        </section>
      </div>

      <section className="panel surface-mid">
        <div className="panel-title">Expected Output Files</div>
        <div className="timeline-bar">
          {(config.result_files || []).map((name) => (
            <div className="timeline-chip active" key={name}>
              {name}
            </div>
          ))}
        </div>
      </section>

      <section className="stacked-section">
        <div className="section-head">
          <div className="panel-kicker">Returned Analysis</div>
          <h2>OpenClaw Outputs</h2>
        </div>
        {Object.keys(previews).length ? (
          <div className="preview-grid">
            {Object.entries(previews).map(([name, content]) => (
              <ResultPreview key={name} name={name} content={content} />
            ))}
          </div>
        ) : (
          <div className="empty-state">Run an OpenClaw job to populate result previews here.</div>
        )}
      </section>
    </div>
  );
}

function statusTone(ok, loading = false) {
  if (loading) return "neutral";
  return ok ? "good" : "warn";
}

function displayOrFallback(value, fallback = "Not returned") {
  if (Array.isArray(value)) {
    return value.length ? value.join(", ") : fallback;
  }
  const text = value === undefined || value === null ? "" : String(value).trim();
  return text ? text : fallback;
}

function LmStudioPipelinePanel({ cam1, cam2, serviceUrl }) {
  const status = useLmStudioStatus(serviceUrl);
  const [running, setRunning] = useState(false);
  const state = status.data;
  const lastJob = state?.last_job;
  const activeJob = state?.active_job;
  const combinedDecision = lastJob?.results?.combined_decision || null;
  const combinedText = lastJob?.results?.combined_text || "";
  const teamsNotification = lastJob?.results?.teams_notification || null;
  const preview = lastJob?.results?.preview || {};
  const nonSummaryPreviewEntries = Object.entries(preview).filter(([name]) => name !== "openclaw_cosmos_summary.json");
  const legacyPreviewText = nonSummaryPreviewEntries.map(([, content]) => content).join("\n\n");
  const cam1Ready = Boolean(cam1.data?.frames?.length);
  const cam2Ready = Boolean(cam2.data?.frames?.length);
  const promptRepoReady = Boolean(state?.prompt_ready);

  const legacyActionMatch = legacyPreviewText.match(/"supervisor_action_needed"\s*:\s*(true|false)/i);
  const combinedAction = combinedDecision
    ? (combinedDecision.supervisor_action_needed ? "needed" : "not_needed")
    : legacyActionMatch
      ? (legacyActionMatch[1].toLowerCase() === "true" ? "needed" : "not_needed")
      : "pending";

  async function startRun() {
    setRunning(true);
    try {
      const response = await fetch(`${serviceUrl}/api/lmstudio/run`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) {
        throw new Error(payload.error || "Failed to start LM Studio analysis");
      }
    } catch (error) {
      window.alert(String(error.message || error));
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="feed-view">
      <section className="hero-strip">
        <div>
          <div className="panel-kicker">Supervisor Decision Layer</div>
          <h2>VisionX JSON Analysis</h2>
        </div>
        <div className="hero-stats">
          <StatCard label="Endpoint" value={state?.endpoint || "http://127.0.0.1:1234/v1"} tone="neutral" />
          <StatCard label="Model" value={state?.model || "cosmos-reason2-2b"} tone="neutral" />
          <StatCard label="Status" value={status.loading ? "Loading" : status.error ? "Offline" : state?.service || "Ready"} tone={status.error ? "warn" : "good"} />
        </div>
      </section>

      {status.error ? <div className="empty-state error-state">LM Studio backend is not reachable: {status.error}</div> : null}

      <section className="lmstudio-simple-grid">
        <div className="pipeline-column">
          <PipelineStatusCard title="Cam Feed 01" tone={statusTone(cam1Ready, cam1.loading)}>
            <div className="pipeline-card-title">Box Inspection Feed</div>
            <div className="file-pill">{cam1Ready ? "cam1_box_inspection_output.json" : "waiting for export"}</div>
          </PipelineStatusCard>

          <PipelineStatusCard title="Cam Feed 02" tone={statusTone(cam2Ready, cam2.loading)}>
            <div className="pipeline-card-title">Conveyor Monitoring Feed</div>
            <div className="file-pill">{cam2Ready ? "cam2_conveyor_monitoring_output.json" : "waiting for export"}</div>
          </PipelineStatusCard>

          <PipelineStatusCard title="Enable Analysis" tone={status.error ? "warn" : "good"}>
            <div className="confidence-line">
              Send the staged JSON files to LM Studio using `cosmos-reason2-2b` and generate final OpenClaw-style triage output.
            </div>
            <div className="button-row">
              <button className="action-button" onClick={startRun} disabled={running || Boolean(activeJob) || Boolean(status.error) || !promptRepoReady}>
                {running ? "Starting..." : activeJob ? "Analysis Running" : "Enable OpenClaw Analysis"}
              </button>
            </div>
          </PipelineStatusCard>
        </div>

        <div className="panel surface-dark analysis-result-box">
          <div className="panel-title">Analysis Output</div>
          <div className="result-status-row">
            <span className="field-label">Human Action</span>
            <span className={`field-value ${combinedAction === "needed" ? "value-bad" : combinedAction === "not_needed" ? "value-normal" : "value-warn"}`}>
              {combinedAction}
            </span>
          </div>
          <div className="result-status-row">
            <span className="field-label">Run Status</span>
            <span className={`field-value ${lastJob?.status === "failed" ? "value-bad" : activeJob ? "value-warn" : "value-normal"}`}>
              {activeJob ? "running" : lastJob?.status || "not_started"}
            </span>
          </div>
          {teamsNotification ? (
            <div className="result-status-row">
              <span className="field-label">Teams Notify</span>
              <span className={`field-value ${teamsNotification.ok ? "value-normal" : "value-bad"}`}>
                {teamsNotification.ok ? "sent" : "failed"}
              </span>
            </div>
          ) : null}
          {lastJob?.error ? <div className="file-pill">{lastJob.error}</div> : null}
          {teamsNotification && !teamsNotification.ok ? <div className="file-pill">{teamsNotification.error}</div> : null}
          <pre className="analysis-textbox">
            {combinedDecision
              ? `Summary: ${displayOrFallback(combinedDecision.summary)}\n\nOverall State: ${displayOrFallback(combinedDecision.overall_state)}\nSupervisor Action Needed: ${displayOrFallback(combinedDecision.supervisor_action_needed)}\nSeverity: ${displayOrFallback(combinedDecision.severity)}\nPrimary Issue: ${displayOrFallback(combinedDecision.primary_issue)}\nReason: ${displayOrFallback(combinedDecision.reason)}\n\nSupervisor Actions:\n- ${displayOrFallback(combinedDecision.supervisor_actions, "No actions returned").replace(/, /g, "\n- ")}\n\nEvidence Summary:\n- JSON 1: ${displayOrFallback(combinedDecision.evidence_summary?.json_1_summary)}\n- JSON 2: ${displayOrFallback(combinedDecision.evidence_summary?.json_2_summary)}\n- Cross-JSON Pattern: ${displayOrFallback(combinedDecision.evidence_summary?.cross_json_pattern)}\n- Localized or Systemic: ${displayOrFallback(combinedDecision.evidence_summary?.localized_or_systemic)}\n\nDecision:\n- Recommended Response: ${displayOrFallback(combinedDecision.decision?.recommended_supervisor_response)}\n- Timing: ${displayOrFallback(combinedDecision.decision?.recommended_timing)}\n- Confidence: ${displayOrFallback(combinedDecision.decision?.confidence)}`
              : combinedText || legacyPreviewText || (lastJob?.status === "completed"
                ? "The run completed, but no structured analysis text was returned. Restart the app backend and rerun the analysis."
                : "No analysis results yet. Click Enable OpenClaw Analysis to generate a result.")}
          </pre>
        </div>
      </section>
    </div>
  );
}

export default function App() {
  const [tab, setTab] = useState("live");
  const cam1 = useJsonData("/data/cam1_box_inspection_output.json");
  const cam2 = useJsonData("/data/cam2_conveyor_monitoring_output.json");
  const combined = useJsonData("/data/combined_live_review_output.json");
  const picker = useJsonData("/data/picker_performance_output.json", false);
  const openClawServiceUrl = "http://127.0.0.1:8787";
  const lmStudioServiceUrl = "http://127.0.0.1:8791";

  const loading = cam1.loading || cam2.loading || combined.loading || picker.loading;
  const error = cam1.error || cam2.error || combined.error || picker.error;

  const tabs = useMemo(
    () => [
      { id: "live", label: "Live Review" },
      { id: "conveyor", label: "Conveyor Monitoring" },
      { id: "box", label: "Box Inspection" },
      { id: "picker", label: "Picker View" },
      { id: "openclaw", label: "OpenClaw Relay" },
      { id: "lmstudio", label: "Decision Analysis" },
    ],
    []
  );

  return (
    <div className="app-shell">
      <aside className="left-rail">
        <div className="brand-block">
          <div className="brand-mark" />
          <div>
            <div className="panel-kicker">HCLTech Vision Platform</div>
            <h1>VisionX for Omni DC</h1>
          </div>
        </div>
        <div className="nav-stack">
          {tabs.map((item) => (
            <button key={item.id} className={`nav-button ${tab === item.id ? "active" : ""}`} onClick={() => setTab(item.id)}>
              {item.label}
            </button>
          ))}
        </div>
        <div className="rail-footer">
          <StatCard label="Cam1 Export" value={cam1.data ? "Loaded" : "Missing"} tone={cam1.data ? "good" : "warn"} />
          <StatCard label="Cam2 Export" value={cam2.data ? "Loaded" : "Missing"} tone={cam2.data ? "good" : "warn"} />
          <StatCard label="Picker Export" value={picker.data ? "Loaded" : "Waiting"} tone={picker.data ? "good" : "neutral"} />
        </div>
      </aside>

      <main className="main-stage">
        <header className="top-bar">
          <div>
            <div className="panel-kicker">Unified Distribution Intelligence</div>
            <h2>Omni Districution Centre</h2>
          </div>
          <div className="status-pill">{loading ? "Loading exports" : error ? "Load error" : "Operational"}</div>
        </header>

        {loading ? <div className="empty-state">Loading exported analysis files...</div> : null}
        {!loading && error ? <div className="empty-state error-state">Failed to load one or more export files: {error}</div> : null}

        {!loading && !error && tab === "live" ? <LiveReview combined={combined.data} picker={picker.data} /> : null}
        {!loading && !error && tab === "conveyor" ? (
          <FeedView payload={cam2.data} title="Cam 2" subtitle="Conveyor Monitoring Feed" />
        ) : null}
        {!loading && !error && tab === "box" ? <FeedView payload={cam1.data} title="Cam 1" subtitle="Box Inspection Feed" /> : null}
        {!loading && !error && tab === "picker" ? <FeedView payload={picker.data} title="Picker Cam" subtitle="Picker Performance Feed" /> : null}
        {tab === "openclaw" ? <OpenClawPanel serviceUrl={openClawServiceUrl} /> : null}
        {tab === "lmstudio" ? <LmStudioPipelinePanel cam1={cam1} cam2={cam2} serviceUrl={lmStudioServiceUrl} /> : null}

        {!loading && !error && !combined.data && !cam1.data && !cam2.data ? (
          <div className="empty-state error-state">No export data was loaded. Check `public/data` files.</div>
        ) : null}
      </main>
    </div>
  );
}
