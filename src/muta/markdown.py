"""Local Markdown rendering, followed by Writer export for office formats."""
import base64
from html import escape
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt
from PIL import Image, ImageOps

from .catalog import family_for
from .engines import ConversionError, convert_office
from .i18n import tr

MAX_TEXT_BYTES = 8 * 1024 * 1024
MAX_IMAGE_BYTES = 32 * 1024 * 1024
STYLE = """
body { font-family: Arial, sans-serif; line-height: 1.55; color: #20252b;
       max-width: 56rem; margin: 2rem auto; padding: 0 1.5rem; }
h1, h2, h3 { line-height: 1.2; margin-top: 1.4em; }
a { color: #175b9b; }
pre, code { font-family: Consolas, monospace; background: #f1f3f5; }
pre { padding: 1em; white-space: pre-wrap; overflow-wrap: anywhere; }
blockquote { border-left: 3px solid #bac4ce; margin-left: 0; padding-left: 1em; }
table { border-collapse: collapse; margin: 1em 0; }
th, td { border: 1px solid #bac4ce; padding: .4em .7em; text-align: left; }
img { max-width: 100%; height: auto; }
.image-placeholder { color: #68717a; font-style: italic; }
@media print { body { max-width: none; margin: 0; } pre, blockquote { break-inside: avoid; } }
"""


def render_html(source: Path) -> str:
    with source.open('rb') as stream:
        raw = stream.read(MAX_TEXT_BYTES + 1)
    if len(raw) > MAX_TEXT_BYTES:
        raise ConversionError(tr('Markdown troppo grande: massimo 8 MiB.'))
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError as exc:
        raise ConversionError(tr('Salva il file Markdown in UTF-8 prima di convertirlo.')) from exc
    parser = MarkdownIt('commonmark', {'html': False}).enable(['table', 'strikethrough'])
    image_cache = {}
    total_image_bytes = 0
    base = source.resolve().parent

    def image_rule(tokens, index, options, env):
        nonlocal total_image_bytes
        token = tokens[index]
        alt = escape(token.content, quote=True)
        address = urlsplit(token.attrGet('src') or '')
        # Neither Muta nor Writer should fetch remote resources during conversion.
        if address.scheme or address.netloc or not address.path:
            return '<span class="image-placeholder">[' + alt + ']</span>'
        path = (base / unquote(address.path)).resolve()
        if not path.is_relative_to(base):
            raise ConversionError(tr('Le immagini Markdown devono trovarsi nella cartella del documento o nelle sue sottocartelle.'))
        if path not in image_cache:
            try:
                with path.open('rb') as stream:
                    data = stream.read(MAX_IMAGE_BYTES + 1)
                if len(data) > MAX_IMAGE_BYTES:
                    raise ValueError('Image too large')
                with Image.open(BytesIO(data)) as image:
                    if image.width * image.height > 40_000_000 or getattr(image, 'n_frames', 1) != 1:
                        raise ValueError('Only static images up to 40 million pixels are supported')
                    frame = ImageOps.exif_transpose(image).convert('RGBA')
                    frame.info.clear()
                    output = BytesIO()
                    frame.save(output, format='PNG')
                    encoded = output.getvalue()
                image_cache[path] = 'data:image/png;base64,' + base64.b64encode(encoded).decode('ascii')
            except (OSError, ValueError, Image.DecompressionBombError) as exc:
                raise ConversionError(tr('Immagine Markdown non leggibile o non supportata: {0}', path.name)) from exc
        total_image_bytes += len(image_cache[path])
        if total_image_bytes > MAX_IMAGE_BYTES:
            raise ConversionError(tr('Immagine Markdown non leggibile o non supportata: {0}', path.name))
        return '<img src="' + image_cache[path] + '" alt="' + alt + '">'

    parser.renderer.rules['image'] = image_rule
    body = parser.render(text)
    return ('<!DOCTYPE html>\n<html><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>' + escape(source.stem) + '</title><style>' + STYLE + '</style></head>\n'
            '<body>\n' + body + '</body></html>\n')


def convert_markdown(source, destination, target, executable, options):
    html = render_html(source)
    if target == 'html':
        destination.write_text(html, encoding='utf-8')
        return
    intermediate = destination.parent / 'markdown-source.html'
    intermediate.write_text(html, encoding='utf-8')
    convert_office(intermediate, destination, target, family_for('.doc'), executable, options)
