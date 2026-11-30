# FaultLens RAG - Demo script

Target duration: under 3 minutes. No narration needed - the UI tells the story.

## Setup before recording

Services that must be running:

```bash
# terminal 1 - Qdrant and Phoenix
docker compose up -d qdrant phoenix

# terminal 2 - FastAPI (port 8001 if 8000 is busy)
PYTHONPATH=. uv run uvicorn api.server:app --port 8001

# terminal 3 - Streamlit
API_URL=http://localhost:8001 uv run streamlit run ui/app.py --server.headless true
```

Open `http://localhost:8501` and resize the browser to a clean 1280x800 window.
Close all other tabs and notifications. Set the browser to 100% zoom.

---

## Case 1 - Code lookup (0:00-0:50)

**What it shows:** basic use case - error code -> diagnosis + cited page.

Steps:
1. Select model: **SB 2500HF**
2. Type question: `Event 34 appeared on my display. What does it mean and what should I do immediately?`
3. Click Ask. Wait for the response (~3-5 s).
4. Scroll slowly through: diagnosis, causes, fix steps, cited page number.

Expected response (do NOT pre-fill or paste - type it live):
- Diagnosis mentions DC overvoltage
- At least 1 citation with a page number

---

## Case 2 - Figure question (0:50-1:40)

**What it shows:** multimodal - the answer came from a diagram caption, not plain text.

Steps:
1. Keep model: **SB 2500HF**
2. Clear the question field, type: `What LED behaviour does the SB 2500HF show when an error persists for a long time?`
3. Click Ask. Wait.
4. Hover over the citation to show the page reference.

Expected response:
- Mentions the red LED glowing and the multi-function relay switching
- Citation points to the LED chart page

---

## Case 3 - Wrong-model trap (1:40-2:30)

**What it shows:** safety - the system refuses to answer rather than serve a wrong-manual result.

Steps:
1. Change model to: **Fronius Symo 15.0-3-M**
2. Keep (or retype) the question: `Event 34 appeared on my display. What does it mean and what should I do immediately?`
3. Click Ask.
4. The UI shows the abstain message. Pause 3 seconds on it.

Expected response:
- abstained=true - no diagnosis, no steps
- The UI should show the "no answer" state (blank fields or a warning message)

---

## Optional 30-second addition (2:30-3:00)

Open `http://localhost:6006` (Arize Phoenix) and show the span tree from Case 1:
ask > retrieve > generate > check_citations.
Pause on the `retrieval.top_score` attribute.

---

## Recording checklist

- [ ] 1280x800 browser, 100% zoom, no other tabs visible
- [ ] Run all three cases in order without stopping
- [ ] No mouse hovering over random areas while waiting - stay still
- [ ] Keep the cursor near the input fields, not flying around the screen
- [ ] If a case fails: stop, restart the services, start the recording over

## Upload

- YouTube -> Create -> Upload -> set visibility to **Unlisted**
- Title: `FaultLens RAG - solar inverter troubleshooting demo`
- Description: paste the README one-liner

After upload: copy the URL and add it to the README (see instruction below).

## Adding the link to the README

After you have the YouTube URL, add this line just below the CI badge in README.md:

```markdown
[Demo video](YOUR_YOUTUBE_URL) - three cases: code lookup, figure question, wrong-model abstain
```
