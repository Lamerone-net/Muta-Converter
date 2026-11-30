"""Create versioned, executable-preserving release archives."""
from pathlib import Path
import platform
import shutil
import sys
import zipfile
from release import current_version

root = Path(__file__).resolve().parents[1]
output = root / 'build/release'
output.mkdir(parents=True, exist_ok=True)
version = current_version()
system = {'win32': 'Windows', 'darwin': 'macOS'}.get(sys.platform, 'Linux')
base = output / f'Muta-{version}-{system}-{platform.machine()}'
if sys.platform == 'win32':
    archive = shutil.make_archive(str(base) + '-Portable', 'zip', root / 'dist', 'Muta')
    with zipfile.ZipFile(archive, 'a', compression=zipfile.ZIP_DEFLATED) as portable:
        portable.writestr('Muta/portable.ini', '[Muta]\nPortable=1\n')
    installer = root / f'dist/installer/Muta-{version}-Setup.exe'
    if installer.is_file():
        shutil.copy2(installer, output / installer.name)
        # Versions <= 0.1.3 discover updates by this exact legacy filename.
        shutil.copy2(installer, output / f'Muta-Converter-{version}-Setup.exe')
        for package in (root / 'dist/installer').glob(f'Muta-{version}-Engine-*-Windows-x64.zip'):
            shutil.copy2(package, output / package.name)
else:
    folder = 'Muta.app' if sys.platform == 'darwin' else 'Muta'
    shutil.make_archive(str(base), 'gztar', root / 'dist', folder)
print(output)
