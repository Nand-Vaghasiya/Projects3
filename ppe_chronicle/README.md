# PPE Chronicle

Review sustained equipment and zone events on a video timeline. A reviewer can jump to an incident, change the observation window, export a frame and record a decision. The synthetic demonstration and optional camera detector are separate paths.

![Synthetic worksite video and event review](../docs/ppe_chronicle.png)

## Review the example

From the [root](../README.md), start `python -m uvicorn ppe_chronicle.app:app --port 8212` and open [the review desk](http://127.0.0.1:8212).

- Select **No vest** to seek into the event. Save a decision and a note. Export a frame with overlays or the JSON report with boxes, tracks, events and decisions.
- Raise dwell time to 6 seconds. A shorter event disappears. Restore 1.5 seconds and its decision returns. Changing zone boundaries gives the resulting zone observations separate review keys.
- Use **Delete clip and decisions** to remove the active local MP4 and database records. Closing the tab alone leaves them on disk.

## Pipeline

```mermaid
flowchart LR
    A[Generated clip] --> B[Motion regions and PPE classifier]
    C[Optional local MP4] --> D[ONNX detection and gear assignment]
    B --> E[Motion tracker]
    D --> E
    E --> F[Continuous evidence windows]
    F --> G[Human review]
```

[FFmpeg and classification](analysis.py) sample at 6 fps and standardize to 800 × 450. For the demonstration, a temporal median estimates a static background. Connected components yield person crops. The baseline fits two logistic classifiers on 480 generated crops. With the optional stack installed, run `python -m ppe_chronicle.train` to train a PyTorch CNN with two binary outputs on 960 examples. No renderer labels enter inference.

The [tracker](track.py) predicts a bottom-center location, solves the minimum-cost assignment and retires stale tracks. An event requires consecutive positive observations. Unknown equipment never counts as an explicit absence. Gaps break the window. The overlay uses the estimated foot point for zone membership. Rules operate on stored boxes and do not require a second video inference pass.

## Optional detector

With the [optional dependencies](../README.md) installed, set `PPE_ONNX` to the absolute path of an authorized local ONNX model and restart the server. The [adapter](onnx_detector.py) accepts raw 14-class YOLOv8 predictions in [Hexmon's label order](https://huggingface.co/Hexmon/vyra-yolo-ppe-detection). See [usage terms and attribution](../THIRD_PARTY.md). No external weights are included. The optional test job verifies the selected file digest. No pickle-based detector checkpoint is accepted through the UI.

Use a non-sensitive, authorized fast-start MP4 under 24 MB. Only the first 15 seconds are kept, without audio. A change in camera angle, poor visibility, occlusion or overlapping people can break assignment. A short track, a missed detection or a clear timeline cannot establish compliance. Have a person review the original recording. Do not use for live safety, discipline, identification or emergency response.

[Evaluation](../docs/evaluation.md) · [MIT](../LICENSE) · [Third-party notices](../THIRD_PARTY.md)

### Person detection option

Set `PERSON_ONNX` to an authorized local copy of the [OpenCV Zoo YOLOX model](https://huggingface.co/opencv/object_detection_yolox) alongside `PPE_ONNX`. This replaces the person boxes while retaining the PPE model for gear observations. The detector check in [the workflow](../.github/workflows/verify.yml) shows exact URLs and expected digests.

### Optional labeled-crop experiment

Using an authorized copy of the [Construction-PPE archive](https://docs.ultralytics.com/datasets/detect/construction-ppe/), run the following from the repository root.

```sh
python -m ppe_chronicle.crops /path/to/construction-ppe.zip .local/gear-crops.pt
```

The CNN learns separate helmet and vest absence scores on upper-body regions. Training uses the training split and links explicit gear annotations to person boxes. Unlabeled attributes contribute zero loss. The validation results depend on these heuristic associations and use known person boxes. To include these uncalibrated scores in the JSON export for external footage, set `CROP_MODEL` to the path of your trusted local checkpoint. Scores never trigger events. No weights or camera imagery are committed.
