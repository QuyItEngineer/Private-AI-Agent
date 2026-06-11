"""
File Watcher — Monitor changes in wiki/ and auto re-index.

Uses watchdog to detect:
  - New file -> index it
  - Modified file -> re-index that file
  - Deleted file -> remove from index

Safe: only reads files and updates index, no dangerous commands.
"""

import time
from pathlib import Path

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileSystemEvent

from config import WIKI_DIR
from indexer import index_single_file, remove_file_from_index


SUPPORTED_EXTENSIONS = {".md", ".docx", ".doc", ".xlsx"}


class WikiChangeHandler(FileSystemEventHandler):
    """Handler for file changes in wiki/."""

    def _is_supported(self, path: str) -> bool:
        return Path(path).suffix.lower() in SUPPORTED_EXTENSIONS

    def on_created(self, event: FileSystemEvent):
        if event.is_directory or not self._is_supported(event.src_path):
            return
        print(f"  [NEW] {event.src_path}")
        try:
            index_single_file(Path(event.src_path))
        except Exception as e:
            print(f"  Error indexing new file: {e}")

    def on_modified(self, event: FileSystemEvent):
        if event.is_directory or not self._is_supported(event.src_path):
            return
        print(f"  [MODIFIED] {event.src_path}")
        try:
            index_single_file(Path(event.src_path))
        except Exception as e:
            print(f"  Error re-indexing: {e}")

    def on_deleted(self, event: FileSystemEvent):
        if event.is_directory or not self._is_supported(event.src_path):
            return
        print(f"  [DELETED] {event.src_path}")
        try:
            remove_file_from_index(Path(event.src_path))
        except Exception as e:
            print(f"  Error removing from index: {e}")


def start_watcher(wiki_dir: Path = WIKI_DIR):
    """
    Start monitoring the wiki/ directory.
    Runs blocking — use in a separate thread or process.
    """
    wiki_dir.mkdir(parents=True, exist_ok=True)

    handler = WikiChangeHandler()
    observer = Observer()
    observer.schedule(handler, str(wiki_dir), recursive=True)
    observer.start()

    print(f"File watcher monitoring: {wiki_dir}/")
    print("  (Ctrl+C to stop)\n")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        print("\nWatcher stopped.")
    observer.join()


if __name__ == "__main__":
    start_watcher()
