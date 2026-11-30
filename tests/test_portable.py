import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from muta import runtime
from muta.engines import ConversionError, find_engine
from muta.integration import install_menu, remove_menu, set_autostart, menu_installed
from muta.settings import Settings, config_dir, load_settings, save_settings
from muta.processes import run_owned

ROOT = Path(__file__).resolve().parents[1]
TEMP_ROOT = ROOT / '.test-output'
TEMP_ROOT.mkdir(exist_ok=True)


class PortableTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(dir=TEMP_ROOT)
        self.root = Path(self.temporary.name)
        (self.root / 'portable.ini').write_text('[Muta]\nPortable=1\n')
        self.paths = patch('muta.runtime.app_dir', return_value=self.root)
        self.paths.start()
        self.settings_paths = patch('muta.settings.app_dir', return_value=self.root)
        self.settings_paths.start()

    def tearDown(self):
        from muta.i18n import set_language
        set_language('it')
        self.settings_paths.stop()
        self.paths.stop()
        self.temporary.cleanup()

    def test_settings_travel_with_app_and_ignore_host_override(self):
        with patch.dict(os.environ, {'MUTA_CONFIG_DIR': str(self.root / 'host')}):
            self.assertEqual(config_dir(), self.root / 'data')
            save_settings(Settings(language='fr'))
            self.assertEqual(load_settings().language, 'fr')
            self.assertFalse((self.root / 'host').exists())
            moved = self.root / 'moved'
            moved.mkdir()
            (self.root / 'portable.ini').replace(moved / 'portable.ini')
            (self.root / 'data').replace(moved / 'data')
            with patch('muta.runtime.app_dir', return_value=moved), patch('muta.settings.app_dir', return_value=moved):
                self.assertEqual(load_settings().language, 'fr')

    def test_bundled_engine_wins_and_missing_engine_never_uses_host(self):
        executable = self.root / 'engines/ffmpeg/bin/ffmpeg.exe'
        executable.parent.mkdir(parents=True)
        executable.touch()
        with patch.dict(os.environ, {'MUTA_FFMPEG': 'C:/other/ffmpeg.exe'}), patch('muta.engines.shutil.which') as which:
            self.assertEqual(find_engine('ffmpeg'), str(executable))
            executable.unlink()
            self.assertIsNone(find_engine('ffmpeg'))
            which.assert_not_called()

    def test_portable_rejects_registry_operations(self):
        self.assertFalse(menu_installed())
        for action in (lambda: install_menu(Settings()), remove_menu, lambda: set_autostart(True), lambda: set_autostart(False)):
            with self.assertRaises(ConversionError):
                action()

    def test_normal_copy_retains_user_settings(self):
        (self.root / 'portable.ini').unlink()
        with patch.dict(os.environ, {'MUTA_CONFIG_DIR': str(self.root / 'host')}):
            self.assertEqual(config_dir(), self.root / 'host')


class ProcessTests(unittest.TestCase):
    def test_timeout_releases_child_and_parent_files(self):
        with tempfile.TemporaryDirectory(dir=TEMP_ROOT) as folder:
            root = Path(folder)
            child_file = root / 'child.txt'
            child_code = "import pathlib,time; f=pathlib.Path(" + repr(str(child_file)) + ").open('w'); f.write('busy'); f.flush(); time.sleep(60)"
            parent_code = "import subprocess,sys,time; subprocess.Popen([sys.executable,'-c'," + repr(child_code) + "]); time.sleep(60)"
            with self.assertRaises(subprocess.TimeoutExpired):
                run_owned([sys.executable, '-c', parent_code], timeout=2)
            self.assertTrue(child_file.is_file())
            # Windows refuses deletion while the child still has this file open.
            for attempt in range(30):
                try:
                    child_file.unlink()
                    break
                except PermissionError:
                    time.sleep(.1)
            self.assertFalse(child_file.exists())

    def test_output_and_return_code_survive_cleanup(self):
        result = run_owned([sys.executable, '-c', "print('finished')"], 10)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), 'finished')
