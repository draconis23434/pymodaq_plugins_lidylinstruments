"""DL-300 delay line (manual chapter 5). Positions are integer steps of 0.1 um."""
import time

from .link import LidylLink, LidylError

STEP_MM = 1e-4
ST_MOVING, ST_HOMED, ST_LOW, ST_HIGH, ST_ERROR, ST_HOMING = 1, 2, 4, 8, 16, 32


def mm_to_steps(mm: float) -> int:
    return int(round(mm / STEP_MM))


def steps_to_mm(steps: float) -> float:
    return steps * STEP_MM


class DL300(LidylLink):
    def status(self) -> int:
        return int(self.query("STAT?"))

    @property
    def homed(self) -> bool:
        return bool(self.status() & ST_HOMED)

    def home(self, wait: bool = True, timeout: float = 60.0):
        self.command("HOME")
        if wait:
            self.wait_idle(timeout)

    def wait_idle(self, timeout: float = 60.0):
        t0 = time.time()
        while self.status() & (ST_MOVING | ST_HOMING):
            if time.time() - t0 > timeout:
                raise TimeoutError("DL-300 did not stop moving")
            time.sleep(0.02)

    def get_position_mm(self) -> float:
        return steps_to_mm(int(self.query("POS?")))

    def move_abs_mm(self, mm: float):
        self.command(f"MOVE:ABS {mm_to_steps(mm)}")

    def move_rel_mm(self, mm: float):
        self.command(f"MOVE:REL {mm_to_steps(mm)}")

    def stop(self):
        self.command("STOP")

    def set_velocity(self, steps_per_s: float):
        self.command(f"VEL {steps_per_s:.0f}")

    def limits_mm(self):
        lo, hi = (int(v) for v in self.query("LIM?").split())
        return steps_to_mm(lo), steps_to_mm(hi)
