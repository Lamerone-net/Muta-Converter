"""Create separately downloadable, hash-pinned engine archives for Windows setup."""
import hashlib
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ENGINES = ('libreoffice', 'ffmpeg', '7zip')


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
                package.write(path, path.relative_to(source).as_posix())
                size += path.stat().st_size
            notice = source / 'README.md'
            package.write(notice, f'{engine}/Muta-engine-notices.md')
            size += notice.stat().st_size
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
