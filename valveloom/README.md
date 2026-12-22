# ValveLoom

Inspect a simplified piping and instrumentation drawing and compare its symbols with the expected register. A reviewer can open the source sheet, inspect individual discrepancies, correct a detection and export a preliminary material take-off (MTO).

![Inspection with a mismatched component](../docs/valveloom.png)

## Try a review

From the [repository root](../README.md), start `python -m uvicorn valveloom.app:app --port 8211` and open [the drawing desk](http://127.0.0.1:8211).

1. Select ST-103. The symbol is a strainer, while the supplied register expects a pump. This is an intentional discrepancy. Inspect the drawing before deciding which source needs correction.
2. Toggle connection lines. Use **Show exceptions** to find ST-205. The register contains GV-399 in its place.
3. Try a change with a reason. Corrections append a snapshot in SQLite and recalculate counts and flags. The original score stays attached to the detection. Stale writes return HTTP 409.
4. Download the graph as JSON or export the four-sheet workbook. Review unresolved counts in the first worksheet. The other tabs contain tag reconciliation, graph edges and missing register entries.
5. Use **Import sheet** to download the example drawing and CSV, change a register entry and repeat the comparison.

## From pixels to counts

```mermaid
flowchart TD
    A[Raster or first PDF page] --> B[Remove long horizontal strokes]
    B --> C[Locate connected symbols]
    C --> D[Classify normalized patches]
    C --> E[Read labels with Tesseract]
    D --> F[Compare tag and class to CSV]
    E --> F
    F --> G[Review and export]
```

[Vision code](vision.py) checks the pixels between adjacent symbol boxes for a continuous line. Each edge is an undirected connection between two zero-based item indices. The graph does not infer flow direction or connections at branch points. [Training](train.py) creates a two-layer convolutional classifier on 1,200 augmented crops. Run `python -m valveloom.train` after installing the optional CPU stack. Without a checkpoint the classifier uses logistic regression on 625 crops. [Evaluation](evaluate.py) matches predictions to unique known symbol centers, then independently checks type, tag and graph endpoints.

## Input contract and limits

- Black symbols on white, oriented horizontally, approximately 27–78 px across, separated by long straight runs. Center the label about 60 px above the component. Use the generated example as a scale guide.
- Supported symbols are gate, ball and check valves, pumps and strainers. Use the exact labels in the [sample generator](sheets.py). Register headers are `tag,kind`. Unknown artwork can be misclassified with high confidence.
- Up to 4 MB and six megapixels. Poppler renders the first PDF page at 1120 px on the long side. Tesseract reads candidate labels in one vertical strip.
- This is a controlled symbol-counting prototype. Do not use the quantities for construction, procurement, pipe lengths or approval. Verify against source drawings and equipment lists.

[Results](../docs/evaluation.md) · [MIT](../LICENSE) · [Third-party notices](../THIRD_PARTY.md)
