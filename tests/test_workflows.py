"""Public examples and small workflow tests. All writes live under temp directories."""

import io
import os
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from localapp import database
from ppe_chronicle.analysis import assign
from ppe_chronicle.app import app as ppe
from ppe_chronicle.benchmark import iou
from ppe_chronicle.track import incidents, track
from revisionquay.app import app as specs
from revisionquay.catalog import DB, add, diff, init, passages
from revisionquay.search import answer
from valveloom.app import app as valve
from valveloom.app import read_register, reconcile
from valveloom.sheets import register, sheet
from valveloom.vision import inspect

HEADERS = {"X-Local": "review"}


class Drawing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(valve, headers=HEADERS)
        cls.report = cls.client.post("/sample").json()

    def test_classification(self):
        data = self.report
        self.assertEqual(len(data["items"]), 10)
        self.assertEqual(data["counts"]["Pump"], 2)
        self.assertEqual(len(data["edges"]), 8)
        self.assertEqual(data["missing"], ["GV-399"])
        self.assertEqual(data["items"][2]["status"], "Type conflict")

    def test_duplicate_reference(self):
        with self.assertRaises(ValueError):
            read_register(register() + "GV-101,Pump\n")

    def test_register_duplicates(self):
        it = [dict(tag="P-1", kind="Pump", score=0.9) for _ in range(2)]
        self.assertEqual(reconcile(it, {"P-1": "Pump"}), [])
        self.assertTrue(all(x["status"] == "Duplicate" for x in it))

    def test_break(self):
        img, truth = sheet()
        y = truth[0]["y"]
        ImageDraw.Draw(img).rectangle((230, y - 6, 245, y + 6), fill=255)
        self.assertNotIn([0, 1], inspect(img)["edges"])

    def test_no_symbols(self):
        with self.assertRaises(ValueError):
            inspect(Image.new("L", (500, 300), 255))

    def test_bad_file(self):
        self.assertEqual(
            self.client.post(
                "/inspect", files={"drawing": ("bad.jpg", b"abc")}
            ).status_code,
            422,
        )

    def test_import_without_register(self):
        b = io.BytesIO()
        sheet()[0].save(b, "PNG")
        r = self.client.post("/inspect", files={"drawing": ("demo.png", b.getvalue())})
        self.assertEqual(r.json()["items"][0]["status"], "Unverified")

    def test_stale_review(self):
        key = self.client.post("/sample").json()["id"]
        change = dict(index=2, rev=0, kind="Pump", reason="=test", tag="ST-103")
        self.assertEqual(
            self.client.post("/review/" + key, json=change).json()["items"][2][
                "status"
            ],
            "Matched",
        )
        self.assertEqual(
            self.client.post("/review/" + key, json=change).status_code, 409
        )
        data = self.client.get("/report/" + key).content
        with ZipFile(io.BytesIO(data)) as z:
            self.assertIn(b"Preliminary MTO", z.read("xl/workbook.xml"))
            self.assertNotIn(b"<f>", z.read("xl/worksheets/sheet2.xml"))

    def test_pdf(self):
        b = io.BytesIO()
        sheet()[0].save(b, "PDF", resolution=96)
        r = self.client.post("/inspect", files={"drawing": ("sheet.pdf", b.getvalue())})
        self.assertEqual(len(r.json()["items"]), 10)


