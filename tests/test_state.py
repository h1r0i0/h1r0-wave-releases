from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from miniplayer import settings


class SettingsPersistenceTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "settings.json"
        self.enterContext(patch.multiple(
            settings, CFG_DIR=directory, CFG_FILE=str(self.path),
            LEGACY_DIR=str(Path(directory) / "legacy"),
        ))
        settings.save_settings({"theme": "light"})
        self.original = self.path.read_bytes()

    def assert_profile_intact(self):
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertEqual(settings.load_settings()["theme"], "light")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_serialization_failure_preserves_profile(self):
        settings.save_settings({"theme": "dark", "invalid": object()})
        self.assert_profile_intact()

    def test_failed_replace_preserves_profile_and_allows_retry(self):
        with patch.object(settings.os, "replace", side_effect=PermissionError) as replace:
            settings.save_settings({"theme": "dark"})
            replace.assert_called_once()
        self.assert_profile_intact()
        settings.save_settings({"theme": "dark", "background_image": "Фон.png"})
        self.assertEqual(settings.load_settings()["background_image"], "Фон.png")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
