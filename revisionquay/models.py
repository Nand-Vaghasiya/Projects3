"""Optional local transformer embeddings and generation. No remote inference."""

from functools import lru_cache

import numpy as np


@lru_cache
def load(task):
    from transformers import AutoModel, AutoModelForSeq2SeqLM, AutoTokenizer

    name = {
        "vectors": "sentence-transformers/all-MiniLM-L6-v2",
        "generate": "google/flan-t5-small",
    }[task]
    factory = AutoModel if task == "vectors" else AutoModelForSeq2SeqLM
    return AutoTokenizer.from_pretrained(name), factory.from_pretrained(
        name, use_safetensors=True
    ).eval()


def encode(texts):
    import torch

    tok, model = load("vectors")
    with torch.inference_mode():
        rows = []
        for i in range(0, len(texts), 16):
            inputs = tok(
                texts[i : i + 16],
                padding=True,
                truncation=True,
                max_length=256,
                return_tensors="pt",
            )
            mask = inputs["attention_mask"].unsqueeze(-1)
            h = model(**inputs).last_hidden_state
            v = (h * mask).sum(1) / mask.sum(1)
            rows.append(torch.nn.functional.normalize(v).numpy())
        return np.vstack(rows)


def generate(query, evidence):
    tok, model = load("generate")
    prompt = f"Answer from the context using a short exact phrase. Context: {evidence} Question: {query}"
    inputs = tok(prompt, return_tensors="pt", truncation=True, max_length=512)
    return tok.decode(
        model.generate(**inputs, max_new_tokens=52, do_sample=False)[0],
        skip_special_tokens=True,
    )


if __name__ == "__main__":
    print("Embedding shape", encode(["document control", "revision log"]).shape)
    print(
        "Local answer",
        generate("Which form is required?", "The required form is QA-502."),
    )
