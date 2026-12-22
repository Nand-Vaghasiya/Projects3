# Evaluation

Run each benchmark from the root in an isolated environment. These are small development checks. No field or production accuracy is implied.

- `python -m valveloom.evaluate` tests 12 generated drawings, six with blur and noise. Both the logistic and CNN classifiers correctly labeled 118 detected symbols out of 120 expected components. Tesseract read 106 tags exactly. The graph recovered 93 of 96 expected connections.
- `python -m ppe_chronicle.evaluate` tests 400 synthetic crops and a separately rendered MP4. Both classifiers correctly identified all 288 synthetic attributes across 144 worker appearances. These checks reuse the drawing style used for training.
- `python -m revisionquay.evaluate` checks 12 supported and four unsupported questions. Set `EMBEDDINGS=minilm GENERATOR=flan` for hybrid evaluation. The original lexical and hybrid runs missed a question about file names because the tokenizer removed “name”. After preserving that word both retrieved the correct clause for 12/12 and abstained on 4/4. This is a tuned development set, not an independent language benchmark. The generation check validates one exact span separately.

## Testing the optional camera adapter

The original [YOLOv8m check](https://github.com/Nand-Vaghasiya/Projects3/actions/runs/51021409356) matched just 1 of 104 labeled people. I tested a dedicated [YOLOX person detector](https://github.com/Nand-Vaghasiya/Projects3/actions/runs/51022199370) on the same 40 randomly selected validation images. These samples come from [Ultralytics Construction-PPE](https://docs.ultralytics.com/datasets/detect/construction-ppe/) and can include generated scenes. Selection uses seed 164. Ground truth is matched one-to-one by class with a minimum IoU of 0.50, score threshold 0.38. The same sample informed the model change, so it is a development comparison.

| Object | Labels | Predictions | Correct matches | Recall |
| --- | ---: | ---: | ---: | ---: |
| Person, original | 104 | 1 | 1 | 1.0% |
| Person, separate YOLOX | 104 | 89 | 86 | 82.7% |
| Helmet | 60 | 23 | 19 | 31.7% |
| Vest | 80 | 33 | 33 | 41.3% |
| Missing helmet | 41 | 0 | 0 | 0.0% |
| Missing vest | 24 | 5 | 5 | 20.8% |

**Major limitation.** The gear model missed all labeled missing helmets and most missing vests on this sample. An empty timeline provides no assurance about compliance. The synthetic demo is useful for testing tracking, timing and the reviewer workflow. Field use would require a different model, representative validation, temporal annotations and expert review.

To reproduce, set the two ONNX paths described in the [project notes](../ppe_chronicle/README.md) and run `python -m ppe_chronicle.benchmark /path/to/construction-ppe.zip`. Omit PERSON_ONNX for the first baseline. The evaluation script reads images in memory and reports only aggregate counts.

## Separate crop-level CNN experiment

The detector's missing-gear recall motivated a [second experiment](../ppe_chronicle/crops.py) with a three-block CNN trained from scratch. This time the input is a crop from a known person box. Labels come from nearby explicit gear or missing-gear annotations. An image can have multiple workers and uncertain assignments. Missing labels are masked in the loss.

The [training and validation job](https://github.com/Nand-Vaghasiya/Projects3/actions/runs/51022736802/job/157526609637) used 1,920 training and 470 validation crops from the dataset's original splits. Positive means absence at threshold 0.50. The evaluation excludes unknown attributes.

| Target | Labeled crops | TP | FP | TN | FN | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Missing helmet | 456 | 155 | 56 | 229 | 16 | 73.5% | 90.6% |
| Missing vest | 467 | 116 | 10 | 329 | 12 | 92.1% | 90.6% |

This experiment uses known boxes on a different evaluation population. Its scores cannot replace the detector results or measure how many events a camera would catch. The 56 false helmet alerts illustrate why these scores remain advisory. When enabled, they are available for analysis in the JSON report only. A separate integration check sends an animated clip through both ONNX detectors and verifies the full 72-frame output.

### Repeat run

The [final model job](https://github.com/Nand-Vaghasiya/Projects3/actions/runs/51023469290/job/157529068954) reproduced the component, retrieval, ONNX and synthetic clip counts. The crop CNN varied slightly across runs despite the fixed seed. On the same 456 labeled helmet crops it returned 155 true positives, 57 false positives, 228 true negatives and 16 false negatives. On 467 labeled vest crops it returned 118 true positives, 13 false positives, 326 true negatives and 10 false negatives. Report the run and threshold alongside any result. These are repeated measurements on the same validation split.
