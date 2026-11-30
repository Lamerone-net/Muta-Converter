"""Stage pinned Windows conversion engines; downloads happen only at build time."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from urllib.request import urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = {
    'libreoffice': ('LibreOffice_26.8.3_Win_x86-64.msi',
        'https://download.documentfoundation.org/libreoffice/stable/26.8.3/win/x86_64/LibreOffice_26.8.3_Win_x86-64.msi',
        '0e6918c273eabbdbbd800ee0dacbbf130a14c13c2e4cec861b06dd59e015bf94'),
    'ffmpeg': ('ffmpeg-9.1-essentials_build.zip',
        'https://github.com/GyanD/codexffmpeg/releases/download/9.1/ffmpeg-9.1-essentials_build.zip',
        'b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd'),
    '7zip': ('7z2606-x64.exe',
        'https://github.com/ip7z/7zip/releases/download/26.06/7z2606-x64.exe',
        '9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec'),
}


def fetch(package):
    filename, url, expected = package
    folder = ROOT / 'build/engine-downloads'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / filename
    if not path.is_file():
        partial = path.with_suffix(path.suffix + '.part')
        try:
            with urlopen(url, timeout=90) as source, partial.open('wb') as output:
                shutil.copyfileobj(source, output)
            partial.replace(path)
        finally:
            partial.unlink(missing_ok=True)
    with path.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    if actual != expected:
        raise ValueError(f'Invalid SHA-256 for {filename}; remove the cached download and retry')
    return path


def stage():
    if os.name != 'nt':
        raise RuntimeError('Windows engine packaging requires Windows')
    destination = ROOT / 'build/engines-windows'
    destination.mkdir(parents=True, exist_ok=True)
    signature = json.dumps(PACKAGES, sort_keys=True)
    stamp = destination / 'manifest.json'
    if stamp.is_file() and stamp.read_text() == signature and all(
            (destination / name / path).is_file() for name, path in
            [('libreoffice', 'program/soffice.com'), ('ffmpeg', 'bin/ffmpeg.exe'), ('7zip', '7z.exe')]):
        finish_runtime(destination)
        return destination
    downloads = {name: fetch(package) for name, package in PACKAGES.items()}
    with tempfile.TemporaryDirectory(prefix='engines-', dir=ROOT / 'build') as temporary:
        work = Path(temporary)
        office = work / 'libreoffice'
        office.mkdir()
        # Administrative extraction only: no installed product, shortcuts or file associations.
        command = subprocess.list2cmdline(['msiexec.exe', '/a', str(downloads['libreoffice']), '/qn',
                                          '/L*v', str(ROOT / 'build/libreoffice-extract.log')])
        # MSI's property parser requires quotes around the value, not the whole assignment.
        command += ' TARGETDIR="' + str(office) + '"'
        subprocess.run(command,
                       check=True, timeout=900, creationflags=subprocess.CREATE_NO_WINDOW)
        if not (office / 'program/soffice.com').is_file():
            raise RuntimeError('LibreOffice administrative image is incomplete')
        # The extraction includes the MSI database; the runtime does not need it.
        for database in office.glob('*.msi'):
            database.unlink()
        with zipfile.ZipFile(downloads['ffmpeg']) as archive:
            for member in archive.infolist():
                path = Path(member.filename)
                if path.is_absolute() or '..' in path.parts:
                    raise ValueError('Unsafe engine archive')
            archive.extractall(work)
        ffmpeg = work / 'ffmpeg-9.1-essentials_build'
        sevenzip = work / '7zip'
        # 7-Zip is needed on the BUILD machine only, never on the target machine.
        extractor = shutil.which('7z') or str(Path(os.environ.get('ProgramFiles', 'C:/Program Files')) / '7-Zip/7z.exe')
        subprocess.run([extractor, 'x', '-y', f'-o{sevenzip}', str(downloads['7zip'])],
                       check=True, timeout=120, stdout=subprocess.DEVNULL,
                       creationflags=subprocess.CREATE_NO_WINDOW)
        for name, folder in [('libreoffice', office), ('ffmpeg', ffmpeg), ('7zip', sevenzip)]:
            shutil.copytree(folder, destination / name, dirs_exist_ok=True)
    finish_runtime(destination)
    stamp.write_text(signature)
    return destination


def finish_runtime(destination):
    # Administrative MSI images keep the redistributable runtime in System64.
    # Private deployment must put those DLLs beside soffice, without touching Windows.
    for library in (destination / 'libreoffice/System64').glob('*.dll'):
        target = destination / 'libreoffice/program' / library.name
        if not target.is_file() or target.stat().st_size != library.stat().st_size:
            shutil.copy2(library, target)
    shutil.copy2(ROOT / 'docs/bundled-engines.md', destination / 'README.md')


if __name__ == '__main__':
    print(stage())
