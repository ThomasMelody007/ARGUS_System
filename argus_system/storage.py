"""Read-only bounded storage analysis."""
import os
from pathlib import Path
import stat

def is_link(path):
    try:
        info = path.lstat()
        return path.is_symlink() or bool(getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))
    except OSError:
        return True

def scan_folder(path, limit=150000, cancelled=lambda: False):
    root = Path(path).resolve()
    if not root.is_dir() or limit < 1:
        raise ValueError("Choose a valid directory.")
    sizes = {}
    seen = 0
    errors = 0
    def error(_):
        nonlocal errors
        errors += 1
    def result(truncated=False):
        return {"sizes": sorted(sizes.items(), key=lambda pair: -pair[1]), "files": seen, "errors": errors, "truncated": truncated}
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=error):
        dirs[:] = [d for d in dirs if not is_link(Path(directory) / d)]
        parts = Path(directory).relative_to(root).parts
        group = parts[0] if parts else "(files in root)"
        for filename in files:
            if cancelled() or seen >= limit:
                return result(True)
            file = Path(directory) / filename
            if is_link(file):
                continue
            try:
                sizes[group] = sizes.get(group, 0) + file.stat().st_size
            except OSError:
                errors += 1
            seen += 1
        if cancelled():
            return result(True)
    return result()
