import sys
import time

import numpy as np

from config import (
    ALERT_AFTER_SECONDS,
    ALERT_REPEAT_SECONDS,
    SOUND_ALERT_ENABLED,
    SOUND_ALERT_DURATION_SECONDS,
    SOUND_ALERT_FREQUENCY,
    SOUND_ALERT_SAMPLE_RATE,
    SOUND_ALERT_VOLUME,
    SOUND_DEVICE_INDEX,
)


def print_alert(alert):
    print(
        f"[ALERT] Bad posture detected for "
        f"{alert['bad_elapsed']:.1f} seconds."
    )

def play_alert_sound(
    frequency=SOUND_ALERT_FREQUENCY,
    duration_seconds=SOUND_ALERT_DURATION_SECONDS,
    volume=SOUND_ALERT_VOLUME,
    sample_rate=SOUND_ALERT_SAMPLE_RATE,
    device_index=SOUND_DEVICE_INDEX,
):
    try:
        import sounddevice as sd

        sample_count = max(
            1,
            int(sample_rate * duration_seconds),
        )
        t = np.linspace(
            0,
            duration_seconds,
            sample_count,
            endpoint=False,
        )
        wave = volume * np.sin(2 * np.pi * frequency * t)

        fade_count = min(int(sample_rate * 0.01), sample_count // 2)
        if fade_count > 0:
            fade_in = np.linspace(0.0, 1.0, fade_count)
            wave[:fade_count] *= fade_in
            wave[-fade_count:] *= fade_in[::-1]

        sd.play(
            wave.astype(np.float32),
            samplerate=sample_rate,
            device=device_index,
            blocking=False,
        )
        return True
    except Exception as exc:
        print(f"[WARNING] Could not play alert sound: {exc}")
        sys.stdout.write("\a")
        sys.stdout.flush()
        return False


def notify_alert(alert):
    print_alert(alert)
    if SOUND_ALERT_ENABLED:
        play_alert_sound()


def make_alert_notifier(
    sound_enabled=SOUND_ALERT_ENABLED,
    frequency=SOUND_ALERT_FREQUENCY,
    duration_seconds=SOUND_ALERT_DURATION_SECONDS,
    volume=SOUND_ALERT_VOLUME,
    sample_rate=SOUND_ALERT_SAMPLE_RATE,
    device_index=SOUND_DEVICE_INDEX,
):
    def notify(alert):
        print_alert(alert)
        if sound_enabled:
            play_alert_sound(
                frequency=frequency,
                duration_seconds=duration_seconds,
                volume=volume,
                sample_rate=sample_rate,
                device_index=device_index,
            )

    return notify


class AlertManager: # lưu toàn bộ trạng thái cảnh bảo xuyên suốt nhiều frame 
    def __init__(
        self,
        bad_after=ALERT_AFTER_SECONDS,
        repeat_after=ALERT_REPEAT_SECONDS,
        on_alert=notify_alert,
        clock=time.monotonic,
    ):
        self.bad_after = bad_after
        self.repeat_after = repeat_after
        self.on_alert = on_alert
        self.clock = clock
        self.bad_since = None
        self.last_alert_at = None
        self.alert_count = 0

    def update(self, posture_status):
        now = self.clock()

        if posture_status != "BAD_POSTURE":
            self.bad_since = None
            self.last_alert_at = None
            return self._result(
                active=False,
                bad_elapsed=0.0,
                just_alerted=False,
                phase="IDLE",
                next_alert_in=None,
            )

        if self.bad_since is None:
            self.bad_since = now # lưu thời điểm bắt đầu tư thế xấu

        bad_elapsed = now - self.bad_since # tính thời gian đã ở tư thế xấu
        active = bad_elapsed >= self.bad_after # ngưỡng cảnh báo 
        can_repeat = ( # cooldown
            self.last_alert_at is None
            or now - self.last_alert_at >= self.repeat_after
        )
        just_alerted = active and can_repeat # đã đạt ngưỡng, hết cooldown và cảnh báo

        if just_alerted:
            self.last_alert_at = now
            self.alert_count += 1

        if active:
            phase = "COOLDOWN"
            next_alert_in = max(
                0.0,
                self.repeat_after - (now - self.last_alert_at),
            )
        else:
            phase = "WAITING"
            next_alert_in = max(0.0, self.bad_after - bad_elapsed)

        result = self._result(
            active=active,
            bad_elapsed=bad_elapsed,
            just_alerted=just_alerted,
            phase=phase,
            next_alert_in=next_alert_in,
        )

        if just_alerted and self.on_alert is not None:
            self.on_alert(result)

        return result

    def _result(self, active, bad_elapsed, just_alerted, phase, next_alert_in):
        return {
            "active": active,
            "bad_elapsed": bad_elapsed,
            "just_alerted": just_alerted,
            "alert_count": self.alert_count,
            "phase": phase,
            "next_alert_in": next_alert_in,
        }
