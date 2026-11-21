"""One bounded background read at a time. Never calls Tk from a worker."""
import queue
import threading


class SingleFlight:
    def __init__(self, read, *, finish_on_exit=False):
        self.read = read
        self.finish_on_exit = finish_on_exit
        self.results = queue.Queue(maxsize=1)
        self.busy = False
        self.closed = threading.Event()
        self.thread = None

    def request(self):
        if self.busy or self.closed.is_set():
            return False
        self.busy = True

        def work():
            try:
                result = (self.read(), None)
            except Exception as error:
                result = (None, f"{type(error).__name__}: {error}")
            if not self.closed.is_set():
                self.results.put_nowait(result)

        self.thread = threading.Thread(target=work, name="JHK-worker", daemon=not self.finish_on_exit)
        try:
            self.thread.start()
        except Exception:
            self.busy = False
            raise
        return True

    def take(self):
        try:
            result = self.results.get_nowait()
        except queue.Empty:
            return None
        self.busy = False
        return result

    def close(self):
        # An API in flight cannot safely be interrupted. It never blocks app exit.
        self.closed.set()
