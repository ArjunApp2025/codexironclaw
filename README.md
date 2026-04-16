# Warehouse Monitoring Workspace

This workspace contains:

- a Streamlit video inspection app
- an industrial React dashboard
- LM Studio analysis services
- synthetic warehouse box datasets and outputs

## Main Folders

- `industrial-react-ui/`: React dashboard UI
- `lmstudio_qwen_analysis/`: LM Studio prompt workspace and output files
- `output/`: generated frames, logs, analysis artifacts
- `images_1/`: local video inputs

## Run The Dashboard

From this folder:

```bash
cd "/Users/aravindhan.ramak/Developer/FY 2026/Warehouse images"
./start.sh
```

The launcher will:

- sync local JSON exports into the React app
- sync frame/image assets
- start the OpenClaw local backend
- start the LM Studio pipeline backend
- start the Teams notifier app
- start the React dashboard

Open the exact local URL printed in the terminal.

## LM Studio Requirements

LM Studio should be running locally with:

- base URL: `http://127.0.0.1:1234/v1`
- model: `cosmos-reason2-2b`

## Teams Notifications

The launcher also starts the Teams notifier from:

`/Users/aravindhan.ramak/Developer/CODEX_Apr 2026/teams_notifier`

When LM Studio analysis completes successfully, the backend sends a supervisor summary to that notifier.

## Key Files

- `start.sh`: launch everything locally
- `start.command`: Finder-friendly launcher
- `lmstudio_pipeline_service.py`: LM Studio combined JSON analysis service
- `openclaw_service.py`: older OpenClaw integration service
- `video_box_inspector_app.py`: Streamlit inspection app

## Git Pull Notes

Recommended pull workflow:

```bash
git pull
./start.sh
```

If the dashboard was already running before the pull, restart it after pulling so the local Python services pick up code changes.
