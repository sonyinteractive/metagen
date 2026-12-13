import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from Core import settings
from Core.core import MetaGen


class ProjectStartupTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project_file = self.root / "example.metagen"
        self.archive = self.root / "archive"
        self.archive.mkdir()
        self.preview_output = self.root / "previews"
        self.preview_output.mkdir()

        template = Path(__file__).resolve().parents[1] / "Data" / "template.metagen"
        self.project = json.loads(template.read_text(encoding="utf-8"))
        self.project["Configuration"].update({
            "Title Unique ID": "STARTUP-TEST",
            "Archive Root": "archive",
            "Enable Preview Mode": True,
            "Preview Output Directory": "previews",
        })
        self.project_file.write_text(json.dumps(self.project), encoding="utf-8")

        self.messages = []
        self.scanner = MetaGen(log_callback=self.messages.append)
        self.addCleanup(self.scanner.manager.shutdown)

    def test_index_loads_project_before_validation(self):
        with patch.multiple(settings, active_project="", active_project_data={}):
            with patch.object(self.scanner, "ParseTree") as scan:
                self.scanner.RunIndexGeneration(str(self.project_file))

            scan.assert_called_once()
            self.assertEqual(Path(settings.GetArchiveRoot()), self.archive.resolve())
            self.assertIn("Preview Mode Active - Skipping Index Generation", self.messages)

    def test_preview_uses_the_passed_projects_output_directory(self):
        previous = json.loads(json.dumps(self.project))
        previous["Configuration"]["Preview Output Directory"] = ""
        with patch.multiple(settings, active_project=str(self.root / "previous.metagen"), active_project_data=previous):
            with (
                patch.object(self.scanner, "ParseTree") as scan,
                patch.object(self.scanner, "ProcessPreviews"),
                patch.object(self.scanner, "ExportLog"),
            ):
                self.scanner.RunPreviewGeneration(str(self.project_file))

            scan.assert_called_once()
            self.assertEqual(Path(settings.GetConfigurationPath("Preview Output Directory")), self.preview_output.resolve())

    def test_index_stops_when_the_requested_project_cannot_load(self):
        for contents in (None, "invalid JSON", "{}"):
            with self.subTest(contents=contents):
                requested = self.root / "unavailable.metagen"
                if contents is not None:
                    requested.write_text(contents, encoding="utf-8")

                with patch.multiple(settings, active_project=str(self.project_file), active_project_data=self.project):
                    with patch.object(self.scanner, "ParseTree") as scan:
                        self.scanner.RunIndexGeneration(str(requested))
                    scan.assert_not_called()
                    self.assertEqual(settings.active_project, str(self.project_file))
