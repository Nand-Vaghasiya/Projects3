"""Match predictions to known centers before scoring each label and edge."""

from collections import Counter

from .sheets import sheet
from .vision import inspect


def evaluate(n=12):
    stats = Counter()
    for i in range(n):
        im, gold = sheet(230 + i, degrade=i % 2 == 1)
        pred = inspect(im)
        mapping = {}
        for j, p in enumerate(pred["items"]):
            l, t, r, b = p["box"]
            ids = [k for k, g in enumerate(gold) if l <= g["x"] < r and t <= g["y"] < b]
            if len(ids) != 1 or ids[0] in mapping.values():
                continue
            k = ids[0]
            mapping[j] = k
            stats["located"] += 1
            stats["correct_kind"] += p["kind"] == gold[k]["kind"]
            stats["exact_tag"] += p["tag"] == gold[k]["tag"]
        stats["predictions"] += len(pred["items"])
        stats["truth"] += len(gold)
        expected = {(j, j + 1) for j in range(9) if j != 4}
        pairs = {(mapping.get(a), mapping.get(b)) for a, b in pred["edges"]}
        stats["correct_edges"] += len(pairs & expected)
        stats["predicted_edges"] += len(pred["edges"])
        stats["true_edges"] += len(expected)
    return dict(model=pred["method"], **stats)


if __name__ == "__main__":
    print(evaluate())
