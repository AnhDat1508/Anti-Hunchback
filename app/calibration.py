import time
import numpy as np
from config import CALIBRATION_DURATION_SECONDS, MIN_CALIBRATION_SAMPLES


class CalibrationManager:
    def __init__(
        self,
        duration=CALIBRATION_DURATION_SECONDS,
        min_samples=MIN_CALIBRATION_SAMPLES,
        clock=time.monotonic,
    ):
        self.duration = duration
        self.min_samples = min_samples
        self.clock = clock
        self.active = False
        self.complete_started_at = None
        self.samples = []
        self.baseline = None

    def is_calibrating(self):
        return self.active and self.baseline is None

    def is_collecting(self):
        return self.complete_started_at is not None

    def elapsed(self):
        if self.complete_started_at is None:
            return 0.0
        return self.clock() - self.complete_started_at

    def remaining(self):
        return max(0.0, self.duration - self.elapsed())

    def sample_count(self):
        return len(self.samples)

    def start(self):
        self.active = True
        self.complete_started_at = None
        self.samples = []
        self.baseline = None

    def update(self, metrics, is_complete_frame):
        if not self.is_calibrating():
            return self.baseline

        if not is_complete_frame:
            self.complete_started_at = None
            self.samples = []
            return self.baseline

        if self.complete_started_at is None:
            self.complete_started_at = self.clock()

        self.samples.append(metrics.copy())
        
        # khi đủ sample thì tạo frame bằng median 
        if self.elapsed() >= self.duration and self.sample_count() >= self.min_samples:
            self.baseline = {
                name: float(np.median([sample[name] for sample in self.samples]))
                for name in self.samples[0]
            }
            self.active = False

        return self.baseline
