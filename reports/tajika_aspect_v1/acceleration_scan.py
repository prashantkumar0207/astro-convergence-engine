"""ADR-0155 s5.7: the dense scan behind TAJIKA_ASPECT_V1's speed enclosure. It imports nothing from engine.

The engine stores each planet's Lahiri sidereal daily speed as Swiss Ephemeris reports it (FLG_SWIEPH | FLG_SPEED | FLG_SIDEREAL,
engine/astronomy/sidereal_planets.py). That reported speed is not a smooth function of time: it carries a ripple of a few hours'
period (from the apparent place; it vanishes with TRUEPOS | NOABERR | NONUT) and isolated spikes narrower than 0.0025 day. So no
Lipschitz (acceleration) bound on it alone can hold. The enclosure models it as v(t) = c(t) + n(t):
- c(t), the positional rate, is bounded in change by A (the largest |p(t + h) - 2 p(t) + p(t - h)| / h^2 over the positions,
  which carry no spikes);
- n(t), the reported speed's departure from the positional rate, is bounded by J (the largest |v(t) - (p(t + h) - p(t - h)) / 2h|).
Then |v(t) - v(t*)| <= A |t - t*| + 2J. One pass per planet steps every h over P1's domain plus five days either side.
A dense scan, not an analytic proof: a spike between samples is not seen. ADR-0155 s5.7 freezes twice each maximum, rounded up.

    python reports/tajika_aspect_v1/acceleration_scan.py [step_days]   # writes reports/tajika_aspect_v1/acceleration_scan.json
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import swisseph as swe

ROOT = Path(__file__).resolve().parents[2]
FIRST, LAST = 2415021.5 - 5.0, 2488434.5 + 5.0  # ADR-0150 s4's domain (validate_varsha_record_holdout.py), widened
BODIES = (("Sun", swe.SUN), ("Moon", swe.MOON), ("Mars", swe.MARS), ("Mercury", swe.MERCURY), ("Jupiter", swe.JUPITER),
          ("Venus", swe.VENUS), ("Saturn", swe.SATURN))
FLAGS = swe.FLG_SWIEPH | swe.FLG_SPEED | swe.FLG_SIDEREAL


def wrap(x):
    return (x + 180.0) % 360.0 - 180.0


def scan(item):
    name, body, step = item
    swe.set_ephe_path(str(ROOT))
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    count = int((LAST - FIRST) / step)
    window = []  # (jd, longitude, speed) for t - h, t, t + h
    acceleration, at_a, departure, at_j, fastest = 0.0, None, 0.0, None, 0.0
    for k in range(count + 1):
        jd = FIRST + k * step
        values, flags = swe.calc_ut(jd, body, FLAGS)
        if flags & swe.FLG_MOSEPH:
            raise RuntimeError("ephemeris fallback")
        fastest = max(fastest, abs(values[3]))
        window.append((jd, values[0], values[3]))
        if len(window) > 3:
            window.pop(0)
        if len(window) == 3:
            (_t0, p0, _v0), (t1, p1, v1), (_t2, p2, _v2) = window
            second = abs(wrap(p2 - p1) - wrap(p1 - p0)) / step ** 2
            if second > acceleration:
                acceleration, at_a = second, t1
            rate = (wrap(p2 - p1) + wrap(p1 - p0)) / (2.0 * step)
            if abs(v1 - rate) > departure:
                departure, at_j = abs(v1 - rate), t1
    return name, {"positional_acceleration": acceleration, "at_julian_day_a": at_a, "speed_departure": departure,
                  "at_julian_day_j": at_j, "largest_speed": fastest, "samples": count + 1}


def main():
    step = float(sys.argv[1]) if len(sys.argv) > 1 else 0.005
    with ProcessPoolExecutor(max_workers=len(BODIES)) as pool:
        found = dict(pool.map(scan, [(name, body, step) for name, body in BODIES]))
    for name in found:
        print(name, found[name], flush=True)
    result = {"step_days": step, "first": FIRST, "last": LAST, "flags": "SWIEPH|SPEED|SIDEREAL", "sidereal_mode": "LAHIRI",
              "planets": found}
    (Path(__file__).resolve().parent / "acceleration_scan.json").write_text(json.dumps(result, indent=1) + "\n",
                                                                             encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
