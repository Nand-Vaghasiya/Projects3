# RevisionQuay

A local engineering document register with release-aware retrieval and cited answers. Compare a draft with an issued document without allowing the draft into search results.

![A clause with revision and source reference](../docs/revisionquay.png)

## Walkthrough

From the [root](../README.md), run `python -m uvicorn revisionquay.app:app --port 8213` and open [the specification desk](http://127.0.0.1:8213).

1. Ask which form is required for drawing transmittals. Open the citation to see DOC-17 revision 2, clause 1.1. Choose **Ask another question in DOC-17** and ask how long to retain a superseded revision. This carries the document scope forward and searches its current release again.
2. Choose **Compare revisions**. The current form is DC-24. The archive mentions DC-11 and a draft proposes DC-99. Only revision 2 is active.
3. Register a text PDF, TXT or Markdown issue with numbered clauses. Start with a draft and verify it is absent from answers. Publish a higher numbered released issue to change the search corpus.
4. Search one document family, download its evidence as JSON or replay a session question against the latest releases.

## Retrieval modes

```mermaid
flowchart TD
    A[Versioned SQLite register] --> B[Latest released issue per family]
    B --> C[TF-IDF retrieval]
    B --> D[Optional MiniLM vectors]
    C --> E[Select supporting clauses]
    D --> E
    E --> F[Excerpt or verified model phrase]
```

The [SQL view](catalog.py) excludes drafts before indexing. The highest numerical release wins. Comparisons use stable clause numbers. One line is one clause. Unnumbered lines receive positional identifiers and are less reliable for comparisons. Imported issues cannot be overwritten. Use up to 20 text PDF pages, 150 clauses per issue, 900 characters per line and 1,400 total clauses. Scanned pages need separate OCR.

The default is lexical retrieval with verbatim excerpts. For local retrieval-augmented generation (RAG), install the optional CPU stack and run the following in a POSIX shell.

```sh
EMBEDDINGS=minilm GENERATOR=flan python -m uvicorn revisionquay.app:app --port 8213
```

The first model run downloads MiniLM-L6-v2 and FLAN-T5-small from Hugging Face. Hybrid ranking uses 48% TF-IDF similarity and 52% embedding similarity. A phrase from the generator is shown only if it occurs in the selected clause. Otherwise the whole clause appears. A verbatim phrase can omit a condition or a negation. Always inspect the complete source. Retrieval scores are relative and do not measure factual correctness.

## Optional Azure adapter

`GENERATOR=azure` explicitly enables a remote call to [Azure OpenAI chat completions](https://learn.microsoft.com/en-us/azure/ai-foundry/openai/latest). Configure `AZURE_OPENAI_ENDPOINT`, `AZURE_DEPLOYMENT` and `AZURE_OPENAI_API_KEY` in the server environment. The endpoint must be the HTTPS resource root ending in `.openai.azure.com`. Each submitted question with a hit sends the question and top clause to that deployment. Charges and data policies may apply. The Azure integration is tested with a mock only. No subscription or key is needed for either local mode.

This is a single-user desk. Draft visibility is intentional in the register and comparison view. Release filtering is not user authentication.

[Results](../docs/evaluation.md) · [MIT](../LICENSE) · [Third-party notices](../THIRD_PARTY.md)
