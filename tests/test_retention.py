import contextlib
import io
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

from privacy import __main__ as cli
from privacy.ledger import Ledger


class Retention(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "owner.db"
        self.now = 100
        self.ledger = Ledger(self.path, lambda: self.now)
        self.addCleanup(self.ledger.db.close)

    def test_report_uses_one_snapshot_during_retention(self):
        # WAL lets an independent writer finish while the report is reading.
        self.ledger.db.execute("PRAGMA journal_mode=WAL")
        self.ledger.demo()
        self.ledger.update("SyntheticNotice", state="action taken")
        self.now += 86401
        other = Ledger(self.path, lambda: self.now)
        self.addCleanup(other.db.close)
        applied = []

        def before_statement(sql):
            if "FROM notices" in sql and not applied:
                applied.append(other.prune(1, apply=True, include_closed=True))

        self.ledger.db.set_trace_callback(before_statement)
        try:
            report = self.ledger.report()
        finally:
            self.ledger.db.set_trace_callback(None)
        self.assertEqual(len(applied), 1)
        self.assertEqual(len(report["profiles"]["student-bio"]), 2)
        self.assertEqual(len(report["notices"]), 1)
        self.assertFalse(self.ledger.db.in_transaction)
        self.assertEqual(self.ledger.report()["notices"], [])
        self.assertEqual(self.ledger.report()["profiles"], {})

    def test_age_boundary_and_consent(self):
        for days in (0, 3651, True, 1.2):
            self.assertRaises(ValueError, self.ledger.prune, days)
        self.assertRaises(ValueError, self.ledger.prune, 1)
        self.assertRaises(ValueError, self.ledger.summary)
        self.ledger.demo()
        self.ledger.notice("KeepOpen")
        self.ledger.update("SyntheticNotice", state="action taken")
        self.now += 86400
        self.assertEqual(self.ledger.prune(1, apply=True)["snapshots"], 0)
        self.now += 1
        plan = self.ledger.prune(1, include_closed=True)
        self.assertEqual((plan["snapshots"], plan["completed_notices"]), (2, 1))
        self.assertFalse(plan["applied"])
        self.assertEqual(self.ledger.summary()["profiles"], 1)
        self.ledger.prune(1, apply=True)
        self.assertEqual(len(self.ledger.report()["notices"]), 2)
        self.ledger.prune(1, apply=True, include_closed=True)
        self.assertEqual(self.ledger.summary()["open_notices"], 1)
        self.assertEqual(self.ledger.report()["profiles"], {})
        self.assertEqual(self.ledger.owner()["mode"], "synthetic demo")

    def test_rollback_on_failure(self):
        self.ledger.demo()
        self.ledger.update("SyntheticNotice", state="action taken")
        self.now += 90000
        self.ledger.db.execute("""CREATE TRIGGER interrupted BEFORE DELETE ON notices
                                BEGIN SELECT RAISE(ABORT,'interrupted'); END""")
        self.assertRaises(sqlite3.IntegrityError, self.ledger.prune, 1, apply=True, include_closed=True)
        self.assertEqual(self.ledger.prune(1)["snapshots"], 2)

    def test_cli_summary_minimizes_and_never_overwrites(self):
        self.ledger.demo()
        self.ledger.scan("private-name", "Contact 9123456789")
        out = self.path.with_suffix(".json")
        args = ["privacy", "--db", str(self.path)]
        def invoke(*parts):
            with patch.object(sys, "argv", args+list(parts)), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                return cli.main()
        self.assertEqual(invoke("status"), 0)
        self.assertEqual(invoke("prune", "--days", "1"), 0)
        self.assertEqual(invoke("export", "--summary", str(out)), 0)
        self.assertEqual(invoke("export", "--summary", str(out)), 2)
        raw = out.read_text()
        for value in ("private-name", "SyntheticNotice", "student-bio", "9123456789", "owner@example"):
            self.assertNotIn(value, raw)
        self.assertEqual(json.loads(raw)["latest_signals"], {"mailbox": 0, "phone": 1})

    def test_unrelated_database_left_intact(self):
        other = self.path.with_suffix(".other")
        db = sqlite3.connect(other)
        db.execute("CREATE TABLE private(value TEXT)")
        db.close()
        original = other.read_bytes()
        self.assertRaises(ValueError, Ledger, other)
        self.assertEqual(other.read_bytes(), original)

    def test_office_review_never_reads_or_retains_member_contents(self):
        from privacy.metadata import inspect_parts
        from zipfile import ZipFile
        self.ledger.demo()
        path = self.path.with_suffix(".docx")
        with ZipFile(path, "w") as package:
            for part in ("word/document.xml", "[Content_Types].xml", "docProps/core.xml",
                         "word/comments.xml", "word/embeddings/private.bin"):
                package.writestr(part, "personal-marker")
        before = self.ledger.report()
        with patch.object(ZipFile, "open", side_effect=AssertionError("no extraction")):
            report = inspect_parts(path)
        self.assertTrue(report["signals"]["document_properties"])
        self.assertTrue(report["signals"]["comments"])
        self.assertTrue(report["signals"]["embedded_objects"])
        self.assertFalse(report["signals"]["speaker_notes"])
        self.assertNotIn("private", str(report))
        self.assertNotIn("personal-marker", str(report))
        self.assertEqual(before, self.ledger.report())
        path.write_bytes(b"invalid")
        self.assertRaises(ValueError, inspect_parts, path)
        with patch("privacy.metadata.LIMIT", 2):
            self.assertRaises(ValueError, inspect_parts, path)
        self.assertRaises(ValueError, inspect_parts, self.path)
