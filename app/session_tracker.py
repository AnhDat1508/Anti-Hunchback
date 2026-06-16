import json
import os
import time
from datetime import datetime, timezone


DEFAULT_HISTORY_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "session_history.json",
)


def _utc_now():
    return datetime.now(timezone.utc)


def _round_seconds(value):
    return round(float(value), 3)


class SessionTracker:
    def __init__(
        self,
        history_path=DEFAULT_HISTORY_PATH,
        clock=time.monotonic,
        wall_clock=_utc_now,
    ):
        self.history_path = history_path
        self.clock = clock
        self.wall_clock = wall_clock
        self.started_at_seconds = self.clock()
        self.last_update_at = self.started_at_seconds
        self.started_at = self.wall_clock().isoformat()
        self.last_status = None
        self.status_durations = {}
        self.alert_count = 0
        self.finished = False
        self.summary = None

    def update(self, posture_status, alert=None):
        if self.finished:
            return self.summary

        now = self.clock()
        self._record_elapsed(now)
        self.last_status = posture_status
        self.last_update_at = now

        if alert is not None:
            self.alert_count = max(
                self.alert_count,
                int(alert.get("alert_count", 0)),
            )

        return self.current_summary(now=now, ended_at=None)

    def finish(self):
        if self.finished:
            return self.summary

        now = self.clock()
        self._record_elapsed(now)
        ended_at = self.wall_clock().isoformat()
        self.summary = self.current_summary(now=now, ended_at=ended_at)
        self._append_history(self.summary)
        self.finished = True
        return self.summary

    def current_summary(self, now=None, ended_at=None):
        now = self.clock() if now is None else now
        total_seconds = max(0.0, now - self.started_at_seconds)
        good_seconds = self.status_durations.get("GOOD", 0.0)
        bad_seconds = self.status_durations.get("BAD_POSTURE", 0.0)
        classified_seconds = good_seconds + bad_seconds

        return {
            "started_at": self.started_at,
            "ended_at": ended_at,
            "duration_seconds": _round_seconds(total_seconds),
            "good_posture_seconds": _round_seconds(good_seconds),
            "bad_posture_seconds": _round_seconds(bad_seconds),
            "classified_seconds": _round_seconds(classified_seconds),
            "good_ratio": self._ratio(good_seconds, classified_seconds),
            "bad_ratio": self._ratio(bad_seconds, classified_seconds),
            "alert_count": self.alert_count,
            "status_durations": {
                status: _round_seconds(seconds)
                for status, seconds in sorted(self.status_durations.items())
                if seconds > 0.0
            },
        }

    def _record_elapsed(self, now):
        if self.last_status is None:
            return

        elapsed = max(0.0, now - self.last_update_at)
        self.status_durations[self.last_status] = (
            self.status_durations.get(self.last_status, 0.0) + elapsed
        )

    def _append_history(self, summary):
        history = self._load_history()
        history.append(summary)

        history_dir = os.path.dirname(self.history_path)
        if history_dir:
            os.makedirs(history_dir, exist_ok=True)

        with open(self.history_path, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2)

    def _load_history(self):
        if not os.path.exists(self.history_path):
            return []

        with open(self.history_path, "r", encoding="utf-8") as f:
            content = f.read().strip()

        if not content:
            return []

        history = json.loads(content)
        if not isinstance(history, list):
            raise ValueError("Session history must be a JSON list.")

        return history

    def _ratio(self, value, total):
        if total <= 0.0:
            return None
        return round(float(value) / float(total), 4)
