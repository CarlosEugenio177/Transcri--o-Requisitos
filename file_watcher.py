import logging
import time
from collections.abc import Callable
from pathlib import Path

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer


class Mp4EventHandler(FileSystemEventHandler):
    def __init__(self, callback: Callable[[Path], None]) -> None:
        self.callback = callback
        self.logger = logging.getLogger("file_watcher")
        self.recent_events: dict[str, float] = {}
        self.cooldown_seconds = 3.0

    def on_created(self, event: FileSystemEvent) -> None:
        self._handle_event(event)

    def on_moved(self, event: FileSystemEvent) -> None:
        self._handle_event(event)

    def on_modified(self, event: FileSystemEvent) -> None:
        self._handle_event(event)

    def _handle_event(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            return

        candidate = getattr(event, "dest_path", None) or event.src_path
        path = Path(candidate)
        if path.suffix.lower() != ".mp4":
            return

        now = time.monotonic()
        last_seen = self.recent_events.get(str(path))
        if last_seen and now - last_seen < self.cooldown_seconds:
            self.logger.info("Ignoring duplicated watcher event for %s", path.name)
            return

        self.recent_events[str(path)] = now
        self.logger.info("Detected new file event: %s", path.name)
        self.callback(path)


def start_watcher(input_dir: Path, callback: Callable[[Path], None]) -> None:
    logger = logging.getLogger("file_watcher")
    event_handler = Mp4EventHandler(callback)
    observer = Observer()
    observer.schedule(event_handler, str(input_dir), recursive=False)
    observer.start()

    logger.info("Watching directory: %s", input_dir)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Stopping watcher")
        observer.stop()
    observer.join()
