import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "models"))
import quality_daily as q  # noqa: E402

D0 = date(2026, 12, 1)


def frame(days, p, b, full_every):
    """하루 6편, full_every 편마다 만석(y=1)."""
    rows = []
    for k in range(days):
        for i in range(6):
            rows.append({"service_date": D0 + timedelta(days=k), "target_stop_id": 206000544,
                         "y": int((k * 6 + i) % full_every == 0), "p": p, "b": b})
    return pd.DataFrame(rows)


class QualityTest(unittest.TestCase):
    def test_spiegelhalter_matches_hand_calc(self):
        p, y = np.array([0.2, 0.5, 0.9]), np.array([0.0, 1.0, 1.0])
        z, pv = q.spiegelhalter(p, y)
        want = ((0 - .2) * .6 + 0 + (1 - .9) * -.8) / np.sqrt(.36 * .16 + .64 * .09)
        self.assertAlmostEqual(z, want)
        self.assertTrue(0 < pv <= 1)

    def test_well_calibrated_is_normal(self):
        df = frame(7, 1 / 6, 1 / 6, 6)  # 확률 1/6, 실제 6편 중 1편
        self.assertEqual(q.check_calibration(df, D0 + timedelta(days=6))["state"], "정상")

    def test_forced_miscalibration_warns(self):
        df = frame(7, 0.02, 0.3, 2)  # 2% 라고 했는데 절반이 만석
        self.assertEqual(q.check_calibration(df, D0 + timedelta(days=6))["state"], "경고")

    def test_baseline_holds_below_20_positives_and_warns_when_worse(self):
        d = D0 + timedelta(days=27)
        self.assertEqual(q.check_baseline(frame(28, .5, .5, 30), d)["state"], "보류")  # 만석 6
        r = q.check_baseline(frame(28, 0.02, 0.5, 2), d)  # 만석 84, M2가 기준표보다 크게 나쁨
        self.assertEqual(r["state"], "경고")
        self.assertGreater(r["ci95"][0], 0)

    def test_spc_needs_reference_then_flags_bad_day(self):
        df = frame(14, 1 / 6, 1 / 6, 6)
        self.assertEqual(q.check_spc(df, D0 + timedelta(days=13))["state"], "보류")
        bad = frame(15, 1 / 6, 1 / 6, 6)
        last = D0 + timedelta(days=14)
        bad.loc[bad.service_date == last, "y"] = 1  # 그날 모두 만석
        self.assertEqual(q.check_spc(bad, last)["state"], "경고")

    def test_run_logs_warning_and_writes_row(self):
        df = frame(7, 0.02, 0.3, 2)
        d = D0 + timedelta(days=6)
        with tempfile.TemporaryDirectory() as t, mock.patch.object(q, "matched", return_value=df), \
                self.assertLogs("quality", "WARNING") as cm:
            s = q.run(d, Path(t))
            self.assertTrue((Path(t) / f"quality/service_date={d}/metrics.parquet").exists())
        self.assertEqual(s["rows"], 1)
        self.assertIn("보정 어긋남", cm.output[0])
        self.assertIn('"alert": "model_quality"', cm.output[0])


if __name__ == "__main__":
    unittest.main()
