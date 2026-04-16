# Video Box Inspector

Run the app:

```bash
streamlit run video_box_inspector_app.py
```

What it does:

- Loads a video from upload or local path
- Extracts `1` frame per second
- Sends each frame to LM Studio's OpenAI-compatible API
- Uses the Cosmos inspection prompt for box condition, content category, and handling guidance
- Shows frame previews and lets you download a CSV of results

LM Studio defaults:

- Base URL: `http://127.0.0.1:1234/v1`
- Model: `cosmos-reason2`

Notes:

- The selected LM Studio model must support image input
- Extracted frames and copied videos are stored under `output/video_box_inspector/`
- The app expects strict 3-line output, but it also keeps the raw model response in the CSV
