"""Create separately downloadable, hash-pinned engine archives for Windows setup."""
import hashlib
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ENGINES = ('libreoffice', 'ffmpeg', '7zip')


def archive_info(name):
    # Local and CI installers must pin identical archives, regardless of checkout
    # time, MSI extraction timestamps, host permissions or native line endings.
    info = zipfile.ZipInfo(name, date_time=(2000, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    return info


def build_packages(source, output, version):
    output.mkdir(parents=True, exist_ok=True)
    definitions = []
    for index, engine in enumerate(ENGINES):
        name = f'Muta-{version}-Engine-{engine}-Windows-x64.zip'
        archive = output / name
        size = 0
        with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as package:
            for path in sorted((source / engine).rglob('*')):
                if not path.is_file() or path.name.startswith('.~lock.'):
                    continue
                if path.is_symlink():
                    raise ValueError(f'Engine symlinks are not supported: {path}')
                info = archive_info(path.relative_to(source).as_posix())
                with path.open('rb') as original, package.open(info, 'w', force_zip64=True) as entry:
                    shutil.copyfileobj(original, entry)
                size += path.stat().st_size
            notice = source / 'README.md'
            data = notice.read_text(encoding='utf-8').encode('utf-8')
            package.writestr(archive_info(f'{engine}/Muta-engine-notices.md'), data)
            size += len(data)
        with archive.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        definitions += [f'#define Engine{index}File "{name}"', f'#define Engine{index}Hash "{digest}"',
                        f'#define Engine{index}Size {size}',
                        f'#define Engine{index}DownloadMiB "{archive.stat().st_size / 1048576:.1f}"']
        print(f'{engine}: {archive.stat().st_size / 1048576:.1f} MiB', flush=True)
    include = ROOT / 'build/engine-packages.iss'
    include.write_text('\n'.join(definitions) + '\n', encoding='utf-8')
    return include


if __name__ == '__main__':
    from bundle_windows import stage
    from release import current_version
    build_packages(stage(), ROOT / 'dist/installer', current_version())