class Video(unittest.TestCase):
    @staticmethod
    def person(x):
        return dict(box=[x, 10, x + 12, 60], helmet="absent", vest="uncertain")

    def test_crossing(self):
        f = track(
            [[self.person(i * 10), self.person(75 - i * 10)] for i in range(8)], 6
        )
        self.assertEqual([p["id"] for p in f[-1]], [1, 2])

    def test_timeout(self):
        f = track([[self.person(0)], [], [], [], [], [self.person(0)]], 6)
        self.assertNotEqual(f[0][0]["id"], f[-1][0]["id"])

    def test_gap_resets_dwell(self):
        f = track([[self.person(0)], [], [self.person(1)]], 2)
        self.assertEqual(incidents(f, 2, 100, 100, [0.8, 0, 1, 1], 1), [])

    def test_unknown_does_not_imply_missing(self):
        f = track([[self.person(0)] for _ in range(3)], 3)
        result = incidents(f, 3, 100, 100, [0.5, 0, 1, 1], 1)
        self.assertEqual([r["rule"] for r in result], ["No helmet"])

    def test_zone_validation(self):
        with self.assertRaises(ValueError):
            incidents([], 6, 800, 450, [1, 0, 0, 1], 0.5)

    def test_assignment(self):
        people = assign(
            [
                ("person", [0, 0, 50, 100], 0.9),
                ("person", [55, 0, 105, 100], 0.95),
                ("helmet", [70, 0, 80, 12], 0.8),
                ("no vest", [4, 25, 42, 70], 0.79),
            ]
        )
        self.assertEqual(people[0]["helmet"], "uncertain")
        self.assertEqual(people[1]["helmet"], "present")
        self.assertEqual(people[0]["vest"], "absent")

    def test_iou(self):
        self.assertAlmostEqual(iou([0, 0, 2, 2], [1, 0, 3, 2]), 1 / 3)

    def test_end_to_end(self):
        c = TestClient(ppe, headers=HEADERS)
        clip = c.post("/demo").json()
        self.assertEqual(len(clip["frames"]), 72)
        key = clip["id"]
        self.assertEqual(
            c.get("/video/" + key, headers={"Range": "bytes=0-59"}).status_code, 206
        )
        event = clip["events"][0]["id"]
        data = dict(event=event, verdict="Uncertain", note="Check")
        self.assertEqual(
            c.post("/decide/" + key, json=data).json()["events"][0]["review"]["note"],
            "Check",
        )
        self.assertEqual(
            c.post("/decide/" + key, json={**data, "event": "unknown"}).status_code, 422
        )
        c.delete("/clips/" + key)
        self.assertEqual(c.get("/video/" + key).status_code, 404)


class Documents(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        ctx = patch.dict(
            os.environ, WORK_HOME=tmp.name, GENERATOR="extract", EMBEDDINGS="lexical"
        )
        ctx.start()
        self.addCleanup(ctx.stop)
        init()

    def test_current(self):
        r = answer("drawing transmittal form")
        self.assertIn("DC-24", r["text"])
        self.assertNotIn("DC-99", str(r))
        self.assertNotIn("DC-11", str(r))

    def test_draft_excluded(self):
        with database(DB) as db:
            add(db, "QA", 1, "Draft", "draft", ["2.2 Violet crayon"])
        self.assertFalse(passages("QA"))
        self.assertFalse(answer("Violet crayon")["hits"])

    def test_comparison(self):
        result = diff("DOC-17", 1, 2)
        self.assertEqual([i["change"] for i in result], ["Changed", "Changed", "Added"])

    def test_scope(self):
        self.assertFalse(answer("photographs", "MAT-08")["hits"])

    def test_no_evidence(self):
        self.assertEqual(answer("satellite navigation")["mode"], "No evidence")

    def test_model_guard(self):
        with patch("revisionquay.models.generate", return_value="DC-88"):
            r = answer("drawing transmittal form", mode="flan")
            self.assertIn("fallback", r["mode"])
            self.assertNotIn("DC-88", r["text"])

    def test_azure_mock(self):
        with (
            patch.dict(
                os.environ,
                AZURE_OPENAI_ENDPOINT="https://example.openai.azure.com",
                AZURE_OPENAI_API_KEY="dummy",
                AZURE_DEPLOYMENT="mock",
            ),
            patch("revisionquay.search.httpx.post") as send,
        ):
            send.return_value.raise_for_status.return_value.json.return_value = {
                "choices": [{"message": {"content": "DC-24"}}]
            }
            r = answer("drawing transmittal form", mode="azure")
            self.assertEqual(r["text"], "DC-24")
            self.assertNotIn("DC-99", str(send.call_args))

    def test_duplicate_clause(self):
        with self.assertRaises(ValueError), database(DB) as db:
            add(db, "S", 1, "Test", "released", ["1.1 First\n1.1 Second"])

    def test_ingest(self):
        c = TestClient(specs, headers=HEADERS)
        payload = dict(code="DOC-17", title="Controls", rev=4, state="released")
        files = {"file": ("r4.md", b"1.1 Use DC-42 for drawing transmittals.")}
        self.assertEqual(c.post("/issue", data=payload, files=files).status_code, 200)
        self.assertEqual(c.post("/issue", data=payload, files=files).status_code, 422)
        self.assertIn("DC-42", answer("drawing transmittals")["text"])

    def test_local_write_header(self):
        self.assertEqual(
            TestClient(specs).post("/ask", json={"question": "A question"}).status_code,
            403,
        )
