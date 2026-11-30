"""Host engine discovery and the installer-selected paths. Never installs software."""
import configparser
import os
from pathlib import Path
import shutil

from .runtime import app_dir


def is_openoffice(executable):
    if not executable:
        return False
    path = Path(executable)
    if 'openoffice' in str(path).lower():
        return True
    try:
        return 'ProductSource=AOO' in (path.parent / 'version.ini').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return False


def office_supported(executable, extension, target):
    if not is_openoffice(executable):
        return True
    return extension.lower().lstrip('.') not in {'pages', 'numbers', 'key', 'xlsb'} and target not in {'docx', 'xlsx', 'pptx', 'epub'}


def installer_engine(name):
    config = configparser.ConfigParser(interpolation=None)
    try:
        config.read(app_dir() / 'engines.ini', encoding='utf-8-sig')
        value = config.get('Engines', name, fallback='')
        return str(Path(value)) if value and Path(value).is_file() else None
    except (OSError, UnicodeError, configparser.Error):
        return None


def registry_candidates(name):
    if os.name != 'nt':
        return []
    import winreg
    commands = {'ffmpeg': ('ffmpeg.exe',), 'libreoffice': ('soffice.exe',), 'sevenzip': ('7z.exe',)}[name]
    result = []
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            for command in commands:
                try:
                    with winreg.OpenKey(hive, 'Software\\Microsoft\\Windows\\CurrentVersion\\App Paths\\' + command, 0, winreg.KEY_READ | view) as key:
                        result.append(Path(winreg.QueryValueEx(key, '')[0].strip('"')))
                except OSError:
                    pass
            if name == 'sevenzip':
                try:
                    with winreg.OpenKey(hive, r'Software\7-Zip', 0, winreg.KEY_READ | view) as key:
                        result.append(Path(winreg.QueryValueEx(key, 'Path')[0]) / '7z.exe')
                except OSError:
                    pass
    return result


def host_engine(name):
    commands = {'ffmpeg': ('ffmpeg',), 'libreoffice': ('soffice', 'libreoffice'), 'sevenzip': ('7zz', '7z', '7za')}[name]
    candidates = [Path(found) for command in commands if (found := shutil.which(command))]
    candidates += registry_candidates(name)
    for variable in ('ProgramFiles', 'ProgramFiles(x86)'):
        base = Path(os.environ.get(variable, 'C:/Program Files' if variable == 'ProgramFiles' else 'C:/Program Files (x86)'))
        relatives = {'ffmpeg': ('ffmpeg/bin/ffmpeg.exe', 'FFmpeg/bin/ffmpeg.exe'),
                     'libreoffice': ('LibreOffice/program/soffice.exe', 'OpenOffice 4/program/soffice.exe'),
                     'sevenzip': ('7-Zip/7z.exe',)}[name]
        candidates.extend(base / path for path in relatives)
    if name == 'libreoffice':
        candidates.append(Path('/Applications/LibreOffice.app/Contents/MacOS/soffice'))
        candidates.sort(key=is_openoffice)  # Prefer full LibreOffice format coverage.
    if name == 'ffmpeg':
        candidates.append(Path(os.environ.get('SystemDrive', 'C:') + '/ffmpeg/bin/ffmpeg.exe'))
    return next((str(path) for path in candidates if path.is_file() and
                 (not is_openoffice(path) or (path.parent / 'python.exe').is_file())), None)
