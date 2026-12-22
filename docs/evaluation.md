# Evaluation

Run each benchmark from the root in an isolated environment. These are small development checks. No field or production accuracy is implied.

- `python -m valveloom.evaluate` tests 12 generated drawings, six with blur and noise. Both the logistic and CNN classifiers correctly labeled 118 detected symbols out of 120 expected components. Tesseract read 106 tags exactly. The graph recovered 93 of 96 expected connections.
- `python -m ppe_chronicle.evaluate` tests 400 synthetic crops and a separately rendered MP4. Both classifiers correctly identified all 288 synthetic attributes across 144 worker appearances. These checks reuse the drawing style used for training.
- `python -m revisionquay.evaluate` checks 12 supported and four unsupported questions. Set `EMBEDDINGS=minilm GENERATOR=flan` for hybrid evaluation. The original lexical and hybrid runs missed a question about file names because the tokenizer removed “name”. After preserving that word both retrieved the correct clause for 12/12 and abstained on 4/4. This is a tuned development set, not an independent language benchmark. The generation check validates one exact span separately.
