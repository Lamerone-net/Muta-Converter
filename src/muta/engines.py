"""Adapters for Pillow, LibreOffice and FFmpeg. No command shell involved."""

from __future__ import annotations
from .i18n import tr

import os
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from PIL import Image, ImageOps

from .catalog import Family
from .runtime import bundled_engine, is_portable
from .engine_discovery import host_engine, installer_engine, is_openoffice, office_supported

try:
    import pillow_heif
except ImportError:
    pillow_heif = None
else:
    pillow_heif.register_heif_opener()

Image.init()


class ConversionError(Exception):
    """An actionable conversion failure, safe to show to the user."""


def find_engine(name: str) -> str | None:
    bundled = bundled_engine(name)
    if is_portable():
        return str(bundled) if bundled else None
    variable = {"ffmpeg": "MUTA_FFMPEG", "libreoffice": "MUTA_LIBREOFFICE", "sevenzip": "MUTA_7ZIP"}[name]
    override = os.environ.get(variable)
    if override:
        return str(Path(override).resolve()) if Path(override).is_file() else None
    return installer_engine(name) or (str(bundled) if bundled else None) or host_engine(name)


def diagnostics() -> dict[str, str | None]:
    from PIL import __version__
    return {"pillow": __version__, "libreoffice": find_engine("libreoffice"),
            "ffmpeg": find_engine("ffmpeg"),
            "7zip": find_engine("sevenzip"),
            "heif": tr('disponibile') if pillow_heif else None}


def image_supported(source_ext: str, target: str) -> bool:
    if source_ext.lower() == "svg":
        return target != "svg" and IMAGE_FORMATS[target] in Image.SAVE
    input_format = Image.registered_extensions().get("." + source_ext.lower())
    if target == "svg":
        return input_format in Image.OPEN
    output_format = IMAGE_FORMATS[target]
    return input_format in Image.OPEN and output_format in Image.SAVE


IMAGE_FORMATS = {"jpg": "JPEG", "png": "PNG", "webp": "WEBP", "avif": "AVIF",
                 "gif": "GIF", "bmp": "BMP", "tiff": "TIFF", "ico": "ICO", "pdf": "PDF"}


