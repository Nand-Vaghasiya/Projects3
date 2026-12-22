import os
import tempfile

from .catalog import init
from .search import answer

CASES = [
    ("Which form for drawing transmittals?", "DC-24"),
    ("Retain superseded revision for how long?", "90 days"),
    ("Who signs the issue register?", "package owner"),
    ("What goes in the file name?", "discipline"),
    ("Who handles incomplete material lists?", "piping lead"),
    ("What should a valve register entry include?", "nominal size"),
    ("material substitution certificate", "supplier"),
    ("inspection photographs", "date stamp"),
    ("Upload inspection report", "five working days"),
    ("Who reviews duplicate asset tags?", "quality lead"),
    ("vendor handover packages", "cover sheet"),
    ("missing vendor drawings", "package coordinator"),
    ("Heat treatment temperature", None),
    ("Overtime payroll", None),
    ("Where do I find DC-99?", None),
    ("What is the flight policy?", None),
]


def run(dense):
    correct = abstain = 0
    errors = []
    for q, key in CASES:
        r = answer(q, dense=dense, mode="extract")
        if key and key in r["text"]:
            correct += 1
        elif not key and not r["hits"]:
            abstain += 1
        else:
            errors.append(q)
    print(
        "Hybrid" if dense else "Lexical", correct, "/12", abstain, "/4 negative", errors
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as td:
        os.environ["WORK_HOME"] = td
        init()
        run(False)
        if os.getenv("EMBEDDINGS") == "minilm":
            run(True)
            print("Grounded response", answer(CASES[0][0])["mode"])
