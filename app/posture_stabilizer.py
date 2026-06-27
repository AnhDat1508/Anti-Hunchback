import time
from collections import deque

from config import (
    MISSING_STATUS_GRACE_SECONDS,
    STATUS_DOMINANCE_RATIO,
    STATUS_STABILIZATION_WINDOW_SECONDS,
)


POSTURE_STATUSES = {"GOOD", "BAD_POSTURE"}
MISSING_STATUSES = {"PARTIAL", "NO_PERSON"}


class PostureStabilizer:

    def __init__(
        self,
        window_seconds=STATUS_STABILIZATION_WINDOW_SECONDS,
        dominance_ratio=STATUS_DOMINANCE_RATIO,
        missing_grace_seconds=MISSING_STATUS_GRACE_SECONDS,
        clock=time.monotonic,
    ):
        self.window_seconds = window_seconds
        self.dominance_ratio = dominance_ratio
        self.missing_grace_seconds = missing_grace_seconds
        self.clock = clock
        self.stable_status = None # output for alert/UI/...
        self.samples = deque()
        self.missing_since = None

    def update(self, raw_status):
        now = self.clock()

        if self.stable_status is None:
            self._set_stable(raw_status, now)
            return self.stable_status

        if raw_status == "CALIBRATING": 
            self._set_stable(raw_status, now)
            return self.stable_status

        if raw_status in MISSING_STATUSES:
            self._trim_samples(now)
            if self.missing_since is None:
                self.missing_since = now
            elif now - self.missing_since >= self.missing_grace_seconds:
                self._set_stable(raw_status, now)
            return self.stable_status

        self.missing_since = None

        if self.stable_status not in POSTURE_STATUSES: #immediately back in good/bad
            self._set_stable(raw_status, now)
            return self.stable_status

        self.samples.append((now, raw_status))
        has_full_window = self._has_full_window(now)
        self._trim_samples(now)

        if not has_full_window:
            return self.stable_status

        posture_samples = [
            status for _, status in self.samples if status in POSTURE_STATUSES
        ]

        bad_ratio = posture_samples.count("BAD_POSTURE") / len(posture_samples)
        good_ratio = posture_samples.count("GOOD") / len(posture_samples)

        if self.stable_status == "GOOD" and bad_ratio >= self.dominance_ratio:
            self._set_stable("BAD_POSTURE", now)
        elif self.stable_status == "BAD_POSTURE" and good_ratio >= self.dominance_ratio:
            self._set_stable("GOOD", now)

        return self.stable_status

    def _has_full_window(self, now): 
        return (
            bool(self.samples)
            and now - self.samples[0][0] >= self.window_seconds - 1e-9
        )

    def _trim_samples(self, now):
        cutoff = now - self.window_seconds
        while self.samples and self.samples[0][0] < cutoff:
            self.samples.popleft()

    def _set_stable(self, status, now):
        self.stable_status = status
        self.samples.clear()
        if status in POSTURE_STATUSES:
            self.samples.append((now, status))
        self.missing_since = None
