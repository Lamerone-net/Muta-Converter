import configparser
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from muta.engine_discovery import host_engine, installer_engine, is_openoffice, office_supported
from muta.engines import find_engine
from muta.integration import menu_entries
from muta.service import convert, targets_for
from muta.settings import Settings

ROOT = Path(__file__).resolve().parents[1]
TEMP = ROOT / '.test-output'
TEMP.mkdir(exist_ok=True)
OPENOFFICE = Path('C:/Program Files (x86)/OpenOffice 4/program/soffice.exe')


class EngineDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(dir=TEMP)
        self.root = Path(self.temporary.name)

    def tearDown(self):
        self.temporary.cleanup()

    def test_installer_paths_handle_unicode_and_ignore_missing_programs(self):
        engine = self.root / 'programmi è' / 'ffmpeg.exe'
        engine.parent.mkdir()
        engine.touch()
        (self.root / 'engines.ini').write_text('[Engines]\nffmpeg=' + str(engine) + '\n', encoding='utf-8-sig')
        with patch('muta.engine_discovery.app_dir', return_value=self.root):
            self.assertEqual(installer_engine('ffmpeg'), str(engine))
            engine.unlink()
            self.assertIsNone(installer_engine('ffmpeg'))

    def test_normal_installation_prefers_selected_host_and_portable_ignores_it(self):
        private = self.root / 'bundled.exe'
        host = self.root / 'shared.exe'
        with patch('muta.engines.bundled_engine', return_value=private), \
             patch('muta.engines.installer_engine', return_value=str(host)), \
             patch('muta.engines.is_portable', return_value=False), patch.dict(os.environ, {}, clear=True):
            self.assertEqual(find_engine('ffmpeg'), str(host))
            with patch('muta.engines.is_portable', return_value=True):
                self.assertEqual(find_engine('ffmpeg'), str(private))

    def test_openoffice_capabilities_are_filtered_in_service_and_menu(self):
        office = str(self.root / 'OpenOffice 4/program/soffice.exe')
        with patch('muta.service.find_engine', return_value=office), patch('muta.integration.find_engine', return_value=office):
            self.assertIn('xls', targets_for(Path('sheet.ods')))
            self.assertNotIn('xlsx', targets_for(Path('sheet.ods')))
            self.assertEqual(targets_for(Path('document.pages')), [])
            self.assertIn('html', targets_for(Path('readme.md')))
            self.assertNotIn('epub', targets_for(Path('readme.md')))
            entries = menu_entries(Settings())
            self.assertNotIn('pages', entries)
            self.assertIn('spreadsheet_xls', [row[0] for row in entries['ods']])
            self.assertNotIn('spreadsheet_xlsx', [row[0] for row in entries['ods']])

    def test_detect_openoffice_by_metadata_in_renamed_folder(self):
        (self.root / 'version.ini').write_text('[Version]\nProductSource=AOO4117\n')
        office = self.root / 'soffice.exe'
        self.assertTrue(is_openoffice(office))
        self.assertFalse(office_supported(office, '.ods', 'xlsx'))

    def test_detect_custom_registry_path_and_reject_openoffice_without_bridge(self):
        engine = self.root / 'OpenOffice 4/program/soffice.exe'
        engine.parent.mkdir(parents=True)
        engine.touch()
        with patch('muta.engine_discovery.registry_candidates', return_value=[engine]), \
             patch('muta.engine_discovery.shutil.which', return_value=None), \
             patch.dict(os.environ, {'ProgramFiles': str(self.root), 'ProgramFiles(x86)': str(self.root)}):
            self.assertIsNone(host_engine('libreoffice'))
            (engine.parent / 'python.exe').touch()
            self.assertEqual(host_engine('libreoffice'), str(engine))

    def test_engine_archives_are_pinned_and_exclude_office_lock_files(self):
        spec = importlib.util.spec_from_file_location('engine_packages', ROOT / 'scripts/engine_packages.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        source = self.root / 'source'
        for engine in module.ENGINES:
            (source / engine).mkdir(parents=True)
            (source / engine / 'runtime.bin').write_bytes(b'runtime')
            (source / engine / '.~lock.document#').write_bytes(b'lock')
            (source / engine / '__pycache__').mkdir()
            (source / engine / '__pycache__/generated.pyc').write_bytes(b'local cache')
        (source / 'README.md').write_text('License notices')
        (self.root / 'build').mkdir()
        with patch.object(module, 'ROOT', self.root):
            include = module.build_packages(source, self.root / 'packages', '1.2.3')
        import hashlib
        for archive in (self.root / 'packages').glob('*.zip'):
            self.assertIn(hashlib.sha256(archive.read_bytes()).hexdigest(), include.read_text())
            with zipfile.ZipFile(archive) as package:
                self.assertFalse(any('.~lock.' in name for name in package.namelist()))
                self.assertFalse(any('__pycache__' in name for name in package.namelist()))
                self.assertTrue(any(name.endswith('notices.md') for name in package.namelist()))
                for info in package.infolist():
                    if info.filename.endswith('runtime.bin'):
                        self.assertEqual((info.create_version, info.extract_version), (45, 45))
                        self.assertEqual(archive.read_bytes()[info.header_offset + 18:info.header_offset + 26], b'\xff' * 8)
        hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.root / 'packages').glob('*.zip')}
        for path in source.rglob('*'):
            if path.is_file():
                os.utime(path, (1700000000, 1700000000))
        with patch.object(module, 'ROOT', self.root):
            module.build_packages(source, self.root / 'rebuilt', '1.2.3')
        self.assertEqual(hashes, {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.root / 'rebuilt').glob('*.zip')})

    @unittest.skipUnless(OPENOFFICE.is_file() and os.environ.get('MUTA_TEST_OPENOFFICE') == '1', 'Opt-in local OpenOffice integration test')
    def test_real_openoffice_ods_to_xls_pdf_and_markdown_to_doc(self):
        source = self.root / 'Dati è.csv'
        source.write_text('Name,Count\nExample,42\n', encoding='utf-8')
        with patch('muta.service.find_engine', return_value=str(OPENOFFICE)):
            ods = convert(source, 'ods')
            with zipfile.ZipFile(ods) as archive:
                self.assertIn(b'Example', archive.read('content.xml'))
            xls = convert(ods, 'xls')
            self.assertTrue(xls.read_bytes().startswith(bytes.fromhex('d0cf11e0a1b11ae1')))
            self.assertTrue(convert(ods, 'pdf').read_bytes().startswith(b'%PDF'))
            markdown = self.root / 'Note.md'
            markdown.write_text('# OpenOffice\n\n**Example**', encoding='utf-8')
            self.assertTrue(convert(markdown, 'doc').read_bytes().startswith(bytes.fromhex('d0cf11e0a1b11ae1')))
