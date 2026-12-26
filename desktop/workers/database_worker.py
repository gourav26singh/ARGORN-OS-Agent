"""Run database operations without blocking the desktop event loop."""

from PySide6.QtCore import QObject, QThread, Signal, Slot


DATABASE_RECOVERY = (
    "Check MySQL is running and configure DB_HOST, DB_PORT, DB_NAME, DB_USER "
    "and DB_PASSWORD, then run `python -m alembic upgrade head` and restart AURIC."
)


def database_error_message(error):
    """Only expose the database API's explicitly safe errors."""
    try:
        from memory.database import DatabaseUnavailable
    except ImportError:
        DatabaseUnavailable = ()
    if isinstance(error, DatabaseUnavailable):
        return str(error)
    return "MySQL operation failed. " + DATABASE_RECOVERY


class _Operation(QObject):
    succeeded = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, operation):
        super().__init__()
        self.operation = operation

    @Slot()
    def run(self):
        try:
            self.succeeded.emit(self.operation())
        except Exception as error:
            self.failed.emit(database_error_message(error))
        finally:
            self.finished.emit()


class DatabaseWorker(QObject):
    """One operation at a time, with callbacks delivered on the UI thread."""

    settled = Signal()
    _running = set()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._thread = None
        self._worker = None
        self._success = None
        self._failure = None

    @property
    def busy(self):
        return self._thread is not None

    def start(self, operation, success, failure):
        if self.busy:
            return False
        self._success = success
        self._failure = failure
        self._thread = QThread()
        self._worker = _Operation(operation)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.succeeded.connect(self._on_success)
        self._worker.failed.connect(self._on_failure)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._on_finished)
        self._thread.finished.connect(self._thread.deleteLater)
        self._running.add(self)
        self._thread.start()
        return True

    @Slot(object)
    def _on_success(self, result):
        self._success(result)

    @Slot(str)
    def _on_failure(self, message):
        self._failure(message)

    @Slot()
    def _on_finished(self):
        self._thread = None
        self._worker = None
        self._success = self._failure = None
        self._running.discard(self)
        self.settled.emit()

    @classmethod
    def wait_for_all(cls):
        """Drain operations after the event loop exits, before disposing the DB."""
        for runner in tuple(cls._running):
            if runner._thread is not None:
                # quit() is thread-safe; queued UI delivery may have stopped.
                runner._thread.quit()
                runner._thread.wait()
