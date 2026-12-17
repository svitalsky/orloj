import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import unittest
from datetime import date, datetime, timedelta
from model import state, index, CET, PRAGUE, distance, OUTER, INNER
from orloj import QApplication, Clock, QTimer


class Model(unittest.TestCase):
    def test_calendar(self):
        self.assertEqual(index(date(2024, 2, 29)), 58)
        self.assertEqual(index(date(2024, 3, 1)), 59)
        self.assertEqual(index(date(2024, 12, 31)), 364)

    def test_sky(self):
        summer = state(datetime(2026, 6, 21, 12, tzinfo=CET))
        winter = state(datetime(2026, 12, 21, 12, tzinfo=CET))
        self.assertEqual(summer.hand, 0)
        self.assertEqual(summer.time.astimezone(PRAGUE).hour, 13)
        self.assertEqual(winter.time.astimezone(PRAGUE).hour, 12)
        self.assertAlmostEqual(distance(summer.sun - summer.zodiac), OUTER, delta=0.1)
        self.assertAlmostEqual(distance(winter.sun - winter.zodiac), INNER, delta=0.1)
        self.assertTrue(summer.rise.hour == 3 and summer.setting.hour == 20)
        self.assertTrue(winter.rise.hour == 7 and winter.setting.hour == 16)

    def test_gearing(self):
        t = datetime(2026, 1, 1, tzinfo=CET)
        a, b = state(t, True), state(t + timedelta(days=1), True)
        self.assertAlmostEqual((b.zodiac - a.zodiac) % 360, 360 / 365)
        self.assertAlmostEqual((a.moon - b.moon) % 360, 360 * 13 / 379)

    def test_ui(self):
        app = QApplication.instance() or QApplication([])
        app.setOrganizationName("Test")
        w = Clock()
        w.show()
        w.freeze(datetime(2024, 2, 28, 12, tzinfo=CET))
        w.step(1)
        self.assertEqual(w.now().day, 29)
        QTimer.singleShot(10, lambda: app.activeModalWidget().accept())
        w.choose()
        self.assertEqual(w.now(), datetime(2024, 2, 29, 12, tzinfo=CET))
        w.pause()
        self.assertEqual(w.speed, 1)
        for width, height in [(1100, 650), (440, 950)]:
            w.resize(width, height)
            for i in range(3):
                w.view.setCurrentIndex(i)
                w.model.setCurrentIndex(i % 2)
                app.processEvents()
                self.assertFalse(w.grab().isNull())
        w.full()
        w.normal()
        w.live()
        self.assertIsNone(w.speed)
        w.hide()


if __name__ == "__main__":
    unittest.main()
