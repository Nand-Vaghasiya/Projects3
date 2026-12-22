# Engineering AI applications

Three working prototypes for drawing inspection, video review and specification search. Each has its own FastAPI application, browser interface, local SQLite store and evaluation script.

| [ValveLoom](valveloom/) | [PPE Chronicle](ppe_chronicle/) | [RevisionQuay](revisionquay/) |
| --- | --- | --- |
| [![Drawing](docs/valveloom.png)](valveloom/) | [![Incident timeline](docs/ppe_chronicle.png)](ppe_chronicle/) | [![Specification](docs/revisionquay.png)](revisionquay/) |
| Reconcile detected components with a register and export preliminary counts. | Track equipment and zone events. Replay, review and export evidence. | Compare revisions and retrieve cited clauses from current releases. |

[Test results](https://github.com/Nand-Vaghasiya/Projects3/actions/runs/51023469290) · [Evaluation and known failures](docs/evaluation.md) · [MIT license](LICENSE) · [Third-party notices](THIRD_PARTY.md)

## Run locally

Use a recent Git client with SHA-256 repository support or [download the ZIP](https://github.com/Nand-Vaghasiya/Projects3/archive/refs/heads/main.zip). Run Docker Compose from the extracted root. The default examples need no external model, API key or paid service.

```sh
git clone https://github.com/Nand-Vaghasiya/Projects3.git
cd Projects3
docker compose up --build
```

Open [ValveLoom](http://127.0.0.1:8211), [PPE Chronicle](http://127.0.0.1:8212) or [RevisionQuay](http://127.0.0.1:8213). Append /docs to explore the APIs. Send the header `X-Local: review` on writes.

For native Python, use a Python 3.12 virtual environment with FFmpeg, Poppler utilities, Tesseract English and DejaVu fonts. On Ubuntu install `ffmpeg poppler-utils tesseract-ocr tesseract-ocr-eng fonts-dejavu-core`.

```sh
python -m pip install -r requirements.txt
python check.py
python -m uvicorn valveloom.app:app --port 8211
```

Use a separate terminal for each additional service. See the individual project pages for launch commands. Keep services on loopback. Use only trusted non-sensitive material. Native data persists in .local unless WORK_HOME is set. Docker stores data on separate named volumes.

## Optional CPU models

```sh
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r models.txt
python -m valveloom.train
python -m ppe_chronicle.train
```

The two training scripts generate their own data and store weights locally. The video CNN is for illustrative clips only. External footage requires authorized detection weights. RevisionQuay can run local transformers or use an explicitly configured Azure endpoint. Check [third-party notices](THIRD_PARTY.md) before using external models.

## Automated verification

```sh
python -m pip install playwright
python -m playwright install chromium
python browser_checks.py
```

The browser script uses ports 8211–8213 and temporary databases. Stop running demos on those ports first. [Automated runs](https://github.com/Nand-Vaghasiya/Projects3/actions) include the model checks.

The verification suite includes 27 automated tests, three desktop browser workflows with narrow-screen checks, and a Docker Compose test that runs a sample request against each service.

## What to try first

1. **Drawing review.** Compare ST-103 with its register entry. Correct a value and inspect the exported workbook.
2. **Video.** Jump to the vest event, mark it for review and raise the minimum duration to six seconds. External camera detection misses important events. See the [detector comparison](docs/evaluation.md#testing-the-optional-camera-adapter) before using any model.
3. **Documents.** Compare DOC-17 revisions and open the clause cited by the answer. Try a follow-up within the same release.

These are independent learning projects with fictional demonstrations. No live engineering records, operational video, customer data or proprietary drawings are included.
