"""Save a finished verdict without ever throwing it away.

Owner decision (28 Nov 2026): a locked or damaged history file used to turn hours of voting into a failed
ticket with no verdict. A save error is now logged, the verdict is marked as not saved, and it is still returned.
Shared by background votes (`core.tribunal.Tribunal`) and the desktop window (`ui.flet_app`).
"""
from __future__ import annotations

from typing import Any, Callable, Iterable, List, Tuple

from core.logging import log_event


def save_verdict_safely(result: Any, stores: Iterable[Tuple[str, Callable[[Any], Any]]],
                        log: Callable[..., Any] = None) -> List[str]:
    """Run each (store name, save function) in turn; return the names of the stores that failed."""
    log = log or log_event
    failed: List[str] = []
    for store, save in stores:
        try:
            save(result)
        except Exception as exc:
            # Mark the verdict first: the error log can fail too (same file, disk full or locked on Windows).
            result.review_triggers.append("verdict_not_saved:" + store.replace(" ", "_"))
            result.reason += f" Not saved to {store} ({type(exc).__name__})."
            failed.append(store)
            try:
                log("verdict_not_saved", {"session_id": getattr(result, "session_id", ""), "store": store,
                                          "error": f"{type(exc).__name__}: {str(exc)[:300]}"}, level="WARN")
            except Exception:
                pass
    return failed
