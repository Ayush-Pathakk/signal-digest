"""Bounded, public-safe run telemetry. Never record prompts, credentials or recipient details."""
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
from threading import Lock
from time import monotonic

_lock = Lock()
_run = None
_started = 0


def start_run(edition, mode="fresh"):
    global _run, _started
    with _lock:
        _started = monotonic()
        _run = {"schema_version": 1, "edition": edition, "mode": mode,
                "started_at": datetime.now(timezone.utc).isoformat(),
                "feeds": {}, "models": [], "scouts": {}, "stages": {},
                "delivery": "not_attempted"}


def record(kind, name, **metrics):
    with _lock:
        if _run is None:
            return
        if kind == "models":
            _run[kind].append({"name": name, **metrics})
        else:
            _run[kind][name] = metrics


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def finish(path, status, digest=None, issues=()):
    with _lock:
        if _run is None:
            raise RuntimeError("Run telemetry was not initialized")
        report = dict(_run)
        report.update(status=status, finished_at=datetime.now(timezone.utc).isoformat(),
                      duration_seconds=round(monotonic() - _started, 2), issues=list(issues))
        if digest is not None:
            report.update(published_edition=digest.edition, stories=len(digest.stories),
                          editorial=len(digest.email_stories()),
                          developing=sum(s.status == "developing" for s in digest.stories),
                          evergreen=sum(s.coverage == "evergreen" for s in digest.stories),
                          desks=dict(Counter(s.category for s in digest.stories)))
        # The dashboard distinguishes no measurement from zero.
        report["source_count"] = len(report["feeds"])
        report["available_sources"] = sum(s["ok"] for s in report["feeds"].values())
        report["model_calls"] = len(report["models"])
        report["model_failures"] = sum(not s["ok"] for s in report["models"])
        atomic_json(path, report)
        return report


def set_delivery(path, state):
    path = Path(path)
    if not path.exists():
        return
    health = json.loads(path.read_text(encoding="utf-8"))
    health["delivery"] = state
    health["delivery_updated_at"] = datetime.now(timezone.utc).isoformat()
    atomic_json(path, health)
