import threading
from pathlib import Path


class GraphRuntime:
    def __init__(self) -> None:
        self.graph = None
        self._context = None
        self.lock = threading.Lock()

    def start(self) -> None:
        from langgraph.checkpoint.sqlite import SqliteSaver

        from app.core.config import get_settings
        from app.graph.workflow import build_graph

        path = Path(get_settings().checkpoint_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._context = SqliteSaver.from_conn_string(str(path))
        saver = self._context.__enter__()
        if hasattr(saver, "setup"):
            saver.setup()
        self.graph = build_graph(saver)

    def stop(self) -> None:
        if self._context is not None:
            self._context.__exit__(None, None, None)
            self._context = None
        self.graph = None


runtime = GraphRuntime()
