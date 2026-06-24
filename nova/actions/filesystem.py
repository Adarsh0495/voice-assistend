import os
import shutil
from pathlib import Path

def find_files(directory: str, extension: str) -> list[str]:
    """Finds all files in directory matching an extension (e.g. '.java')."""
    path = Path(directory)
    if not path.is_absolute():
        path = path.resolve()
    
    # Ensure extension starts with a dot if not empty
    if extension and not extension.startswith('.'):
        extension = f".{extension}"
        
    found = []
    for root, _, files in os.walk(path):
        # Skip common heavy files/folders
        if any(ignored in root for ignored in [".git", "node_modules", "target", ".gradle", "build"]):
            continue
        for file in files:
            if file.endswith(extension):
                found.append(os.path.join(root, file))
    return found

def search_in_files(directory: str, query: str) -> list[dict]:
    """Searches file contents in the directory for a matching query string."""
    path = Path(directory)
    results = []
    for root, _, files in os.walk(path):
        if any(ignored in root for ignored in [".git", "node_modules", "target", ".gradle", "build"]):
            continue
        for file in files:
            full_path = os.path.join(root, file)
            try:
                with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
                    for line_num, line in enumerate(f, 1):
                        if query in line:
                            results.append({
                                "file": full_path,
                                "line": line_num,
                                "content": line.strip()
                            })
            except Exception:
                continue
    return results[:50] # Limit to 50 results

def create_file(file_path: str, content: str = "") -> str:
    """Creates a new file with content."""
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    return f"Created file at {file_path}"

def read_file_content(file_path: str) -> str:
    """Reads the content of a file."""
    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        return f.read()

def create_folder(folder_path: str) -> str:
    """Creates a folder/directory recursively."""
    path = Path(folder_path)
    path.mkdir(parents=True, exist_ok=True)
    return f"Created folder at {folder_path}"

def delete_file_or_folder(path: str) -> str:
    """Deletes a file or directory recursively."""
    p = Path(path)
    if not p.exists():
        return f"Path does not exist: {path}"
    if p.is_dir():
        shutil.rmtree(p)
        return f"Deleted folder at {path}"
    else:
        p.unlink()
        return f"Deleted file at {path}"

def move_path(src: str, dst: str) -> str:
    """Moves a file or folder to a new destination."""
    src_p = Path(src)
    dst_p = Path(dst)
    if not src_p.exists():
        return f"Source path does not exist: {src}"
    dst_p.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src_p), str(dst_p))
    return f"Moved {src} to {dst}"

def rename_path(src: str, new_name: str) -> str:
    """Renames a file or folder in its current directory."""
    src_p = Path(src)
    if not src_p.exists():
        return f"Source path does not exist: {src}"
    dst_p = src_p.parent / new_name
    src_p.rename(dst_p)
    return f"Renamed {src} to {new_name}"

def show_largest_files(directory: str, limit: int = 10) -> list[dict]:
    """Retrieves the largest files in the given directory."""
    path = Path(directory)
    file_list = []
    for root, _, files in os.walk(path):
        if any(ignored in root for ignored in [".git", "node_modules", "target", ".gradle", "build"]):
            continue
        for file in files:
            full_path = os.path.join(root, file)
            try:
                size = os.path.getsize(full_path)
                file_list.append({"file": full_path, "size_bytes": size})
            except Exception:
                continue
    file_list.sort(key=lambda x: x["size_bytes"], reverse=True)
    return file_list[:limit]