def convert_image(source: Path, destination: Path, target: str, settings, *, dpi=None) -> None:
    if source.suffix.lower() == ".svg" or target == "svg":
        from .svg import convert_svg
        convert_svg(source, destination, target, settings)
        return
    with Image.open(source) as original:
        if getattr(original, "n_frames", 1) > 1 and not settings.first_frame:
            raise ConversionError(tr("Il file contiene più fotogrammi o pagine. Abilita esplicitamente 'Solo prima pagina/fotogramma' oppure usa un altro convertitore."))
        frame = ImageOps.exif_transpose(original)
        if settings.scale != 100:
            frame = frame.resize((max(1, round(frame.width * settings.scale / 100)),
                                  max(1, round(frame.height * settings.scale / 100))), Image.Resampling.LANCZOS)
        if settings.rotation:
            frame = frame.rotate(-settings.rotation, expand=True)
        if target in {"jpg", "pdf", "bmp"}:
            rgba = frame.convert("RGBA")
            canvas = Image.new("RGB", rgba.size, settings.background)
            canvas.paste(rgba, mask=rgba.getchannel("A"))
            frame = canvas
        elif target == "gif":
            frame = frame.convert("RGBA")
        elif frame.mode not in ("RGB", "RGBA", "L", "LA", "P"):
            frame = frame.convert("RGBA")
        if target == "ico":
            frame = frame.convert("RGBA")
            frame.thumbnail((256, 256), Image.Resampling.LANCZOS)
            canvas = Image.new("RGBA", (256, 256))
            canvas.paste(frame, ((256 - frame.width) // 2, (256 - frame.height) // 2))
            frame = canvas
        # Deliberately omit metadata; orientation has already been applied.
        frame.info.clear()
        options = {"quality": settings.quality} if target in {"jpg", "webp", "avif"} else {}
        if dpi is not None and target in {"jpg", "png", "tiff", "bmp", "pdf"}:
            options["dpi"] = (dpi, dpi)
        frame.save(destination, format=IMAGE_FORMATS[target], **options)


OFFICE_FILTERS = {
    "document": {"doc": "MS Word 97", "docx": "Office Open XML Text", "odt": "writer8",
                 "rtf": "Rich Text Format", "txt": "Text (encoded):UTF8",
                 "pdf": "writer_pdf_Export", "epub": "EPUB"},
    "spreadsheet": {"xls": "MS Excel 97", "xlsx": "Calc MS Excel 2007 XML", "ods": "calc8",
                    "csv": "Text - txt - csv (StarCalc):44,34,76,1", "pdf": "calc_pdf_Export"},
    "presentation": {"ppt": "MS PowerPoint 97", "pptx": "Impress MS PowerPoint 2007 XML",
                     "odp": "impress8", "pdf": "impress_pdf_Export"},
}


def run_process(command: list[str], timeout: int, cwd: Path | None = None) -> str:
    from .processes import run_owned
    try:
        result = run_owned(command, timeout, cwd)
    except subprocess.TimeoutExpired as exc:
        raise ConversionError(tr('Tempo massimo superato ({0} secondi).', timeout)) from exc
    except OSError as exc:
        raise ConversionError(tr('Impossibile avviare il motore: {0}', exc)) from exc
    if result.returncode:
        details = (result.stderr or result.stdout).strip()[-1800:]
        raise ConversionError(tr('Il motore ha restituito un errore ({0}).\n{1}', result.returncode, details))
    return result.stdout


def convert_office(source: Path, destination: Path, target: str, family: Family,
                   executable: str, settings) -> None:
    if is_openoffice(executable):
        if not office_supported(executable, source.suffix, target):
            raise ConversionError(tr('Conversione {0} → {1} non supportata.', source.suffix, target))
        with tempfile.TemporaryDirectory(prefix='muta-office-', dir=destination.parent) as folder:
            root = Path(folder)
            filter_name, _, filter_options = OFFICE_FILTERS[family.name][target].partition(':')
            if target == 'csv':
                filter_options = f'{ord(settings.csv_separator)},34,76,1'
            request = {'executable': executable, 'profile': str(root / 'profile'),
                       'source': str(source), 'destination': str(destination), 'filter': filter_name,
                       'filter_options': filter_options}
            if target == 'pdf':
                request['pdf'] = {'Quality': settings.pdf_quality, 'UseLosslessCompression': settings.pdf_lossless}
            job = root / 'request.json'
            job.write_text(json.dumps(request), encoding='utf-8')
            run_process([str(Path(executable).parent / 'python.exe'),
                         str(Path(__file__).with_name('office_worker.py')), str(job)], settings.timeout)
            if not destination.is_file() or not destination.stat().st_size:
                raise ConversionError(tr('Il motore ha restituito un errore ({0}).\n{1}', 'OpenOffice', source.name))
        return
    # Separate profile also avoids forwarding to an already-open office session.
    with tempfile.TemporaryDirectory(prefix="muta-office-", dir=destination.parent) as folder:
        root = Path(folder)
        out = root / "output"
        out.mkdir()
        output_filter = OFFICE_FILTERS[family.name][target]
        if target == "pdf":
            output_filter += ":" + json.dumps({
                "Quality": {"type": "long", "value": str(settings.pdf_quality)},
                "UseLosslessCompression": {"type": "boolean", "value": str(settings.pdf_lossless).lower()},
            })
        elif target == "csv":
            output_filter = f"Text - txt - csv (StarCalc):{ord(settings.csv_separator)},34,76,1"
        run_process([executable, f"-env:UserInstallation={(root / 'profile').as_uri()}",
                     "--headless", "--nologo", "--nodefault", "--norestore",
                     "--convert-to", f"{target}:{output_filter}",
                     "--outdir", str(out), str(source)], settings.timeout)
        converted = out / f"{source.stem}.{target}"
        if not converted.is_file() or converted.stat().st_size == 0:
            raise ConversionError(tr('LibreOffice non ha prodotto un file. Il formato/versione del documento potrebbe non essere supportato, oppure il file è protetto.'))
        shutil.copyfile(converted, destination)


AUDIO_ARGS = {
    "mp3": ["-c:a", "libmp3lame", "-q:a", "2"],
    "wav": ["-c:a", "pcm_s16le"], "flac": ["-c:a", "flac"],
    "m4a": ["-c:a", "aac", "-b:a", "192k"],
    "ogg": ["-c:a", "libvorbis", "-q:a", "5"],
    "opus": ["-c:a", "libopus", "-b:a", "160k"], "aiff": ["-c:a", "pcm_s16be"],
}


def convert_media(source: Path, destination: Path, target: str, executable: str,
                  settings) -> None:
    args = [executable, "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-i", str(source)]
    if target in AUDIO_ARGS:
        args += ["-map", "0:a:0", "-vn", *AUDIO_ARGS[target]]
        if target in {"m4a", "opus"}:
            args += ["-b:a", f"{settings.audio_bitrate}k"]
    else:
        args += ["-map", "0:v:0", "-sn", "-dn"]
        args += ["-map", "0:a:0?"] if settings.include_audio else ["-an"]
        filters = []
        if settings.scale != 100:
            factor = settings.scale / 100
            filters.append(f"scale=max(2\\,trunc(iw*{factor}/2)*2):max(2\\,trunc(ih*{factor}/2)*2)")
        filters += {0: [], 90: ["transpose=1"], 180: ["hflip", "vflip"], 270: ["transpose=2"]}[settings.rotation]
        filters.append("pad=ceil(iw/2)*2:ceil(ih/2)*2")
        args += ["-vf", ",".join(filters), "-pix_fmt", "yuv420p"]
        if target == "webm":
            args += ["-c:v", "libvpx-vp9", "-crf", str(settings.video_crf), "-b:v", "0", "-c:a", "libopus"]
        else:
            args += ["-c:v", "libx264", "-crf", str(settings.video_crf), "-preset", settings.video_preset, "-c:a", "aac"]
            if target in {"mp4", "mov"}:
                args += ["-movflags", "+faststart"]
        if settings.include_audio:
            args += ["-b:a", f"{settings.audio_bitrate}k"]
    run_process([*args, str(destination)], settings.timeout)
