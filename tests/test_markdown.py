from dataclasses import replace
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from PIL import Image

from muta.engines import ConversionError, find_engine
from muta.i18n import set_language
from muta.integration import menu_entries
from muta.markdown import render_html
from muta.service import convert, targets_for
from muta.settings import Settings, load_settings, save_settings

ROOT = Path(__file__).resolve().parents[1]
TEMP_ROOT = ROOT / '.test-output'
TEMP_ROOT.mkdir(exist_ok=True)
BUNDLED_OFFICE = ROOT / 'build/engines-windows/libreoffice/program/soffice.com'
OFFICE = str(BUNDLED_OFFICE) if BUNDLED_OFFICE.is_file() else find_engine('libreoffice')
SAMPLE = '''# Muta Markdown

A **bold** paragraph with *emphasis* and [a link](https://example.com).

- First item
- Second item

| Name | Count |
| --- | --- |
| Example | 42 |

```python
print("Hello")
```

> A quoted paragraph.
'''


class MarkdownTests(unittest.TestCase):
    def setUp(self):
        set_language('en')
        self.temporary = tempfile.TemporaryDirectory(dir=TEMP_ROOT)
        self.root = Path(self.temporary.name)
        self.source = self.root / 'Example.md'
        self.source.write_text(SAMPLE, encoding='utf-8')

    def tearDown(self):
        self.temporary.cleanup()
        set_language('it')

    def test_html_preserves_structure_without_office_and_does_not_overwrite(self):
        original = self.source.read_bytes()
        with patch('muta.service.find_engine', return_value=None):
            self.assertEqual(targets_for(self.source), ['html'])
            output = convert(self.source, 'html')
            again = convert(self.source, 'html')
        html = output.read_text(encoding='utf-8')
        for fragment in ('<!DOCTYPE html>', '<h1>Muta Markdown</h1>', '<strong>bold</strong>',
                         '<em>emphasis</em>', '<table>', '<li>First item</li>', '<pre><code', '<blockquote>'):
            self.assertIn(fragment, html)
        self.assertNotEqual(output, again)
        self.assertEqual(self.source.read_bytes(), original)

    def test_menu_only_offers_available_markdown_outputs(self):
        with patch('muta.integration.find_engine', return_value=None):
            entries = menu_entries(Settings())
            for extension in ('md', 'markdown'):
                self.assertEqual([row[0] for row in entries[extension]], ['markdown_html'])
        with patch('muta.integration.find_engine', return_value='office'):
            self.assertIn('markdown_doc', [row[0] for row in menu_entries(Settings())['md']])

    def test_raw_html_and_remote_images_do_not_execute_or_fetch(self):
        self.source.write_text('<script>alert(1)</script>\n\n![Remote](https://example.invalid/private.png)\n\n[x](javascript:alert(1))', encoding='utf-8')
        html = render_html(self.source)
        self.assertNotIn('<script>', html)
        self.assertIn('&lt;script&gt;', html)
        self.assertNotIn('<img', html)
        self.assertNotIn('href="javascript:', html)
        self.assertIn('[Remote]', html)

    def test_local_images_are_embedded_and_parent_paths_rejected(self):
        Image.new('RGB', (10, 10), 'red').save(self.root / 'image.png')
        self.source.write_text('![Picture](image.png)', encoding='utf-8')
        self.assertIn('src="data:image/png;base64,', render_html(self.source))
        self.source.write_text('![Outside](../outside.png)', encoding='utf-8')
        with self.assertRaises(ConversionError):
            render_html(self.source)
        self.source.write_text('![Missing](missing.png)', encoding='utf-8')
        with self.assertRaises(ConversionError):
            convert(self.source, 'html')
        self.assertFalse(self.source.with_suffix('.html').exists())

    def test_repeated_images_respect_total_output_limit(self):
        Image.new('RGB', (10, 10), 'red').save(self.root / 'image.png')
        self.source.write_text('![Picture](image.png)\n' * 20, encoding='utf-8')
        with patch('muta.markdown.MAX_IMAGE_BYTES', 500), self.assertRaises(ConversionError):
            render_html(self.source)

    def test_utf8_bom_and_invalid_encoding(self):
        self.source.write_text('# Caffè ☕', encoding='utf-8-sig')
        self.assertIn('Caffè ☕', render_html(self.source))
        self.source.write_bytes(b'\xff\xfeinvalid')
        with self.assertRaises(ConversionError):
            render_html(self.source)

    def test_existing_settings_gain_markdown_without_changing_presets(self):
        with patch.dict(os.environ, {'MUTA_CONFIG_DIR': str(self.root)}):
            settings = Settings()
            settings.presets = [p for p in settings.presets if p.family != 'markdown']
            settings.preset('image_jpg').options = replace(settings.preset('image_jpg').options, quality=73)
            settings.presets[0].name = 'My preset'
            save_settings(settings)
            path = self.root / 'settings.json'
            data = json.loads(path.read_text(encoding='utf-8'))
            data['version'] = 3
            path.write_text(json.dumps(data), encoding='utf-8')
            loaded = load_settings()
            self.assertEqual(loaded.presets[0].name, 'My preset')
            self.assertEqual(loaded.preset('image_jpg').options.quality, 73)
            self.assertEqual(len([p for p in loaded.presets if p.family == 'markdown']), 8)
            save_settings(loaded)
            self.assertEqual(len(load_settings().presets), len(loaded.presets))

    @unittest.skipUnless(OFFICE, 'LibreOffice is not available')
    def test_real_office_exports_preserve_text_and_formats(self):
        with patch('muta.service.find_engine', return_value=OFFICE):
            for target in ('doc', 'docx', 'odt', 'rtf', 'txt', 'pdf', 'epub'):
                with self.subTest(target=target):
                    output = convert(self.source, target)
                    self.assertGreater(output.stat().st_size, 30)
                    if target == 'doc':
                        self.assertTrue(output.read_bytes().startswith(bytes.fromhex('d0cf11e0a1b11ae1')))
                    elif target in ('docx', 'odt', 'epub'):
                        with zipfile.ZipFile(output) as archive:
                            contents = b''.join(archive.read(name) for name in archive.namelist() if name.endswith(('.xml', '.xhtml')))
                            self.assertIn(b'Muta Markdown', contents)
                    elif target == 'pdf':
                        self.assertTrue(output.read_bytes().startswith(b'%PDF'))
                    elif target == 'txt':
                        self.assertIn('Muta Markdown', output.read_text(encoding='utf-8-sig'))
                    elif target == 'rtf':
                        self.assertTrue(output.read_bytes().startswith(b'{\\rtf'))
