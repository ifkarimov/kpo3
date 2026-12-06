'''Правила проверки Python-файла и ZIP-проекта'''
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
from zlib import error as CompressionError


MAX_SOURCE_SIZE = 512 * 1024


def check_source(name: str, content: bytes) -> tuple[bool, str]:
    if len(content) > MAX_SOURCE_SIZE:
        return False, 'Размер исходного файла превышает 512 КиБ'
    try:
        source = content.decode('utf-8-sig')
    except UnicodeDecodeError:
        return False, 'Исходный файл должен быть в кодировке UTF-8'
    if '\x00' in source:
        return False, 'В исходном файле есть нулевой байт'
    for line in source.splitlines():
        line = line.strip()
        if line and not line.startswith('#'):
            return True, f'Найден непустой исходный файл {name}'
    return False, f'В файле {name} нет строк кода'


def check_archive(content: bytes) -> tuple[bool, str]:
    try:
        with ZipFile(BytesIO(content)) as archive:
            entries = []
            for entry in archive.infolist():
                path = PurePosixPath(entry.filename)
                if not entry.is_dir() and not path.is_absolute() and '..' not in path.parts and '__MACOSX' not in path.parts and path.name != '.DS_Store':
                    entries.append((path, entry))
            roots = {path.parts[0] for path, _ in entries if path.parts}
            wrapped = len(roots) == 1 and all(len(path.parts) > 1 for path, _ in entries)
            depth = 2 if wrapped else 1
            for name in ('main.py', '__main__.py'):
                for path, entry in entries:
                    if len(path.parts) != depth or path.name != name:
                        continue
                    if entry.flag_bits & 1 or entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
                        return False, 'Точка входа зашифрована или использует неподдерживаемое сжатие'
                    if entry.file_size > MAX_SOURCE_SIZE:
                        return False, 'Размер точки входа превышает 512 КиБ'
                    with archive.open(entry) as file:
                        return check_source(str(path), file.read(MAX_SOURCE_SIZE + 1))
    except (BadZipFile, EOFError, ValueError, CompressionError, NotImplementedError):
        return False, 'Не удалось прочитать ZIP-архив'
    return False, 'В корне проекта нет main.py или __main__.py'


def check_file(filename: str, content: bytes) -> tuple[bool, str]:
    if not content:
        return False, 'Загружен пустой файл'
    extension = PurePosixPath(filename).suffix.lower()
    if extension == '.py':
        return check_source(filename, content)
    if extension == '.zip':
        return check_archive(content)
    return False, 'Ожидается Python-файл или ZIP-архив с проектом'
