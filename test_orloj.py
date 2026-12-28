import os
import tempfile

_test_settings = tempfile.TemporaryDirectory()
os.environ["XDG_CONFIG_HOME"] = _test_settings.name

# Geometry tests use Qt's 800 × 800 offscreen display. Desktop scaling
# would shrink its logical size before the first QApplication is created.
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_SCALE_FACTOR"] = "1"
for variable in ("QT_SCREEN_SCALE_FACTORS", "QT_FONT_DPI", "QT_DEVICE_PIXEL_RATIO"):
    os.environ.pop(variable, None)
import unittest
from datetime import date, datetime, timedelta
from model import state, index, CET, PRAGUE, distance, OUTER, INNER
from orloj import QApplication, Clock, QTimer


class Model(unittest.TestCase):
    def setUp(self):
        from pathlib import Path
        from unittest.mock import patch

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        database = patch("orloj.DATABASE", Path(folder.name) / "locations.sqlite3")
        database.start()
        self.addCleanup(database.stop)
        self.addCleanup(self.release_windows)

    @staticmethod
    def release_windows():
        # Qt signal connections can otherwise keep old clocks, timers and
        # large dial images alive across tests, even after the windows close.
        import gc
        from PySide6.QtCore import QEvent

        app = QApplication.instance()
        if app:
            for window in app.topLevelWidgets():
                if isinstance(window, Clock):
                    window.deleteLater()
            app.sendPostedEvents(None, QEvent.DeferredDelete)
            gc.collect()

    def test_eclipse_map(self):
        from eclipse_map import visibility, W, H
        from eclipses import instant, year_events

        def check(year, month, solar=True):
            raw = next(
                e for e in year_events(year, solar) if instant(e.peak).month == month
            )
            data = visibility(solar, instant(raw.peak))
            self.assertEqual(len(data[3]), W * H)
            self.assertEqual(len(data[4]), W * H)
            self.assertTrue(all(not b or a for a, b in zip(*data[3:])))
            return data

        def pixel(lat, lon):
            return int((90 - lat) * 2) * W + int((180 + lon) * 2) % W

        kind, (lat, lon), path, whole, peak = check(2026, 8)
        self.assertEqual(kind, "Total")
        self.assertAlmostEqual(lat, 65.2, delta=0.1)
        self.assertAlmostEqual(lon, -25.25, delta=0.1)
        self.assertTrue(any(39 < y < 44 and -9 < x < 3 for y, x in path))
        self.assertTrue(peak[pixel(50, 14)])
        self.assertFalse(whole[pixel(-34, 151)])
        _, centre, path, whole, peak = check(2025, 9, False)
        self.assertFalse(path)
        self.assertTrue(peak[pixel(*centre)])
        self.assertFalse(whole[pixel(6, -93)])
        kind, _, path, whole, peak = check(2025, 9)
        self.assertEqual(kind, "Partial")
        self.assertFalse(path)
        for lon in (-179.75, 179.75):
            self.assertTrue(whole[pixel(-50, lon)])

    def test_eclipse_map_dialog(self):
        from eclipse_dialog import EclipseDialog
        from eclipse_map import MapDialog

        app = QApplication.instance() or QApplication([])
        w = Clock()
        self.addCleanup(w.close)
        w.freeze(datetime(2026, 1, 1, tzinfo=CET))
        d = EclipseDialog(w)
        before = (w.anchor, d.current)
        seen = []

        def close_map():
            m = app.activeModalWidget()
            seen.append(isinstance(m, MapDialog))
            if m:
                m.accept()

        QTimer.singleShot(0, close_map)
        d.map_button.click()
        self.assertEqual(seen, [True])
        self.assertEqual((w.anchor, d.current), before)
        d.close()

    def test_eclipse_visibility(self):
        from datetime import timezone
        from dataclasses import replace
        from places import HOME
        from eclipses import find_eclipse

        def at(y, m=1, d=1, h=0, minute=0):
            return datetime(y, m, d, h, minute, tzinfo=timezone.utc)

        def search(
            anchor, solar=True, place=HOME, only=True, direction=1, inclusive=False
        ):
            return find_eclipse(
                place, solar, only, anchor, direction, at(1400), at(3001), inclusive
            )

        e = search(at(2026))
        self.assertLess(abs(e.peak - at(2026, 8, 12, 18, 11)), timedelta(minutes=1))
        self.assertAlmostEqual(e.coverage, 0.862, delta=0.003)
        self.assertLess(
            abs(e.visible[0][1] - at(2026, 8, 12, 18, 27)), timedelta(minutes=1)
        )
        self.assertFalse(e.whole)
        self.assertEqual(search(e.peak, inclusive=True), e)
        worldwide = search(e.global_peak, only=False, direction=-1)
        self.assertFalse(worldwide.visible)
        self.assertEqual(worldwide.peak.date(), date(2026, 2, 17))
        moon = search(at(2025, 9), False)
        self.assertEqual(moon.kind, "Total")
        self.assertLess(moon.contacts[0][1], moon.visible[0][0])
        self.assertTrue(moon.above(moon.peak))
        self.assertEqual(len(moon.contacts), 7)
        for year, lat, lon, kind in [
            (2024, 32.78, -96.8, "Total"),
            (2023, 35.08, -106.65, "Annular"),
        ]:
            event = search(at(year), place=replace(HOME, lat=lat, lon=lon))
            self.assertEqual(event.kind, kind)
            self.assertGreater(event.central_seconds, 120)
            self.assertEqual(len(event.contacts), 5)
        for year in (1400, 3000):
            self.assertEqual(search(at(year), only=False).peak.year, year)
        self.assertIsNone(search(at(1400), direction=-1))
        self.assertIsNone(search(at(3001)))

    def test_eclipse_from_clock(self):
        from eclipse_dialog import EclipseDialog

        app = QApplication.instance() or QApplication([])
        w = Clock()
        self.addCleanup(w.close)
        start = datetime(2026, 1, 1, tzinfo=CET)
        w.freeze(start)
        d = EclipseDialog(w)
        self.addCleanup(d.close)
        self.assertEqual(d.location.text(), "Eclipses: " + w.location_text)
        first = d.current
        d.next.click()
        self.assertNotEqual(d.current, first)
        d.from_clock.click()
        self.assertEqual(d.current, first)
        self.assertEqual(w.anchor, start)
        d.local.click()
        d.from_clock.click()
        self.assertFalse(d.current.visible)
        self.assertFalse(d.local.isChecked())
        solar = d.current
        d.tabs.setCurrentIndex(1)
        d.next.click()
        lunar = d.current
        d.jump.click()
        d.previous.click()
        self.assertNotEqual(d.current, lunar)
        d.from_clock.click()
        self.assertEqual(d.current, lunar)
        self.assertEqual(w.anchor, lunar.peak)
        d.tabs.setCurrentIndex(0)
        self.assertEqual(d.current, solar)

    def test_eclipse_types(self):
        from eclipse_dialog import EclipseDialog

        app = QApplication.instance() or QApplication([])
        w = Clock()
        self.addCleanup(w.close)
        w.freeze(datetime(2026, 1, 1, tzinfo=CET))
        d = EclipseDialog(w)
        self.addCleanup(d.close)

        def choices():
            return [d.kind.itemText(i) for i in range(d.kind.count())]

        self.assertEqual(
            choices(), ["All types", "Annular or total", "Annular", "Total"]
        )
        d.local.click()
        d.kind.setCurrentText("Annular")
        d.from_clock.click()
        self.assertEqual(d.current.peak.date(), date(2026, 2, 17))
        first = d.current
        d.kind.setCurrentText("Annular or total")
        self.assertEqual(d.current, first)
        d.previous.click()
        self.assertEqual(d.current.peak.date(), date(2024, 10, 2))
        d.previous.click()
        self.assertEqual(d.current.kind, "Total")
        d.next.click()
        self.assertEqual(d.current.kind, "Annular")
        d.next.click()
        self.assertEqual(d.current, first)
        d.tabs.setCurrentIndex(1)
        self.assertEqual(choices(), ["All types", "Partial or total", "Total"])
        d.kind.setCurrentText("Partial or total")
        d.from_clock.click()
        self.assertEqual(d.current.kind, "Total")
        d.next.click()
        self.assertEqual(d.current.kind, "Partial")
        lunar = d.current
        d.next.click()
        self.assertEqual(d.current.peak.date(), date(2028, 1, 12))
        d.previous.click()
        self.assertEqual(d.current, lunar)
        d.tabs.setCurrentIndex(0)
        self.assertEqual(d.kind.currentText(), "Annular or total")
        d.tabs.setCurrentIndex(1)
        self.assertEqual(d.kind.currentText(), "Partial or total")
        d.kind.setCurrentText("Total")
        self.assertEqual(d.current.kind, "Total")
        d.kind.setCurrentText("All types")
        d.from_clock.click()
        d.next.click()
        d.next.click()
        self.assertEqual(d.current.kind, "Penumbral")
        d.last = w.anchor
        d.first = w.anchor - timedelta(days=1)
        d.from_clock.click()
        self.assertIsNone(d.current)
        self.assertFalse(d.jump.isEnabled())
        self.assertFalse(d.map_button.isEnabled())

    def test_eclipse_dialog(self):
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        from eclipse_dialog import EclipseDialog

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.show()
        self.addCleanup(w.close)
        positions = []
        targets = [QPoint(41, 52), QPoint(127, 33)]
        self.assertIsNone(w.settings.value("eclipses/position"))
        for mode in range(3):
            if mode == 1:
                w.full()
            if mode == 2:
                w.normal()
                w.toggle_desktop()
            w.freeze(datetime(2026, 1, 1, tzinfo=CET))
            host = w.ornament or w
            host.activateWindow()
            app.processEvents()
            results = []
            jumps = []

            def browse():
                dialog = app.activeModalWidget()
                if not isinstance(dialog, EclipseDialog):
                    if dialog:
                        dialog.reject()
                    return
                positions.append(dialog.pos())
                if mode < 2:
                    dialog.move(targets[mode])
                solar = dialog.current
                dialog.tabs.setCurrentIndex(1)
                lunar = dialog.current
                dialog.tabs.setCurrentIndex(0)
                results.append((solar, lunar, dialog.current, dialog.local.isChecked()))
                if mode == 1:
                    dialog.reject()
                else:
                    dialog.jump.click()
                    jumps.append((dialog.isVisible(), w.anchor))
                    dialog.tabs.setCurrentIndex(1)
                    dialog.jump.click()
                    jumps.append((dialog.isVisible(), w.anchor))
                    QTest.keyClick(dialog, Qt.Key_Escape)

            QTimer.singleShot(30, browse)
            QTest.keyClick(host, Qt.Key_E)
            app.processEvents()
            solar, lunar, again, local = results[0]
            self.assertTrue(local and solar.solar and not lunar.solar)
            self.assertEqual(solar, again)
            self.assertEqual(
                jumps, [] if mode == 1 else [(True, solar.peak), (True, lunar.peak)]
            )
            self.assertEqual(w.speed, 0)
            self.assertEqual(
                w.anchor, datetime(2026, 1, 1, tzinfo=CET) if mode == 1 else lunar.peak
            )
        w.toggle_desktop()
        self.assertEqual(positions[1:], targets)

    def test_planet_positions(self):
        from dataclasses import replace
        from PySide6.QtGui import QTransform
        from places import HOME
        from model import RADIUS
        import dials

        t = datetime(2026, 8, 2, 1, tzinfo=CET)
        self.assertEqual(state(t).planets, ())
        sky = state(t, show_planets=True)
        self.assertEqual(list(dict(sky.planets)), list(dials.PLANET_STYLE))
        self.assertAlmostEqual(dict(sky.planets)["Mercury"], 110.3744, delta=0.01)
        self.assertEqual(sky.planets, state(t, gears=True, show_planets=True).planets)
        self.assertNotEqual(
            sky.planets, state(t + timedelta(days=1), show_planets=True).planets
        )
        for projection in (1, 2):
            for year, month, day in [
                (2026, 8, 2),
                (2025, 2, 28),
                (1400, 1, 1),
                (3000, 12, 31),
            ]:
                s = state(
                    datetime(year, month, day, 10, 30, tzinfo=CET),
                    place=replace(HOME, projection=projection),
                    show_planets=True,
                )
                positions = []
                for name, anchor, pos in dials.planet_positions(s):
                    point = dials.zodiac_point(dict(s.planets)[name], RADIUS, s.offset)
                    expected = QTransform().rotate(s.zodiac).map(point)
                    self.assertLess((anchor - expected).manhattanLength(), 1e-6)
                    r = dials.PLANET_STYLE[name][0]
                    for prev, radius in positions:
                        delta = pos - prev
                        self.assertGreater(
                            delta.x() ** 2 + delta.y() ** 2, (r + radius) ** 2
                        )
                    positions.append((pos, r))
                self.assertEqual(len(positions), 7)

    def test_analemma(self):
        from dataclasses import replace
        from datetime import timezone
        from model import analemma
        from places import HOME
        from dials import pt

        for place in (
            HOME,
            replace(HOME, mode=1),
            replace(HOME, lat=39.47, lon=75.99, zone="Asia/Shanghai", minutes=480),
            replace(
                HOME,
                lat=-34.61,
                lon=-58.38,
                zone="America/Argentina/Buenos_Aires",
                minutes=-180,
            ),
        ):
            for year in (1400, 2024, 2026, 3000):
                t = datetime(year, 1, 1, 9, 23, 37, tzinfo=timezone.utc)
                points = analemma(t, place)
                self.assertEqual(len(points), 366 if year == 2024 else 365)
                for i in (0, 59, 90, 171, 300, len(points) - 1):
                    instant = t + timedelta(days=i)
                    self.assertIs(points, analemma(place.wall(instant), place))
                    s = state(instant, place=place)
                    expected = pt(s.sun, distance(s.sun - s.zodiac, s.offset))
                    self.assertLess((expected - pt(*points[i])).manhattanLength(), 1e-6)

    def test_paused_analemma(self):
        app = QApplication.instance() or QApplication([])
        w = Clock()
        self.addCleanup(w.settings.remove, "showAnalemma")
        self.addCleanup(w.close)
        w.model.setCurrentText("Sky")
        w.freeze(datetime(2026, 11, 3, 12, tzinfo=CET))
        self.assertFalse(w.face.trajectory)
        w.analemma.setChecked(True)
        path = w.face.trajectory
        self.assertEqual(len(path), 365)
        w.step(-1)
        self.assertIs(path, w.face.trajectory)
        w.model.setCurrentText("Medieval gears")
        self.assertFalse(w.face.trajectory)
        w.model.setCurrentText("Sky")
        self.assertIs(path, w.face.trajectory)
        w.live()
        self.assertFalse(w.face.trajectory)
        w.rate.setCurrentIndex(2)
        self.assertFalse(w.face.trajectory)
        other = Clock()
        self.addCleanup(other.close)
        self.assertTrue(other.analemma.isChecked())
        self.assertFalse(other.face.trajectory)

    def test_small_sun(self):
        from orloj import dials, layer
        from dataclasses import replace
        from places import HOME

        app = QApplication.instance() or QApplication([])
        w = Clock()
        self.addCleanup(w.settings.remove, "layers/small_sun")
        self.addCleanup(w.close)
        self.assertFalse(w.small_sun.isChecked())
        w.small_sun.click()
        self.assertTrue(w.face.layers.small_sun)
        w.layer_boxes["sun"].click()
        self.assertFalse(w.small_sun.isEnabled())
        w.layer_boxes["sun"].click()
        self.assertTrue(w.small_sun.isEnabled())
        self.assertTrue(w.small_sun.isChecked())
        other = Clock()
        self.addCleanup(other.close)
        self.assertTrue(other.face.layers.small_sun)
        for gears in (False, True):
            s = state(datetime(2026, 12, 21, 10, 20, tzinfo=CET), gears, HOME)
            layers = dials.Layers(
                moon=False,
                hand=False,
                zodiac=False,
                show_star=False,
                show_outer_zodiac=False,
            )
            small = replace(layers, small_sun=True)
            normal = layer(1000, dials.arms, s, True, layers)
            dot = layer(1000, dials.arms, s, True, small)
            pos = dials.pt(s.sun, distance(s.sun - s.zodiac, s.offset))
            x, y = round(500 + pos.x()), round(500 + pos.y())
            self.assertTrue(dot.pixelColor(x, y).alpha())
            self.assertFalse(dot.pixelColor(x + 20, y).alpha())
            self.assertTrue(normal.pixelColor(x + 20, y).alpha())
            hidden = layer(1000, dials.arms, s, True, replace(small, sun=False))
            self.assertFalse(hidden.pixelColor(x, y).alpha())

    def test_zodiac_cross_and_ticks(self):
        from orloj import dials, layer

        app = QApplication.instance() or QApplication([])
        for signs in (False, True):
            for outer in (False, True):

                def draw(p):
                    dials.zodiac(p, signs=signs, outer=outer, star=False)

                image = layer(1000, draw)
                for x, y in ((0, -80), (80, 0), (0, 80), (-80, 0)):
                    self.assertEqual(
                        bool(image.pixelColor(500 + x, 500 + y).alpha()), signs
                    )
                for lon in range(0, 360, 5):
                    point = dials.zodiac_point(lon, dials.RADIUS - 1)
                    pixel = image.pixelColor(int(500 + point.x()), int(500 + point.y()))
                    self.assertEqual(pixel.red() > 90, outer, (signs, outer, lon))

    def test_astrolabe_layers(self):
        from orloj import layer, dials
        from dataclasses import replace
        from itertools import product

        app = QApplication.instance() or QApplication([])
        w = Clock()
        self.addCleanup(w.settings.remove, "layers")
        self.addCleanup(w.settings.remove, "showPlanets")
        self.addCleanup(w.close)
        self.assertEqual(w.face.layers, dials.Layers())
        self.assertTrue(all(box.isChecked() for box in w.layer_boxes.values()))
        w.freeze(datetime(2026, 8, 2, 10, 30, tzinfo=CET))
        w.planets.setChecked(True)
        s = w.face.s
        images = set()
        for flags in product((False, True), repeat=6):
            for box, flag in zip(w.layer_boxes.values(), flags):
                box.setChecked(flag)
            self.assertEqual(
                w.face.layers,
                dials.Layers(
                    *flags[:4], show_star=flags[4], show_outer_zodiac=flags[5]
                ),
            )
            for control in (
                w.planets,
                w.layer_boxes["show_star"],
                w.layer_boxes["show_outer_zodiac"],
            ):
                self.assertEqual(control.isEnabled(), flags[3])
            self.assertEqual(bool(w.face.s.planets), flags[3])
            self.assertTrue(w.planets.isChecked())
            image = layer(400, dials.arms, s, True, w.face.layers)
            images.add(bytes(image.constBits()))
            if not flags[3]:
                self.assertEqual(
                    image,
                    layer(
                        400,
                        dials.arms,
                        replace(s, planets=()),
                        True,
                        replace(
                            w.face.layers, show_star=False, show_outer_zodiac=False
                        ),
                    ),
                )
        # Eight combinations without a zodiac, 32 with its optional details.
        self.assertEqual(len(images), 40)
        w.layer_boxes["show_outer_zodiac"].setChecked(False)
        for enabled in (False, True):
            w.layer_boxes["zodiac"].setChecked(enabled)
            self.assertTrue(w.layer_boxes["show_star"].isChecked())
            self.assertFalse(w.layer_boxes["show_outer_zodiac"].isChecked())
        for box in w.layer_boxes.values():
            box.setChecked(False)
        bare = layer(1000, dials.arms, s, True, w.face.layers)
        centre = bare.copy(220, 220, 560, 560)
        self.assertFalse(any(bytes(centre.constBits())))
        other = Clock()
        self.addCleanup(other.close)
        self.assertEqual(other.face.layers, w.face.layers)
        self.assertFalse(other.planets.isEnabled())
        self.assertTrue(other.planets.isChecked())
        other.layer_boxes["zodiac"].setChecked(True)
        self.assertEqual(len(other.face.s.planets), 7)

    def test_planet_setting(self):
        app = QApplication.instance() or QApplication([])
        w = Clock()
        self.addCleanup(w.settings.remove, "showPlanets")
        self.addCleanup(w.close)
        self.assertFalse(w.planets.isChecked())
        w.planets.setChecked(True)
        self.assertEqual(len(w.face.s.planets), 7)
        other = Clock()
        self.addCleanup(other.close)
        self.assertTrue(other.planets.isChecked())
        other.planets.setChecked(False)
        self.assertFalse(other.face.s.planets)

    def test_season_events(self):
        from model import seasons
        from places import HOME, CITIES
        from dataclasses import replace

        for year in (1400, 1582, 2026, 3000):
            events = seasons(year)
            self.assertEqual([x.month for x in events], [3, 6, 9, 12])
            self.assertTrue(all(x.year == year for x in events))
            self.assertIs(events, seasons(year))
        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.set_place(replace(HOME, mode=1))
        w.freeze(datetime(2026, 1, 1, 12, tzinfo=CET))
        self.assertEqual(w.info.text().splitlines()[1], w.season_text)
        self.assertEqual(
            [row[2] for row in w.season_events], ["CET", "CEST", "CEST", "CET"]
        )
        self.assertIn("Equinox 20.03. 15:46", w.season_text)
        self.assertIn("Equinox 23.09. 02:05", w.season_text)
        first = w.season_text
        w.model.setCurrentText("Medieval gears")
        self.assertEqual(w.season_text, first)
        w.step(-1)
        self.assertNotEqual(w.season_text, first)
        w.set_place(HOME)
        w.freeze(datetime(1500, 6, 1, 12, tzinfo=CET))
        self.assertTrue(all(row[3] for row in w.season_events))
        w.freeze(datetime(2026, 1, 1, 12, tzinfo=CET))
        w.set_place(next(p for p, r in CITIES if p.name == "Buenos Aires"))
        w.show()
        w.toggle_desktop()
        b = w.ornament.bubble
        b.refresh()
        keys = list(b.fields)
        i = keys.index("Daylight") + 1
        self.assertEqual(
            keys[i : i + 4], ["Dawn", "Dawn stages", "Dusk", "Dusk stages"]
        )
        self.assertEqual(keys[i + 4], "Astronomical night")
        i += 5
        self.assertEqual(keys[i + 4], "Playback")
        self.assertEqual(
            keys[2:12],
            [
                "Standard time",
                "Local mean solar time",
                "Local apparent solar time",
                "Civil time",
                "Part of day",
                "Calendar",
                "Old Czech time",
                "Star time",
                "Babylonian time",
                "Daylight",
            ],
        )
        self.assertEqual(b.fields[keys[i]][0].text(), "Autumn equinox")
        self.assertIn("20.03. 11:46", b.fields[keys[i]][1].text())
        self.assertIn("22.09. 21:05", b.fields[keys[i + 2]][1].text())
        w.toggle_desktop()
        w.set_place(HOME)
        w.close()

    def test_astronomical_night(self):
        from model import light_intervals
        from places import HOME, CITIES
        from dataclasses import replace

        for day in (date(2026, 3, 28), date(2026, 10, 24), date(2026, 12, 31)):
            _, dusk, night = light_intervals(day, HOME)
            dawn, _, _ = light_intervals(day + timedelta(days=1), HOME)
            self.assertEqual(night.start, dusk.end)
            self.assertLess(abs((night.end - dawn.start).total_seconds()), 0.1)
            civil = light_intervals(day, replace(HOME, mode=1))[2]
            self.assertEqual(civil.minutes, night.minutes)
        summer = date(2026, 6, 21)
        winter = date(2026, 12, 21)
        north = next(p for p, r in CITIES if p.name == "Tromsø")
        self.assertIsNone(light_intervals(summer, HOME)[2])
        self.assertIsNone(light_intervals(summer, north)[2])
        self.assertIsNotNone(light_intervals(winter, north)[2])
        self.assertIsNone(light_intervals(winter, replace(HOME, lat=90))[2])

    def test_visibility_upgrade(self):
        from preferences import Preferences
        import backups
        from unittest.mock import patch
        from places import Store, OLD_MARKINGS
        from profiles import Profile
        from PySide6.QtCore import QSettings
        from pathlib import Path
        import json

        with tempfile.TemporaryDirectory() as folder:
            ini = QSettings(folder + "/legacy.ini", QSettings.IniFormat)
            path = Path(folder) / "locations.sqlite3"
            store = Store(path)
            old = {"hide_" + k: i % 2 == 1 for i, k in enumerate(OLD_MARKINGS)}
            old["zodiac"] = False
            for key, value in old.items():
                ini.setValue("layers/" + key, value)
            store.save_profile("Old", json.dumps(old))
            store.db.execute("PRAGMA user_version=9")
            store.db.close()
            store = Store(path)
            with patch("preferences.QSettings", return_value=ini) as qt:
                qt.NoError = QSettings.NoError
                ini = Preferences(store.db, backups.DEFAULTS)
            raw = json.loads(store.profiles()[0]["settings"])
            profile = Profile.decode(json.dumps(raw))
            self.assertEqual(
                profile,
                Profile(
                    zodiac=False,
                    show_star=False,
                    show_outer_zodiac=False,
                    show_horizon=False,
                    show_twilight=False,
                    show_night=False,
                    show_old_czech=False,
                ),
            )
            self.assertFalse(any(k.startswith("hide_") for k in raw))
            self.assertFalse(
                any(ini.contains("layers/hide_" + k) for k in OLD_MARKINGS)
            )
            for k, v in raw.items():
                if k.startswith("show_"):
                    self.assertTrue(ini.contains("layers/" + k))
                    self.assertEqual(ini.value("layers/" + k, type=bool), v)
            ini.setValue("layers/show_star", True)
            ini = Preferences(store.db, backups.DEFAULTS)
            self.assertTrue(ini.value("layers/show_star", type=bool))
            store.db.close()

    def test_twilight_and_night_layers(self):
        from orloj import dials, layer
        from itertools import product
        from unittest.mock import patch

        app = QApplication.instance() or QApplication([])
        for horizon, twilight, night in product((False, True), repeat=3):
            m = dials.Markings(
                show_horizon=horizon,
                show_twilight=twilight,
                show_night=night,
                show_babylonian=False,
                show_tropics=False,
                show_earth=False,
            )
            with patch.object(dials, "inscription") as labels:
                image = layer(1000, dials.backdrop, 0, False, m)
                self.assertEqual(labels.call_count, 4 if twilight else 0)
            for y, visible, colour in (
                (525, twilight, "#b65131"),
                (640, night, "#121822"),
            ):
                c = image.pixelColor(620, y)
                if visible or horizon:
                    self.assertEqual(c.name(), colour if visible else "#354c46")
                else:
                    self.assertGreater(c.blue(), c.red())

    def test_markings(self):
        from itertools import product
        from orloj import layer, dials
        from unittest.mock import patch

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            w = Clock()
            w.twilight_bands.setChecked(True)
            images = set()
            for flags in product((False, True), repeat=8):
                for box, flag in zip(w.marking_boxes.values(), flags):
                    box.setChecked(flag)
                self.assertEqual(w.face.markings, dials.Markings(*flags))
                self.assertEqual(w.twilight_bands.isEnabled(), flags[6])
                self.assertTrue(w.twilight_bands.isChecked())
                image = w.face.base.scaled(400, 400)
                images.add(hash(bytes(image.constBits())))
            self.assertEqual(len(images), 256)
            w.marking_boxes["show_twilight"].setChecked(False)
            other = Clock()
            self.assertEqual(other.face.markings, w.face.markings)
            self.assertFalse(other.twilight_bands.isEnabled())
            other.close()
            w.close()

    def test_hand_counterarm_follows_german_ring(self):
        from dataclasses import replace
        from itertools import product
        from orloj import dials, layer

        app = QApplication.instance() or QApplication([])
        s = replace(state(datetime(2026, 6, 21, 12, tzinfo=CET)), hand=0)
        base = dials.Layers(
            sun=False,
            moon=False,
            zodiac=False,
            show_star=False,
            show_outer_zodiac=False,
        )
        for hand, german, old_czech in product((False, True), repeat=3):
            marks = dials.Markings(show_german=german, show_old_czech=old_czech)
            image = layer(
                1000, dials.arms, s, True, replace(base, hand=hand), (), marks
            )
            self.assertEqual(bool(image.pixelColor(500, 300).alpha()), hand)
            for x, y in ((500, 700), (515, 864), (500, 870)):
                self.assertEqual(bool(image.pixelColor(x, y).alpha()), hand and german)
        moon = replace(base, hand=False, moon=True)
        self.assertEqual(
            layer(1000, dials.arms, s, True, moon),
            layer(
                1000, dials.arms, s, True, moon, (), dials.Markings(show_german=False)
            ),
        )

    def test_hidden_hour_rings(self):
        from orloj import layer, dials
        from dataclasses import replace
        from math import radians

        app = QApplication.instance() or QApplication([])
        both = dials.Markings(show_old_czech=False, show_german=False)
        for lat in (0, -12, 50):
            for flags in (
                both,
                replace(both, show_german=True),
                replace(both, show_old_czech=True),
            ):
                disk = layer(1000, dials.backdrop, radians(lat), True, flags)
                for radius, hidden, colour in (
                    (391, not flags.show_german, "#1b3140"),
                    (449, not flags.show_old_czech, dials.D),
                ):
                    # Sample between the hour markers, clear of the numerals.
                    x = 500 + round(radius * 0.0654)
                    y = 500 + round(radius * 0.99786)
                    # At 50° N the night circle ends before either ring.
                    sky = "#121822"
                    if lat == 50:
                        sky = "#a33c36" if radius == 391 else "#cb633a"
                    self.assertEqual(
                        disk.pixelColor(x, y).name(), sky if hidden else colour
                    )
        s = state(datetime(2026, 3, 20, 12, tzinfo=CET))
        bare = dials.Layers(
            sun=False,
            moon=False,
            hand=False,
            zodiac=False,
            show_star=False,
            show_outer_zodiac=False,
        )
        blank = layer(500, lambda p: None)
        for gothic in (True, False):
            self.assertEqual(layer(500, dials.arms, s, gothic, bare, (), both), blank)
            self.assertNotEqual(layer(500, dials.arms, s, gothic, bare), blank)

    def test_twilight_shades(self):
        from orloj import layer, dials
        from math import radians

        app = QApplication.instance() or QApplication([])
        for latitude, ys in [(0, (8, 23, 39, 60)), (-12, (23, 39, 60, 110))]:
            plain = layer(1000, dials.backdrop, radians(latitude))
            for y in ys[:3]:
                self.assertEqual(plain.pixelColor(620, 500 + y).name(), "#b65131")
            image = layer(1000, dials.backdrop, radians(latitude), True)
            colours = [image.pixelColor(620, 500 + y) for y in ys]
            levels = [c.lightness() for c in colours]
            self.assertTrue(all(a > b for a, b in zip(levels, levels[1:])), levels)

    def test_twilight_setting(self):
        from places import HOME

        def shades(clock):
            # Sample all three Prague twilight zones, away from labels and outlines.
            return [
                clock.face.base.pixelColor(1400, y).name() for y in (980, 1040, 1120)
            ]

        app = QApplication.instance() or QApplication([])
        w = Clock()
        self.addCleanup(w.settings.remove, "twilightBands")
        self.addCleanup(w.close)
        self.assertFalse(w.twilight_bands.isChecked())
        w.set_place(HOME)
        plain = ["#b65131"] * 3
        bands = ["#cb633a", "#a33c36", "#66283b"]
        self.assertEqual(shades(w), plain)
        w.face.grab()
        w.twilight_bands.setChecked(True)
        self.assertFalse(w.face.cache)
        self.assertEqual(shades(w), bands)
        other = Clock()
        self.addCleanup(other.close)
        self.assertTrue(other.twilight_bands.isChecked())
        self.assertEqual(shades(other), bands)
        other.twilight_bands.setChecked(False)
        self.assertEqual(shades(other), plain)

    def test_dial_times(self):
        from model import dial_times
        from places import HOME
        from dataclasses import replace

        t = datetime(2026, 3, 20, 12, 30, tzinfo=CET)
        equator = replace(HOME, lat=0)
        s = replace(state(t), setting=t.replace(hour=18, minute=0), zodiac=135)
        for angle, expected in (
            (-91, None),
            (-90, 0),
            (-45, 3),
            (0, 6),
            (45, 9),
            (90, None),
        ):
            old, star, bab = dial_times(replace(s, sun=angle % 360), equator)
            self.assertEqual((old, star, bab), (18.5, 9, expected))
        self.assertIsNone(dial_times(replace(s, setting=None), HOME)[0])
        for lat in (-35, 50):
            for gears in (True, False):
                values = []
                for projection in (1, 2):
                    place = replace(HOME, lat=lat, projection=projection)
                    values.append(dial_times(state(t, gears, place), place)[2])
                self.assertAlmostEqual(*values)

    def test_bubble_dial_times(self):
        from places import HOME
        from dataclasses import replace

        app = QApplication.instance() or QApplication([])
        w = Clock()
        self.addCleanup(w.close)
        w.set_place(HOME)
        w.model.setCurrentText("Sky")
        w.show()
        w.toggle_desktop()
        self.addCleanup(w.toggle_desktop)
        w.freeze(datetime(2026, 3, 20, 12, 30, tzinfo=CET))
        b = w.ornament.bubble
        b.show_for_host(0)

        def reading(name):
            key, value = b.fields[name]
            self.assertEqual(key.isHidden(), value.isHidden())
            return None if value.isHidden() else value.text()

        self.assertTrue(reading("Babylonian time").endswith("Hour 7"))
        self.assertTrue(reading("Star time").startswith("00:19:"))
        w.freeze(w.face.s.setting)
        self.assertEqual(reading("Old Czech time"), "24:00:00")
        self.assertIsNone(reading("Babylonian time"))
        w.freeze(datetime(2026, 3, 20, 23, 0, tzinfo=CET))
        self.assertTrue(reading("Old Czech time"))
        self.assertIsNone(reading("Babylonian time"))
        w.set_place(replace(HOME, lat=78))
        for month in (6, 12):
            w.freeze(datetime(2026, month, 21, 12, tzinfo=CET))
            self.assertIsNone(reading("Old Czech time"))
            self.assertIsNone(reading("Babylonian time"))
            self.assertTrue(reading("Star time"))
        w.set_place(HOME)
        self.assertTrue(reading("Babylonian time"))

    def test_part_of_day(self):
        from model import part_of_day, daylight
        from places import HOME
        from dataclasses import replace

        for h, m, expected in (
            (4, 0, "Astronomical night"),
            (4, 30, "Astronomical dawn"),
            (5, 10, "Nautical dawn"),
            (5, 50, "Civil dawn"),
            (12, 0, "Daylight"),
            (18, 30, "Civil dusk"),
            (19, 0, "Nautical dusk"),
            (19, 45, "Astronomical dusk"),
        ):
            self.assertEqual(
                part_of_day(datetime(2026, 3, 20, h, m, tzinfo=CET)), expected
            )
        rise, setting = daylight(date(2026, 3, 20))
        delta = timedelta(seconds=1)
        self.assertEqual(part_of_day(rise - delta), "Civil dawn")
        self.assertEqual(part_of_day(rise + delta), "Daylight")
        self.assertEqual(part_of_day(setting - delta), "Daylight")
        self.assertEqual(part_of_day(setting + delta), "Civil dusk")
        midnight = datetime(2026, 6, 21, tzinfo=CET)
        self.assertEqual(part_of_day(midnight), "Astronomical dusk")
        self.assertEqual(
            part_of_day(midnight + timedelta(minutes=10)), "Astronomical dawn"
        )
        north = replace(HOME, lat=70)
        self.assertEqual(part_of_day(midnight, north), "Daylight")
        winter = midnight.replace(month=12)
        self.assertEqual(part_of_day(winter, north), "Astronomical night")
        self.assertEqual(part_of_day(winter.replace(hour=11), north), "Civil dawn")
        self.assertEqual(part_of_day(winter.replace(hour=13), north), "Civil dusk")

    def test_twilight(self):
        from model import twilight, daylight
        from places import HOME, CITIES
        from dataclasses import replace
        from datetime import timezone

        summer = date(2026, 6, 21)
        winter = date(2026, 12, 21)
        for day in (date(1400, 3, 14), summer, winter, date(3000, 6, 1)):
            dawn, dusk = twilight(day, HOME)
            self.assertEqual((dawn.end, dusk.start), daylight(day, HOME))
            for period in (dawn, dusk):
                self.assertTrue(all(n > 0 for n in period.minutes))
                self.assertAlmostEqual(
                    sum(period.minutes),
                    (period.end - period.start).total_seconds() / 60,
                    delta=1,
                )
        self.assertEqual(
            twilight(summer, HOME)[1].end,
            twilight(summer + timedelta(days=1), HOME)[0].start,
        )
        north = next(p for p, r in CITIES if p.name == "Longyearbyen")
        self.assertEqual(twilight(summer, north), (None, None))
        dawn, dusk = twilight(winter, north)
        self.assertEqual(dawn.end, dusk.start)
        self.assertEqual(dawn.minutes[0], 0)
        self.assertEqual(twilight(winter, replace(HOME, lat=90)), (None, None))
        # A spring-forward gap inside dawn does not add an hour to twilight.
        place = replace(HOME, mode=1, lon=48)
        dawn, _ = twilight(date(2026, 3, 29), place)
        self.assertNotEqual(dawn.start.utcoffset(), dawn.end.utcoffset())
        elapsed = dawn.end.astimezone(timezone.utc) - dawn.start.astimezone(
            timezone.utc
        )
        self.assertAlmostEqual(sum(dawn.minutes), elapsed.total_seconds() / 60, delta=1)

    def test_calendar_reforms(self):
        from chronology import Calendar
        from places import HOME, CITIES
        from dataclasses import replace

        for city, last, first in [
            ("Praha", (1584, 1, 6), (1584, 1, 17)),
            ("Brno", (1584, 10, 3), (1584, 10, 14)),
            ("Opava", (1584, 1, 12), (1584, 1, 23)),
            ("London", (1752, 9, 2), (1752, 9, 14)),
            ("Moscow", (1918, 1, 31), (1918, 2, 14)),
            ("Rome", (1582, 10, 4), (1582, 10, 15)),
        ]:
            with self.subTest(city=city):
                rules = Calendar(next(p for p, r in CITIES if p.name == city))
                self.assertEqual(rules.resolve(*last) + timedelta(days=1), date(*first))
                self.assertTrue(rules.label(rules.resolve(*last)).julian)
                self.assertFalse(rules.label(date(*first)).julian)
                self.assertIsNone(
                    rules.resolve(*((date(*first) - timedelta(days=1)).timetuple()[:3]))
                )
        julian = Calendar(HOME, "Julian")
        self.assertEqual(julian.resolve(1500, 2, 29), date(1500, 3, 10))
        self.assertIsNone(Calendar(HOME, "Gregorian").resolve(1500, 2, 29))
        self.assertEqual(julian.resolve(2026, 1, 1), date(2026, 1, 14))
        self.assertEqual(
            Calendar(replace(HOME, country="Česko")).reform, date(1584, 1, 17)
        )
        for mode in ("Automatic", "Gregorian", "Julian", "Custom reform"):
            rules = Calendar(HOME, mode, date(1752, 9, 14))
            for actual in [
                rules.first,
                rules.last,
                date(1500, 3, 10),
                date(1582, 10, 10),
                date(1880, 1, 1),
            ]:
                self.assertEqual(rules.resolve(*rules.label(actual)[:3]), actual)

    def test_early_ephemeris(self):
        from model import ephem_day, daylight
        import ephem

        # The day before the first Gregorian day in Rome was Julian 4 October.
        self.assertEqual(
            ephem_day(datetime(1582, 10, 14)), float(ephem.Date("1582/10/4"))
        )
        for d in [
            date(1400, 1, 9),
            date(1500, 3, 10),
            date(1582, 10, 6),
            date(3001, 1, 20),
        ]:
            for event in daylight(d):
                self.assertEqual(event.date(), d)

    def test_historical_clock(self):
        from places import HOME
        from dataclasses import replace
        from orloj import FeastDialog, QDateTimeEdit, QDialogButtonBox
        from PySide6.QtCore import QDate
        from saints import ENTRIES

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.set_place(HOME)
        w.show()
        for option in ("calendarMode", "firstGregorian", "automaticDialTime"):
            self.addCleanup(w.settings.remove, option)
        w.auto_time.setChecked(True)
        w.freeze(datetime(1584, 1, 16, 12, tzinfo=CET))
        self.assertEqual(w.date_text, "06. 01. 1584 (Julian)")
        self.assertEqual(w.feast, ENTRIES[5])
        self.assertEqual(w.face.s.time.tzname(), "LMT")
        w.step(1)
        self.assertEqual(w.date_text, "17. 01. 1584")
        self.assertEqual(w.feast, ENTRIES[16])
        f = FeastDialog(w, w.face.s.time)
        f.results.setCurrentRow(8)
        self.assertFalse(f.buttons.button(QDialogButtonBox.Ok).isEnabled())
        f.results.setCurrentRow(5)
        self.assertEqual(f.selected_time().date(), date(1584, 1, 16))
        f.close()
        inputs = []

        def change():
            dialog = app.activeModalWidget()
            edit = dialog.findChild(QDateTimeEdit)
            original_time = edit.time()
            edit.setDate(QDate(1400, 1, 1))
            inputs.append(edit.time() == original_time)
            inputs.append(edit.minimumTime().toString("HH:mm:ss"))
            inputs.append(edit.maximumTime().toString("HH:mm:ss"))
            edit.setDate(QDate(1600, 1, 1))
            edit.setDate(QDate(1584, 1, 10))
            inputs.append(
                dialog.findChild(QDialogButtonBox)
                .button(QDialogButtonBox.Ok)
                .isEnabled()
            )
            edit.setDate(QDate(1500, 2, 28))
            edit.setDate(edit.date().addDays(1))
            inputs.append(edit.text()[:10])
            dialog.accept()

        QTimer.singleShot(20, change)
        w.choose()
        self.assertEqual(inputs, [True, "00:00:00", "23:59:59", False, "29.02.1500"])
        self.assertEqual(w.face.s.time.date(), date(1500, 3, 10))
        self.assertEqual(w.feast, ENTRIES[58])
        sun = w.face.s.sun
        w.calendar_mode.setCurrentText("Gregorian")
        self.assertEqual(w.date_text, "10. 03. 1500")
        self.assertEqual(w.face.s.sun, sun)
        w.calendar_mode.setCurrentText("Custom reform")
        w.reform_date.setDate(QDate(1752, 9, 14))
        w.freeze(datetime(1752, 9, 13, 12, tzinfo=CET))
        self.assertEqual(w.date_text, "02. 09. 1752 (Julian)")
        for mode in (0, 1, 2):
            w.set_place(replace(HOME, mode=mode))
            w.freeze(datetime(1879, 12, 31, 12, tzinfo=CET))
            self.assertEqual(w.face.s.time.tzname(), "LMT")
            w.step(1)
            self.assertEqual(w.face.s.time.tzinfo, w.place.clock)
            w.step(-1)
            self.assertEqual(w.face.s.time.tzname(), "LMT")
            self.assertEqual(w.place.mode, mode)
        w.set_place(HOME)
        w.auto_time.setChecked(False)
        self.assertEqual(w.face.s.time.tzname(), "CET")
        w.auto_time.setChecked(True)
        w.close()
        w = Clock()
        self.assertTrue(w.auto_time.isChecked())
        self.assertEqual(w.calendar.reform, date(1752, 9, 14))
        w.calendar_mode.setCurrentText("Julian")
        w.freeze(datetime(1399, 12, 31, tzinfo=CET))
        self.assertEqual(w.date_text, "01. 01. 1400 (Julian)")
        w.freeze(datetime(3001, 2, 1, tzinfo=CET))
        self.assertEqual(w.date_text, "31. 12. 3000 (Julian)")
        w.close()

    def test_feasts(self):
        from saints import entry, ENTRIES

        self.assertEqual(len(ENTRIES), 365)
        self.assertTrue(all(n.strip() for n in ENTRIES))
        self.assertEqual(entry(date(2024, 2, 29)), entry(date(2024, 2, 28)))
        self.assertEqual(entry(date(2024, 3, 1)), "Albína bisk.")
        self.assertEqual(entry(date(2026, 12, 17)), "Moudrosti boží")
        self.assertEqual(entry(date(2026, 12, 29)), "Tobiáše bisk.")

    def test_projection(self):
        from places import HOME, CITIES
        from dataclasses import replace
        from dials import zodiac_point
        from math import hypot
        from model import EQ, RADIUS, OFFSET, ra

        ba = next(p for p, r in CITIES if p.name == "Buenos Aires")
        north = replace(ba, projection=1)
        self.assertTrue(ba.southern)
        self.assertFalse(replace(ba, lat=0).southern)
        self.assertTrue(replace(HOME, projection=2).southern)
        self.assertEqual(ba.dial_latitude, replace(ba, lat=-ba.lat).dial_latitude)
        for month, expected in [(6, INNER), (12, OUTER)]:
            instant = datetime(2026, month, 21, 12, tzinfo=ba.clock)
            for gears in (False, True):
                s = state(instant, gears, ba)
                n = state(instant, gears, north)
                self.assertEqual(replace(s, offset=OFFSET), n)
                self.assertEqual(s.offset, -OFFSET)
                for angle in (s.sun, s.moon):
                    r = distance(angle - s.zodiac, s.offset)
                    self.assertAlmostEqual(
                        r * distance(angle - n.zodiac, n.offset), EQ**2
                    )
                if not gears:
                    self.assertAlmostEqual(
                        distance(s.sun - s.zodiac, s.offset), expected, delta=0.1
                    )
        for lon in range(0, 360, 5):
            v = zodiac_point(lon, RADIUS, -OFFSET)
            self.assertAlmostEqual(hypot(v.x() - OFFSET, v.y()), RADIUS)
            self.assertAlmostEqual(hypot(v.x(), v.y()), distance(-ra(lon), -OFFSET))

    def test_zodiac_geometry(self):
        from math import hypot
        from dials import zodiac_point
        from model import RADIUS, OFFSET, ra

        for lon in range(0, 360, 5):
            a = zodiac_point(lon, RADIUS + 3)
            b = zodiac_point(lon, RADIUS - (52 if lon % 30 == 0 else 5))
            self.assertAlmostEqual(hypot(a.x() + OFFSET, a.y()), RADIUS + 3)
            self.assertAlmostEqual(
                hypot(b.x() + OFFSET, b.y()), RADIUS - (52 if lon % 30 == 0 else 5)
            )
            self.assertAlmostEqual(a.x() * b.y() - a.y() * b.x(), 0)
            self.assertGreater(a.x() * b.x() + a.y() * b.y(), 0)
            v = zodiac_point(lon, RADIUS)
            self.assertAlmostEqual(hypot(v.x(), v.y()), distance(-ra(lon)))
        for lon in (0, 90, 180, 270):
            a = zodiac_point(lon, RADIUS + 3)
            b = zodiac_point(lon + 90, RADIUS + 3)
            self.assertAlmostEqual(a.x() * b.x() + a.y() * b.y(), 0)

    def test_opposite_hour_marker(self):
        from orloj import layer
        from dials import arms, G
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QTransform

        app = QApplication.instance() or QApplication([])
        for hour in range(24):
            instant = datetime(2026, 6, 21, hour, 30, tzinfo=CET)
            s = state(instant, gears=bool(hour % 2))
            dial = layer(1000, arms, s)
            transform = QTransform().translate(500, 500).rotate(s.hand)
            for x in (-12, 12):
                end = transform.map(QPointF(x, 364)).toPoint()
                self.assertEqual(dial.pixelColor(end).name(), G)
            # Leave the opposite Roman hour scale clear.
            numeral = transform.map(QPointF(0, 391)).toPoint()
            self.assertEqual(dial.pixelColor(numeral).alpha(), 0)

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

    def test_modern_transmission(self):
        from model import MODELS

        start = datetime(2025, 1, 1, tzinfo=CET)
        sky = state(start)
        for days in (-1000, -1, 0, 1, 29.53229294, 1461):
            t = start + timedelta(days=days)
            medieval = state(t, "Medieval gears")
            self.assertEqual(medieval, state(t, True))
            modern = state(t, "Modern gears")
            for key in ("hand", "sun", "zodiac", "rise", "setting"):
                self.assertEqual(getattr(medieval, key), getattr(modern, key))
            turns = days * (366 / 379) * (2198 / 2197)
            self.assertAlmostEqual(
                modern.moon, (sky.moon + 360 * turns) % 360, delta=0.00002
            )
            self.assertAlmostEqual(
                modern.phase, (sky.phase + 360 * turns / 28.5) % 360, delta=0.00002
            )
        app = QApplication.instance() or QApplication([])
        w = Clock()
        self.assertEqual(
            tuple(w.model.itemText(i) for i in range(w.model.count())), MODELS
        )
        w.freeze(start + timedelta(days=1461))
        w.analemma.setChecked(True)
        for name in MODELS[1:]:
            w.model.setCurrentText(name)
            self.assertEqual(w.face.s, state(w.now(), name))
            self.assertTrue(w.gear_button.isVisibleTo(w.preferences))
            self.assertFalse(w.face.trajectory)
        w.close()

    def test_legacy_and_modern_profiles(self):
        from profiles import Profile
        from pathlib import Path
        import backups

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.store.save_profile("Old", '{"model":"Gears"}')
        w.store.save_profile("New", Profile(model="Modern gears").encode())
        w.refresh_profiles()
        w.profile_picker.setCurrentText("Old")
        self.assertEqual(w.model.currentText(), "Medieval gears")
        w.profile_picker.setCurrentText("New")
        self.assertEqual(w.model.currentText(), "Modern gears")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "backup.zip"
            backups.write_backup(path, w.settings, w.store)
            backup = backups.read_backup(path)
            self.addCleanup(backup[2].db.close)
            self.assertEqual(
                {
                    row["name"]: Profile.decode(row["settings"]).model
                    for row in backup[2].profiles()
                },
                {"Old": "Medieval gears", "New": "Modern gears"},
            )
        w.close()
        fresh = Clock()
        self.assertEqual(fresh.model.currentText(), "Modern gears")
        self.assertEqual(fresh.profile_picker.currentText(), "New")
        fresh.close()

    def test_help_geometry_restart(self):
        from PySide6.QtCore import QPoint, QSize
        from PySide6.QtTest import QTest
        from unittest.mock import patch
        from orloj import MAXIMIZED_AXES
        import backups

        app = QApplication.instance() or QApplication([])
        pos, size = QPoint(50, 42), QSize(632, 472)
        w = Clock()
        w.show_help()
        h = w.help_window
        h.move(pos)
        h.resize(size)
        QTest.qWait(120)
        h.showMaximized()
        QTest.qWait(100)
        w.close()
        fresh = Clock()
        fresh.show_help()
        h = fresh.help_window
        QTest.qWait(120)
        self.assertTrue(h.isMaximized())
        h.showNormal()
        QTest.qWait(120)
        self.assertEqual(h.size(), size)
        self.assertEqual(h.pos(), pos)
        h.close()
        for index in (1, 0):
            with patch("orloj.maximized_axes") as read, patch(
                "orloj.set_wm_state"
            ) as request:
                read.return_value = (False, False)
                h.x11 = True
                fresh.show_help()
                h.move(pos)
                h.resize(size)
                QTest.qWait(130)
                read.return_value = (index == 0, index == 1)
                if index:
                    h.move(pos.x(), 0)
                    h.resize(size.width(), 780)
                else:
                    h.move(0, pos.y())
                    h.resize(790, size.height())
                QTest.qWait(120)
                h.close()
                saved = backups.preferences(fresh.settings)
                restored, _ = backups.decode_preferences(saved)
                self.assertEqual(restored["help/position"], pos)
                win = restored["help/window"]
                self.assertEqual((win["width"], win["height"]), (632, 472))
                self.assertEqual(
                    (win["horizontal"], win["vertical"]), read.return_value
                )
                fresh.close()
                fresh = Clock()
                with patch("orloj.QApplication.platformName", return_value="xcb"):
                    fresh.show_help()
                h = fresh.help_window
                QTest.qWait(180)
                request.assert_called_once_with(
                    int(h.winId()), MAXIMIZED_AXES[index], True
                )
                self.assertEqual(h.size(), size)
                self.assertEqual(h.pos(), pos)
                read.return_value = (False, False)
                h.close()
        fresh.close()

    def test_help_and_quit(self):
        from PySide6.QtTest import QTest
        from PySide6.QtCore import Qt

        app = QApplication.instance() or QApplication([])
        for mode in ("window", "full", "ornament", "help"):
            with self.subTest(mode=mode):
                w = Clock()
                w.show()
                if mode == "full":
                    w.full()
                elif mode == "ornament":
                    w.toggle_desktop()
                host = w.ornament or w
                host.activateWindow()
                app.processEvents()
                QTest.keyClick(host, Qt.Key_Q)
                self.assertTrue(host.isVisible())
                QTest.keyClick(host, Qt.Key_F1)
                app.processEvents()
                help_win = w.help_window
                self.assertTrue(help_win.isVisible())
                self.assertFalse(help_win.isFullScreen())
                self.assertFalse(help_win.windowFlags() & Qt.FramelessWindowHint)
                self.assertTrue(help_win.isWindow())
                from PySide6.QtCore import QUrl

                help_win.open_link(QUrl("#moving-the-clock"))
                self.assertGreater(help_win.reader.verticalScrollBar().value(), 0)
                self.assertIn("Ctrl+Q", help_win.reader.toPlainText())
                self.assertIn("Artwork and sources", help_win.reader.toPlainText())
                self.assertEqual(w.isFullScreen(), mode == "full")
                self.assertTrue(host.isVisible())
                help_win.activateWindow()
                app.processEvents()
                QTest.keyClick(help_win.reader, Qt.Key_F1)
                self.assertIs(w.help_window, help_win)
                QTest.keyClick(help_win.reader, Qt.Key_Q)
                self.assertTrue(help_win.isVisible())
                if mode != "help":
                    QTest.keyClick(help_win.reader, Qt.Key_Escape)
                    self.assertFalse(help_win.isVisible())
                    self.assertTrue(host.isVisible())
                    self.assertEqual(w.isFullScreen(), mode == "full")
                    host.activateWindow()
                    app.processEvents()
                    QTest.keyClick(host, Qt.Key_F1)
                    self.assertIs(w.help_window, help_win)
                    host.activateWindow()
                    app.processEvents()
                QTest.keyClick(
                    help_win.reader if mode == "help" else host,
                    Qt.Key_Q,
                    Qt.ControlModifier,
                )
                app.processEvents()
                self.assertFalse(help_win.isVisible())
                self.assertFalse(host.isVisible())
                w.timer.stop()

    def test_preference_migration(self):
        from PySide6.QtCore import QSettings, QPoint, QByteArray
        from unittest.mock import patch
        from preferences import Preferences
        from places import Store
        import backups

        store = Store(":memory:")
        self.addCleanup(store.db.close)
        with tempfile.TemporaryDirectory() as folder:
            old = QSettings(folder + "/Praha.conf", QSettings.IniFormat)
            new = QSettings(folder + "/orloj.conf", QSettings.IniFormat)
            old.setValue("view", 2)
            old.setValue("layout", 1)
            new.setValue("layout", 2)
            new.setValue("desktop/every", False)
            new.setValue("desktop/position", QPoint(-32, 49))
            new.setValue("geometry", QByteArray(b"\x00\xff"))
            new.setValue("selectedProfile", "Žlutý")
            with patch("preferences.QSettings", side_effect=[old, new]) as qt:
                qt.NoError = QSettings.NoError
                cfg = Preferences(store.db, backups.DEFAULTS)
                self.assertEqual(cfg.value("view"), 2)
                self.assertEqual(cfg.value("layout"), 2)
                self.assertIs(cfg.value("desktop/every"), False)
                self.assertEqual(cfg.value("desktop/position"), QPoint(-32, 49))
                self.assertEqual(cfg.value("geometry"), QByteArray(b"\x00\xff"))
                self.assertEqual(cfg.value("selectedProfile"), "Žlutý")
                cfg.setValue("view", 0)
                cfg.remove("selectedProfile")
                again = Preferences(store.db, backups.DEFAULTS)
                self.assertEqual(again.value("view"), 0)
                self.assertFalse(again.contains("selectedProfile"))
                self.assertEqual(qt.call_count, 2)

    def test_settings_window_mode(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.show()
        observed = []

        def select():
            observed.append(
                (app.activeModalWidget() is w.preferences, w.window_mode.currentText())
            )
            if key == Qt.Key_Escape:
                QTest.keyClick(w.preferences, key)
            else:
                QTest.keyClick(w.window_mode, key)
            if w.preferences.isVisible():
                w.preferences.reject()

        for key, desktop in [
            (Qt.Key_Down, True),
            (Qt.Key_Escape, True),
            (Qt.Key_Up, False),
        ]:
            host = w.ornament or w
            host.activateWindow()
            app.processEvents()
            QTimer.singleShot(30, select)
            QTest.keyClick(host, Qt.Key_S)
            app.processEvents()
            self.assertEqual(w.ornament is not None, desktop)
            self.assertIs(w.preferences.parentWidget(), w)
        self.assertEqual(
            observed,
            [
                (True, "Standard"),
                (True, "Desktop ornament"),
                (True, "Desktop ornament"),
            ],
        )
        w.close()

    def test_backup_partial_scopes(self):
        from dataclasses import replace
        from pathlib import Path
        from zipfile import ZipFile
        from places import Store, HOME
        from profiles import Profile
        import backups, backup_dialog, json

        app = QApplication.instance() or QApplication([])
        w = Clock()
        self.addCleanup(w.close)
        w.info_timeout.setValue(39)
        w.store.save_profile("Private", Profile().encode())
        w.store.save(replace(HOME, name="Keep"))
        other = Store(":memory:")
        self.addCleanup(other.db.close)
        other.save_profile("Stars", Profile(show_earth=False).encode())
        ident = other.save(replace(HOME, name="Remote"))
        other.set_notes(ident, "Private notes")
        other.assign(ident, other.category("Trips"), True)
        other.category("Empty")
        with tempfile.TemporaryDirectory() as folder:
            for scope in (backups.PROFILES, backups.LOCATIONS):
                path = Path(folder) / "partial.zip"
                backups.write_backup(path, None, other, scope)
                with ZipFile(path) as z:
                    data = json.loads(z.read(backups.MEMBER))
                self.assertEqual(
                    set(data) - {"version", "format", "scope"},
                    (
                        {"profiles"}
                        if scope == backups.PROFILES
                        else {"locations", "categories"}
                    ),
                )
                backup = backups.read_backup(path)
                self.addCleanup(backup.stage.db.close)
                d = backup_dialog.ScopeDialog(w, backup)
                self.assertTrue(d.mode.currentData())
                self.assertEqual(d.scope.count(), 1)
                self.assertEqual(d.scope.currentData(), scope)
                with self.assertRaises(ValueError):
                    backups.prepare(w, backup, "all", False, self.fail)
                plan = backups.prepare(w, backup, scope, False, self.fail)
                backups.restore(w, w.store, plan)
                self.assertEqual(w.info_timeout.value(), 39)
                self.assertEqual([r["name"] for r in w.store.profiles()], ["Stars"])
                self.assertEqual(
                    [p.name for p, r in w.store.rows("custom")],
                    ["Keep" if scope == "profiles" else "Remote"],
                )
            self.assertEqual(
                backups.database_data(w.store), backups.database_data(other)
            )
            del data["categories"]
            with ZipFile(path, "w") as z:
                z.writestr(backups.MEMBER, json.dumps(data))
            with self.assertRaises(ValueError):
                backups.read_backup(path)

    def test_backup_merge(self):
        from dataclasses import replace
        from pathlib import Path
        from places import Store, HOME
        from profiles import Profile
        from unittest.mock import patch
        import backups, backup_dialog
        from PySide6.QtCore import QPoint

        app = QApplication.instance() or QApplication([])
        w = Clock()
        self.addCleanup(w.close)
        other = Store(":memory:")
        self.addCleanup(other.db.close)
        local = w.store
        local.save_profile("Untouched", Profile().encode())
        for store, name in ((local, "Léto"), (other, "LETO")):
            store.save_profile("Same", Profile().encode())
            store.save_profile(name, Profile(small_sun=store is other).encode())
            site = store.save(replace(HOME, name=name))
            store.set_notes(site, "old" if store is local else "new")
            store.assign(site, store.category(name), True)
        previous = next(local.rows("custom"))[1]["id"]
        keep = local.save(replace(HOME, name="Only local"))
        local.assign(keep, local.category("Winter"), True)
        extra = other.save(replace(HOME, name="Only incoming"))
        other.assign(extra, other.categories()[0]["id"], True)
        other.favorite(extra, True)
        other.category("New empty")
        preset = next(local.rows())[1]["id"]
        local.set_notes(preset, "Keep this")
        other.set_notes(preset, "Discard this")
        other.save_profile("New", Profile().encode())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "full.zip"
            w.info_timeout.setValue(65)
            w.settings.setValue("help/position", QPoint(21, 62))
            backups.write_backup(path, w.settings, other)
            backup = backups.read_backup(path)
            self.addCleanup(backup.stage.db.close)
            w.info_timeout.setValue(120)
            w.settings.setValue("help/position", QPoint(37, 71))
            d = backup_dialog.ScopeDialog(w, backup)
            self.assertFalse(d.mode.currentData())
            d.scope.setCurrentIndex(1)
            self.assertTrue(d.mode.currentData())
            d.scope.setCurrentIndex(0)
            self.assertFalse(d.mode.currentData())
            original = backups.database_data(local)

            def adding(dialog):
                dialog.mode.setCurrentIndex(1)
                return 1

            with patch.object(backup_dialog.ScopeDialog, "exec", adding), patch.object(
                backup_dialog.ConflictDialog, "exec", side_effect=[2, 2, 0]
            ):
                self.assertIsNone(backup_dialog.choose_import(w, w, backup))
            # Keep the first decision independent, then apply one choice to
            # the conflicting profile, saved place and catalogue entry.
            for choice in (1, 2, 0):
                prompts = []

                def review(dialog):
                    self.assertFalse(dialog.apply_remaining.isChecked())
                    prompts.append(dialog)
                    if len(prompts) == 1:
                        return 1 if choice == 2 else 2
                    dialog.apply_remaining.setChecked(True)
                    return choice

                with patch.object(
                    backup_dialog.ScopeDialog, "exec", adding
                ), patch.object(backup_dialog.ConflictDialog, "exec", review):
                    plan = backup_dialog.choose_import(w, w, backup)
                self.assertEqual(len(prompts), 2)
                if choice == 0:
                    self.assertIsNone(plan)
                    continue
                self.assertEqual(plan.values is None, choice == 2)
                self.assertEqual(
                    len(plan.additions["profiles"]), 2 if choice == 2 else 1
                )
                self.assertEqual(
                    len(plan.additions["locations"]), 3 if choice == 2 else 1
                )
            self.assertEqual(original, backups.database_data(local))
            self.assertEqual(w.info_timeout.value(), 120)
            choices = []

            def confirm(title, old, new):
                changes = list(backup_dialog.differences(old, new))
                self.assertTrue(changes)
                choices.append(title)
                return title.startswith(("Profile", "Saved"))

            plan = backups.prepare(w, backup, "all", True, confirm)
            self.assertEqual(len(choices), 4)
            self.assertEqual(choices[0], "Basic settings")
            backups.restore(w, local, plan)
            self.assertEqual(w.info_timeout.value(), 120)
            self.assertEqual(w.settings.value("help/position"), QPoint(37, 71))
            self.assertEqual(local.record(previous)["notes"], "new")
            self.assertEqual(local.record(preset)["notes"], "Keep this")
            self.assertEqual(local.record(keep)["name"], "Only local")
            self.assertEqual(
                {r["name"]: r["size"] for r in local.categories()},
                {"Léto": 2, "Winter": 1, "New empty": 0},
            )
            self.assertEqual(next(local.rows("favorites"))[0].name, "Only incoming")
            self.assertEqual(
                [r["name"] for r in local.profiles()],
                ["LETO", "New", "Same", "Untouched"],
            )
            self.assertTrue(Profile.decode(local.profiles()[0]["settings"]).small_sun)
            choices.clear()
            plan = backups.prepare(
                w,
                backup,
                "all",
                True,
                lambda title, a, b: choices.append(title) or title == "Basic settings",
            )
            backups.restore(w, local, plan)
            self.assertEqual(len(choices), 2)
            self.assertEqual(w.info_timeout.value(), 65)
            self.assertEqual(w.settings.value("help/position"), QPoint(21, 62))
            plan = backups.prepare(w, backup, "profiles", False, self.fail)
            backups.restore(w, local, plan)
            self.assertEqual(local.record(keep)["name"], "Only local")
            self.assertEqual(len(local.profiles()), 3)

    def test_backup_roundtrip(self):
        import backups, json
        from dataclasses import replace
        from pathlib import Path
        from PySide6.QtCore import QPoint
        from zipfile import ZipFile
        from unittest.mock import patch
        from places import Store, HOME
        from profiles import Profile

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            w = Clock()
            w.show()
            store = Store(":memory:")
            self.addCleanup(store.db.close)
            pid = store.save(replace(HOME, name="Český Krumlov", lat=48.81, lon=14.32))
            place = next(store.rows("custom"))[0]
            preset = next(store.rows("czech"))[1]["id"]
            group = store.category("Výlety")
            store.category("Empty")
            for ident in (pid, preset):
                store.assign(ident, group, True)
                store.favorite(ident, True)
                store.set_notes(ident, "Řeka\nVltava")
            store.assign(pid, "czech", True)
            store.assign(preset, "czech", False)
            saved = Profile(
                model="Medieval gears",
                gear_date="1945-05-09",
                show_horizon=False,
                info_time=False,
            )
            store.save_profile("Hodiny", saved.encode())
            w.set_home(place)
            w.set_place(place)
            w.apply_profile(saved)
            w.ornament_arrows.setChecked(True)
            w.info_timeout.setValue(31)
            w.toggle_desktop()
            w.freeze(datetime(1701, 4, 3, 12, tzinfo=CET))
            path = Path(folder) / "backup.zip"
            keys = ("settings/position", "eclipses/position", "help/position")
            for n, key in enumerate(keys):
                w.settings.setValue(key, QPoint(-50, 20 + n))
            backups.write_backup(path, w.settings, store)
            for key in keys:
                w.settings.remove(key)
            with ZipFile(path) as z:
                self.assertEqual(z.namelist(), ["orloj.json"])
                data = json.loads(z.read("orloj.json"))
            self.assertNotIn("model", data["preferences"])
            self.assertNotIn("1701-04-03", str(data))
            self.assertEqual(data["profiles"][0]["settings"]["model"], "Medieval gears")
            w.toggle_desktop()
            w.set_place(HOME)
            w.set_home(HOME)
            w.apply_profile(Profile())
            w.info_timeout.setValue(80)
            w.freeze(datetime(2025, 9, 2, 15, tzinfo=CET))
            t = w.now()
            target = w.store
            target.category("Discard")
            backup = backups.read_backup(path)
            self.addCleanup(backup[2].db.close)
            backups.restore(w, target, backup)
            for n, key in enumerate(keys):
                self.assertEqual(w.settings.value(key), QPoint(-50, 20 + n))
            self.assertEqual(
                backups.database_data(store), backups.database_data(target)
            )
            self.assertEqual(w.current_profile(), replace(saved, model="Sky"))
            self.assertEqual((w.now(), w.speed), (t, 0))
            self.assertEqual((w.home, w.place), (place, place))
            self.assertEqual(w.info_timeout.value(), 31)
            self.assertIsNotNone(w.ornament)
            w.toggle_desktop()
            w.close()

    def test_failed_import_rolls_back_preferences_and_profiles(self):
        from unittest.mock import patch
        from profiles import Profile
        from places import Store
        import backups

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.info_timeout.setValue(49)
        w.store.save_profile("Keep", Profile().encode())
        staged = Store(":memory:")
        self.addCleanup(staged.db.close)
        staged.save_profile("Discard", Profile().encode())
        raw = backups.preferences(w.settings)
        raw["desktop/infoTimeout"] = 80
        backup = (*backups.decode_preferences(raw), staged)

        def rows():
            return [
                tuple(r)
                for r in w.store.db.execute("SELECT * FROM preferences ORDER BY key")
            ]

        original = rows()
        select = w.restore_selection

        def fail_once(profiles, name):
            if profiles[0]["name"] == "Discard":
                raise ValueError("simulated failure")
            select(profiles, name)

        with patch.object(w, "restore_selection", side_effect=fail_once):
            with self.assertRaisesRegex(ValueError, "simulated failure"):
                backups.restore(w, w.store, backup)
        self.assertEqual(rows(), original)
        self.assertEqual(w.info_timeout.value(), 49)
        self.assertEqual(w.store.profiles()[0]["name"], "Keep")
        w.close()

    def test_backup_dialog_directories(self):
        from unittest.mock import patch
        from PySide6.QtWidgets import QFileDialog

        app = QApplication.instance() or QApplication([])
        w = Clock()
        with tempfile.TemporaryDirectory(
            prefix="Stažené soubory "
        ) as folder, patch.dict(os.environ, XDG_DOWNLOAD_DIR=folder), patch.object(
            QFileDialog, "getSaveFileName", return_value=("", "")
        ) as save, patch.object(
            QFileDialog, "getOpenFileName", return_value=("", "")
        ) as load:
            with patch("backup_dialog.choose_export", return_value="all"):
                w.export_button.click()
            w.import_button.click()
            self.assertEqual(
                save.call_args.args[2], os.path.join(folder, "Orloj-data.zip")
            )
            self.assertEqual(load.call_args.args[2], folder)
        w.close()

    def test_backup_validation_and_cancel(self):
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        import backups, json
        from zipfile import ZipFile
        from unittest.mock import patch
        from pathlib import Path
        from places import Store

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            w = Clock()
            path = folder + "/test.zip"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(path, "")):
                with patch("backup_dialog.choose_export", return_value="all"):
                    w.export_button.click()
            w.info_timeout.setValue(350)
            with patch.object(
                QFileDialog, "getOpenFileName", return_value=(path, "")
            ), patch("backup_dialog.choose_import", return_value=None) as warn:
                w.import_button.click()
                warn.assert_called_once()
                self.assertIsNone(w.pending_import)
                self.assertEqual(w.info_timeout.value(), 350)
            with ZipFile(path) as z:
                data = json.loads(z.read("orloj.json"))
            data["preferences"]["view"] = 42
            with ZipFile(path, "w") as z:
                z.writestr("orloj.json", json.dumps(data))
            with self.assertRaises(ValueError):
                backups.read_backup(path)
            self.assertEqual(w.info_timeout.value(), 350)
            w.close()

    def test_profile_selection_across_restarts(self):
        from pathlib import Path
        from unittest.mock import patch
        from places import Store
        from profiles import Profile

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder, patch(
            "orloj.DATABASE", Path(folder) / "profiles.sqlite3"
        ) as path:
            store = Store(path)
            self.addCleanup(store.db.close)
            gears = Profile(
                model="Medieval gears",
                numerals="Arabic",
                show_earth=False,
                info_time=False,
            )
            store.save_profile("First", gears.encode())
            ident = store.save_profile("Žlutý", gears.encode())
            w = Clock()
            w.refresh_profiles()
            w.profile_picker.setCurrentIndex(w.profile_picker.findData(ident))
            w.info_timeout.setValue(49)
            w.close()
            w = Clock()
            self.assertEqual(w.profile_picker.currentText(), "Žlutý")
            self.assertEqual(w.current_profile(), gears)
            self.assertIsNone(w.speed)
            w.cycle_gothic()
            w.cycle_gothic()
            w.close()
            w = Clock()
            w.refresh_profiles()
            self.assertEqual(w.profile_picker.currentIndex(), -1)
            self.assertEqual(w.model.currentText(), "Sky")
            w.profile_picker.setCurrentIndex(w.profile_picker.findData(ident))
            w.close()
            store.save_profile("Žlutý", Profile().encode(), ident)
            w = Clock()
            self.assertEqual(w.profile_picker.currentText(), "")
            self.assertFalse(w.numerals.isChecked())
            self.assertFalse(w.settings.contains("selectedProfile"))
            w.close()

    def test_profile_shortcut(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QListWidget
        from PySide6.QtTest import QTest
        from profiles import Profile

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.show()
        self.assertFalse(w.profile_shortcut.isEnabled())
        first = Profile(small_sun=True)
        second = Profile(model="Modern gears", moon=False)
        w.store.save_profile("First", first.encode())
        w.store.save_profile("Second", second.encode())
        w.refresh_profiles()
        for mode in ("window", "full", "ornament"):
            if mode == "full":
                w.full()
            if mode == "ornament":
                w.toggle_desktop()
            host = w.ornament or w
            self.assertTrue(host.profile_shortcut.isEnabled())
            w.apply_profile(Profile(hand=False))
            for key, end, expected in [
                (Qt.Key_Down, Qt.Key_Escape, -1),
                (Qt.Key_Down, Qt.Key_Return, 1),
                (Qt.Key_Up, Qt.Key_Escape, 1),
                (Qt.Key_Up, Qt.Key_Return, 0),
            ]:
                host.activateWindow()
                app.processEvents()
                index = w.profile_picker.currentIndex()
                original = w.current_profile()
                seen = []

                def choose():
                    dialog = app.activeModalWidget()
                    items = dialog.findChild(QListWidget)
                    seen.extend(
                        [
                            items.hasFocus(),
                            items.currentRow() == max(index, 0),
                            w.current_profile() == original,
                        ]
                    )
                    QTest.keyClick(items, key)
                    seen.append(
                        w.current_profile() == (second if key == Qt.Key_Down else first)
                    )
                    QTest.keyClick(items, end)
                    if dialog.isVisible():
                        dialog.reject()

                QTimer.singleShot(30, choose)
                QTest.keyClick(host, Qt.Key_P)
                app.processEvents()
                self.assertEqual(seen, [True] * 4, mode)
                self.assertEqual(w.profile_picker.currentIndex(), expected)
                self.assertEqual(
                    w.current_profile(),
                    original if end == Qt.Key_Escape else (first, second)[expected],
                )
            self.assertEqual(w.isFullScreen(), mode == "full")
        w.fill_profiles([], None)
        self.assertFalse(w.ornament.profile_shortcut.isEnabled())
        self.assertFalse(w.profile_shortcut.isEnabled())
        w.toggle_desktop()
        w.close()

    def test_quick_profile(self):
        from unittest.mock import patch
        from pathlib import Path
        from profiles import Profile, ProfilesDialog
        from places import Store

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder, patch(
            "orloj.DATABASE", Path(folder) / "profiles.sqlite3"
        ) as path:
            w = Clock()
            w.show()
            picker = w.profile_picker
            w.preferences.show()
            app.processEvents()
            self.assertFalse(picker.isVisible())

            def manage(action):
                QTimer.singleShot(
                    20,
                    lambda: (
                        action(app.activeModalWidget()),
                        app.activeModalWidget().reject(),
                    ),
                )
                w.profiles_button.click()
                app.processEvents()

            with patch.object(ProfilesDialog, "ask_name", return_value="Original"):
                manage(lambda d: d.save.click())
            self.assertTrue(picker.isVisible())
            self.assertEqual(picker.currentText(), "Original")
            w.view.setCurrentIndex(1)
            w.arrangement.setCurrentIndex(1)
            w.ornament_arrows.toggle()
            w.info_timeout.setValue(67)
            self.assertEqual(picker.currentText(), "Original")
            w.marking_boxes["show_night"].toggle()
            self.assertEqual(picker.currentText(), "")
            picker.setCurrentIndex(0)
            self.assertEqual(w.current_profile(), Profile())
            self.assertEqual(w.info_timeout.value(), 67)
            w.info_boxes["info_mode"].toggle()
            self.assertEqual(picker.currentIndex(), -1)
            w.preferences.close()
            store = Store(path)
            custom = Profile(
                model="Medieval gears",
                gear_date="1666-05-04",
                show_earth=False,
                info_time=False,
            )
            ident = store.save_profile("Another", custom.encode())
            store.db.close()
            QTimer.singleShot(20, w.preferences.close)
            w.show_settings()
            self.assertEqual(picker.currentIndex(), -1)
            picker.setCurrentIndex(picker.findData(ident))
            self.assertEqual(w.current_profile(), custom)
            self.assertEqual(picker.currentText(), "Another")
            w.cycle_gothic()
            self.assertEqual(picker.currentIndex(), -1)
            picker.setCurrentIndex(0)
            with patch.object(ProfilesDialog, "ask_name", return_value="Renamed"):
                manage(lambda d: d.rename.click())
            self.assertEqual(picker.currentText(), "Renamed")
            with patch.object(ProfilesDialog, "confirm", return_value=True):
                manage(lambda d: d.delete.click())
                self.assertEqual(picker.currentIndex(), -1)
                manage(lambda d: d.delete.click())
            self.assertTrue(picker.isHidden())
            self.assertEqual(w.current_profile(), custom)
            w.close()

    def test_profile_roundtrip(self):
        from unittest.mock import patch
        from PySide6.QtWidgets import QInputDialog
        from profiles import Profile
        from places import Store, CITIES
        from pathlib import Path

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            w = Clock()
            self.assertEqual(w.defaults_button.text(), "Defaults…")
            self.assertEqual(w.current_profile(), Profile())
            w.show()
            w.set_place(next(p for p, r in CITIES if p.name == "Vienna"))
            w.freeze(datetime(1700, 2, 1, 16, tzinfo=CET))
            snapshot = Profile(
                "Medieval gears",
                "2010-03-04",
                "Custom reform",
                "1752-09-14",
                True,
                "Arabic",
                False,
                True,
                False,
                False,
                False,
                True,
                True,
                True,
                show_babylonian=False,
                show_horizon=False,
                show_tropics=False,
                show_old_czech=False,
                show_german=False,
                show_twilight=False,
                show_night=False,
                show_earth=False,
                show_star=False,
                show_outer_zodiac=False,
                info_time=False,
                info_mode=False,
            )
            w.apply_profile(snapshot)
            self.assertEqual(w.current_profile(), snapshot)

            def save():
                dialog = app.activeModalWidget()
                with patch.object(
                    QInputDialog, "getText", return_value=("Zimní výklad", True)
                ):
                    dialog.save.click()
                dialog.reject()

            QTimer.singleShot(20, save)
            w.profiles_button.click()
            self.assertEqual(w.profile_picker.currentText(), "Zimní výklad")
            w.apply_profile(Profile())
            self.assertEqual(w.profile_picker.currentText(), "")
            w.toggle_desktop()
            w.window_mode.setCurrentIndex(1)
            w.view.setCurrentIndex(1)
            w.arrangement.setCurrentIndex(1)
            w.info_timeout.setValue(73)

            def preserved():
                return (
                    w.ornament,
                    w.window_mode.currentIndex(),
                    w.view.currentIndex(),
                    w.arrangement.currentIndex(),
                    w.info_timeout.value(),
                    w.place,
                    w.home,
                    w.now(),
                    w.rate.currentIndex(),
                )

            before = preserved()

            def load():
                dialog = app.activeModalWidget()
                dialog.load.click()
                if dialog.isVisible():
                    dialog.reject()

            QTimer.singleShot(20, load)
            w.profiles_button.click()
            self.assertEqual(w.current_profile(), snapshot)
            self.assertEqual(before, preserved())
            self.assertTrue(w.face.layers.small_sun)
            self.assertFalse(w.planets.isEnabled())
            self.assertFalse(w.small_sun.isEnabled())
            self.assertEqual(w.face.s.planets, ())
            w.toggle_desktop()
            w.close()

    def test_bubble_sections(self):
        from itertools import product
        from unittest.mock import patch
        from desktop import BUBBLE_SECTIONS
        from profiles import Profile

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            w = Clock()
            w.show()
            w.freeze(datetime(2026, 3, 20, 12, 30, tzinfo=CET))
            w.toggle_desktop()
            b = w.ornament.bubble
            b.toggle()
            app.processEvents()
            self.assertEqual(len(w.info_boxes), 6)
            for flags in product((False, True), repeat=6):
                for box, flag in zip(w.info_boxes.values(), flags):
                    box.setChecked(flag)
                b.refresh()
                self.assertTrue(b.location.isVisible())
                for key, flag in zip(BUBBLE_SECTIONS, flags):
                    self.assertEqual(b.rules[key].isVisible(), flag)
                    names = BUBBLE_SECTIONS[key][1]
                    for name in names:
                        for field in b.fields[name]:
                            self.assertEqual(
                                field.isVisible(), flag and name != "Start date", name
                            )
                if not any(flags):
                    self.assertLess(b.height(), 150)
            w.apply_profile(Profile())
            self.assertTrue(all(box.isChecked() for box in w.info_boxes.values()))
            w.close()

    def test_bubble_profile_upgrade(self):
        import json
        from pathlib import Path
        from desktop import BUBBLE_SECTIONS
        from places import Store

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "locations.sqlite3"
            store = Store(path)
            old = {"model": "Gears", "moon": False}
            for name in ("One", "Two"):
                store.save_profile(name, json.dumps(old))
            store.db.execute("PRAGMA user_version=6")
            store.db.close()
            store = Store(path)
            expected = dict(
                old,
                **dict.fromkeys(BUBBLE_SECTIONS, True),
                show_babylonian=True,
                show_horizon=True,
                show_tropics=True,
                show_old_czech=True,
                show_german=True,
                show_twilight=True,
                show_night=True,
                show_earth=True,
                show_star=True,
                show_outer_zodiac=True,
            )
            self.assertEqual(
                [json.loads(r["settings"]) for r in store.profiles()], [expected] * 2
            )
            store.db.close()

    def test_profile_management(self):
        from profiles import ProfilesDialog, Profile
        from places import Store
        from unittest.mock import patch

        app = QApplication.instance() or QApplication([])
        store = Store(":memory:")
        self.addCleanup(store.db.close)
        ident = store.save_profile("Zimní", Profile().encode())
        p = Profile(small_sun=True)
        d = ProfilesDialog(None, store, p)
        with patch.object(d, "ask_name", return_value="zimni"):
            with patch.object(d, "confirm", return_value=False):
                d.save.click()
                self.assertEqual(d.selected, Profile())
            with patch.object(d, "confirm", return_value=True):
                d.save.click()
                self.assertEqual(d.selected, p)
        d.current = Profile(show_night=False)
        with patch.object(d, "ask_name", side_effect=AssertionError), patch.object(
            d, "confirm", side_effect=[False, True]
        ):
            d.update_button.click()
            self.assertEqual(d.selected, p)
            d.update_button.click()
            self.assertEqual(d.selected, d.current)
            self.assertEqual(d.rows[d.items.currentRow()]["id"], ident)
            self.assertEqual(d.items.currentItem().text(), "Zimní")
        with patch.object(d, "ask_name", return_value="Winter"):
            d.rename.click()
        self.assertEqual(store.profiles()[0]["id"], ident)
        self.assertEqual(store.profiles()[0]["name"], "Winter")
        with patch.object(d, "confirm", return_value=True):
            d.delete.click()
        self.assertFalse(store.profiles())
        self.assertFalse(d.update_button.isEnabled())
        self.assertFalse(d.load.isEnabled())
        store.save_profile("Invalid", '{"sun":"yes"}')
        d.reload()
        self.assertFalse(d.load.isEnabled())
        d.close()

    def test_settings_position_across_sessions(self):
        from PySide6.QtCore import QPoint
        from unittest.mock import patch

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            w = Clock()
            w.show()
            first, second = QPoint(48, 32), QPoint(120, 55)
            positions = []

            def reopen(move_to=None):
                def inspect():
                    dialog = w.preferences
                    positions.append(dialog.pos())
                    if move_to is not None:
                        dialog.move(move_to)
                    dialog.close()

                QTimer.singleShot(20, inspect)
                w.show_settings()

            reopen(first)
            w.step(1)
            reopen()
            w.toggle_desktop()
            reopen(second)
            reopen()
            w.toggle_desktop()
            reopen()
            self.assertEqual(positions[1:], [first, first, second, second])
            w.close()
            fresh = Clock()
            self.assertEqual(fresh.settings.value("settings/position"), second)
            fresh.close()

    def test_window_positions_across_sessions(self):
        from PySide6.QtCore import QPoint

        app = QApplication.instance() or QApplication([])
        saved = [QPoint(43, 61), QPoint(85, 76), QPoint(31, 39)]
        for run in range(3):
            w = Clock()
            w.show()
            app.processEvents()
            seen = []
            if run == 2:
                for key in ("settings/position", "eclipses/position", "help/position"):
                    w.settings.setValue(key, QPoint(-9000, 9000))

            def examine():
                dialog = app.activeModalWidget()
                seen.append(dialog.pos())
                if run == 0:
                    dialog.move(saved[len(seen) - 1])
                dialog.close()

            for show in (w.show_settings, w.choose_eclipse):
                QTimer.singleShot(30, examine)
                show()
            w.show_help()
            app.processEvents()
            seen.append(w.help_window.pos())
            if run == 0:
                w.help_window.move(saved[2])
            elif run == 1:
                self.assertEqual(seen, saved)
            else:
                self.assertTrue(all(app.screenAt(pos) for pos in seen))
            w.close()

    def test_settings_defaults(self):
        from unittest.mock import patch
        from PySide6.QtWidgets import QMessageBox
        from places import CITIES
        from model import DEFAULT_GEAR_DATE
        import dials

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            w = Clock()
            w.show()
            w.toggle_desktop()
            host = w.ornament
            place = next(p for p, r in CITIES if p.name == "Buenos Aires")
            w.set_place(place)
            w.freeze(datetime(1700, 3, 5, 12, 30, tzinfo=CET))
            w.window_mode.setCurrentIndex(1)
            w.view.setCurrentIndex(1)
            w.arrangement.setCurrentIndex(1)
            w.info_timeout.setValue(0)
            w.model.setCurrentText("Medieval gears")
            w.gear_date = date(2020, 4, 5)
            w.settings.setValue("gearDate", w.gear_date.isoformat())
            w.calendar_mode.setCurrentText("Custom reform")
            w.reform_date.setDate(date(1752, 9, 14))
            w.numerals.setChecked(False)
            options = (
                w.auto_time,
                w.small_sun,
                w.twilight_bands,
                w.planets,
                w.analemma,
            )
            for box in options:
                box.setChecked(True)
            for box in (*w.layer_boxes.values(), *w.marking_boxes.values()):
                box.setChecked(False)
            before = w.now(), w.speed, w.rate.currentIndex(), w.home
            with patch.object(QMessageBox, "question", return_value=QMessageBox.Cancel):
                w.defaults_button.click()
            self.assertTrue(all(b.isChecked() for b in options))
            self.assertEqual(w.model.currentText(), "Medieval gears")
            with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
                w.defaults_button.click()
            self.assertIs(w.ornament, host)
            self.assertEqual(w.window_mode.currentIndex(), 1)
            self.assertEqual(w.place, place)
            self.assertEqual((w.now(), w.speed, w.rate.currentIndex(), w.home), before)
            w.toggle_desktop()
            restored = Clock()
            for clock in (w, restored):
                self.assertEqual(clock.model.currentText(), "Sky")
                self.assertEqual(clock.gear_date, DEFAULT_GEAR_DATE)
                self.assertEqual(clock.calendar_mode.currentText(), "Automatic")
                self.assertEqual(
                    clock.reform_date.date().toPython(), date(1582, 10, 15)
                )
                self.assertTrue(clock.numerals.isChecked())
                self.assertEqual(clock.face.layers, dials.Layers())
                self.assertEqual(clock.face.markings, dials.Markings())
                self.assertTrue(
                    clock.planets.isEnabled() and clock.small_sun.isEnabled()
                )
                self.assertFalse(
                    any(
                        b.isChecked()
                        for b in (
                            clock.auto_time,
                            clock.small_sun,
                            clock.twilight_bands,
                            clock.planets,
                            clock.analemma,
                        )
                    )
                )
                self.assertEqual(clock.view.currentIndex(), 1)
                self.assertEqual(clock.arrangement.currentIndex(), 1)
                self.assertEqual(clock.info_timeout.value(), 0)
                clock.close()

    def test_numerals_require_old_czech_ring(self):
        from unittest.mock import patch
        from profiles import Profile

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            w = Clock()
            ring = w.marking_boxes["show_old_czech"]
            for gothic in (True, False):
                w.numerals.setChecked(gothic)
                ring.setChecked(False)
                self.assertFalse(w.numerals.isEnabled())
                w.cycle_gothic()
                self.assertEqual(w.face.gothic, gothic)
                ring.setChecked(True)
                self.assertTrue(w.numerals.isEnabled())
                self.assertEqual(w.numerals.isChecked(), gothic)
            ring.setChecked(False)
            w.close()
            restored = Clock()
            self.assertFalse(restored.numerals.isEnabled())
            self.assertFalse(restored.numerals.isChecked())
            restored.apply_profile(Profile(show_old_czech=False))
            self.assertFalse(restored.numerals.isEnabled())
            self.assertTrue(restored.numerals.isChecked())
            restored.apply_profile(Profile())
            self.assertTrue(restored.numerals.isEnabled())
            restored.close()

    def test_settings_tabs_and_hints(self):
        from unittest.mock import patch
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import (
            QWidget,
            QCheckBox,
            QComboBox,
            QPushButton,
            QSpinBox,
            QDateEdit,
        )
        from PySide6.QtTest import QTest
        from profiles import Profile
        from places import Store

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            w = Clock()
            db = Store(":memory:")
            self.addCleanup(db.db.close)
            db.save_profile("Arabic", Profile(numerals="Arabic").encode())
            w.fill_profiles(db.profiles(), None)
            w.preferences.show()
            app.processEvents()
            self.assertTrue(w.numerals.isChecked())
            self.assertEqual(w.window_mode.itemText(1), "Desktop ornament")
            self.assertEqual(w.info_button.text(), "Info bubble sections")
            self.assertFalse(w.gear_button.isVisible())
            self.assertFalse(w.reform_date.isVisible())
            app.processEvents()
            sky_y = w.calendar_mode.y()
            w.model.setCurrentText("Medieval gears")
            app.processEvents()
            self.assertGreater(w.gear_button.y(), w.model.geometry().bottom())
            self.assertGreater(w.calendar_mode.y(), w.gear_button.geometry().bottom())
            w.model.setCurrentText("Sky")
            app.processEvents()
            self.assertEqual(w.calendar_mode.y(), sky_y)
            w.model.setCurrentText("Modern gears")
            w.calendar_mode.setCurrentText("Custom reform")
            self.assertTrue(w.gear_button.isVisible() and w.reform_date.isVisible())
            always = (
                w.window_mode,
                w.view,
                w.arrangement,
                w.info_timeout,
                w.ornament_arrows,
                w.profile_picker,
                w.profiles_button,
                w.defaults_button,
                w.info_button,
            )
            samples = (w.numerals, w.marking_boxes["show_earth"], w.layer_boxes["hand"])
            for index in range(3):
                if index:
                    QTest.keyClick(w.settings_tabs, Qt.Key_Down)
                self.assertEqual(w.settings_pages.currentIndex(), index)
                self.assertTrue(all(control.isVisible() for control in always))
                for i, control in enumerate(samples):
                    self.assertEqual(control.isVisible(), i == index)
                for widget in w.preferences.findChildren(QWidget):
                    if (
                        isinstance(
                            widget,
                            (QCheckBox, QComboBox, QSpinBox, QPushButton, QDateEdit),
                        )
                        and widget.isVisible()
                    ):
                        self.assertTrue(widget.toolTip(), repr(widget))
            w.profile_picker.setCurrentIndex(0)
            self.assertFalse(w.face.gothic)
            self.assertEqual(w.settings_pages.currentIndex(), 2)
            w.cycle_gothic()
            self.assertTrue(w.numerals.isChecked() and w.face.gothic)
            self.assertEqual(w.profile_picker.currentIndex(), -1)
            w.preferences.close()
            w.close()

    def test_settings_dialog(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.show()
        self.addCleanup(w.settings.remove, "desktop/infoTimeout")
        observed = []

        def change():
            dialog = app.activeModalWidget()
            observed.append(dialog)
            w.model.setCurrentText("Medieval gears")
            observed.append(w.gear_button.isVisible())
            w.info_timeout.setValue(25)
            dialog.close()

        QTimer.singleShot(20, change)
        w.settings_button.click()
        self.assertEqual(observed, [w.preferences, True])
        self.assertEqual(
            w.bar.layout().itemAt(w.bar.layout().count() - 2).widget(),
            w.settings_button,
        )
        for field in (w.model, w.view, w.arrangement, w.numerals):
            self.assertTrue(w.preferences.isAncestorOf(field))
        w.close()
        w = Clock()
        w.show()
        w.toggle_desktop()
        d = w.ornament
        d.activateWindow()
        app.processEvents()
        QTest.keyClick(d, Qt.Key_I)
        self.assertEqual(d.bubble.timeout.interval(), 25000)
        d.bubble.hide()
        w.info_timeout.setValue(0)
        QTest.keyClick(d, Qt.Key_I)
        self.assertTrue(d.bubble.isVisible())
        self.assertFalse(d.bubble.timeout.isActive())
        w.toggle_desktop()
        w.close()

    def test_help_find(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.show_help()
        h = w.help_window
        app.processEvents()
        QTest.keyClick(h.reader, Qt.Key_F, Qt.ControlModifier)
        self.assertTrue(h.find_box.hasFocus())
        h.find_box.setText("MANES")
        self.assertEqual(h.reader.textCursor().selectedText(), "Mánes")
        total = len(h.matches)
        QTest.keyClick(h.find_box, Qt.Key_Return, Qt.ShiftModifier)
        self.assertEqual(h.match_index, total - 1)
        QTest.keyClick(h.find_box, Qt.Key_Return)
        self.assertEqual(h.match_index, 0)
        h.find_box.setText("máNES")
        self.assertLess(len(h.matches), total)
        self.assertEqual(h.reader.textCursor().selectedText(), "Mánes")
        h.find_box.setText("Mànes")
        self.assertFalse(h.matches)
        self.assertFalse(h.find_next.isEnabled())
        h.find_box.clear()
        self.assertFalse(h.reader.textCursor().hasSelection())
        w.close()

    def test_controls(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from unittest.mock import patch

        app = QApplication.instance() or QApplication([])
        settings = Clock().settings
        settings.setValue("layout", 0)
        w = Clock()
        w.show()
        app.processEvents()
        self.assertEqual(w.arrangement.count(), 2)
        self.assertTrue(w.face.horizontal)
        w.cycle_layout()
        self.assertFalse(w.face.horizontal)
        self.assertEqual(settings.value("layout", type=int), 2)
        w.cycle_layout()
        self.assertTrue(w.face.horizontal)
        start = datetime(2026, 1, 1, 12, tzinfo=CET)
        with patch("orloj.time.monotonic", return_value=0) as clock:
            w.freeze(start)
            for name, n, seconds in [
                ("Day per N seconds", 4, 21600),
                ("N days per second", 3, 259200),
            ]:
                w.rate.setCurrentText(name)
                w.factor.selectAll()
                QTest.keyClicks(w.factor, str(n))
                QTest.keyClick(w.factor, Qt.Key_Return)
                before = w.now()
                clock.return_value += 1
                self.assertEqual(w.now() - before, timedelta(seconds=seconds))
                QTest.keyClick(w.factor, Qt.Key_Space)
                self.assertEqual(w.speed, 0)
                w.pause()
                self.assertEqual(w.rate.currentText(), name)
                self.assertEqual(w.speed, seconds)
            w.rate.setCurrentText("Day per N seconds")
            self.assertEqual(w.factor.value(), 4)
            self.assertEqual(w.speed, 21600)
        w.timer.stop()
        w.close()

    def test_personal_gear_default(self):
        from unittest.mock import patch
        from PySide6.QtWidgets import QPushButton, QDateEdit, QMessageBox
        from model import DEFAULT_GEAR_DATE
        from profiles import Profile

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            w = Clock()
            w.show()
            instant = datetime(2032, 2, 29, 12, tzinfo=CET)
            w.freeze(instant)
            other = date(2027, 5, 1)
            seen = []

            def set_dates():
                dialog = app.activeModalWidget()
                buttons = {b.text(): b for b in dialog.findChildren(QPushButton)}
                field = dialog.findChild(QDateEdit)
                buttons["Dial date"].click()
                buttons["Set default"].click()
                field.setDate(other)
                buttons["Use default"].click()
                seen.append(field.date().toPython())
                field.setDate(other)
                buttons["OK"].click()

            QTimer.singleShot(20, set_dates)
            w.choose_gear_date()
            self.assertEqual(seen, [instant.date()])
            self.assertEqual(w.gear_date, other)
            self.assertEqual(w.now(), instant)
            w.close()
            restored = Clock()
            self.assertEqual(restored.gear_date, other)
            self.assertEqual(restored.default_gear_date, instant.date())

            def cancel_changes():
                dialog = app.activeModalWidget()
                buttons = {b.text(): b for b in dialog.findChildren(QPushButton)}
                buttons["Set default"].click()
                buttons["Dial date"].click()
                buttons["Cancel"].click()

            QTimer.singleShot(20, cancel_changes)
            restored.choose_gear_date()
            self.assertEqual(restored.default_gear_date, instant.date())
            self.assertEqual(restored.gear_date, other)
            restored.apply_profile(Profile())
            self.assertEqual(restored.gear_date, DEFAULT_GEAR_DATE)
            with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
                restored.restore_defaults()
            self.assertEqual(restored.gear_date, instant.date())
            restored.close()

    def test_gear_button_date(self):
        from profiles import Profile

        app = QApplication.instance() or QApplication([])
        w = Clock()
        self.addCleanup(w.close)
        w.apply_profile(Profile(model="Modern gears", gear_date="2027-03-14"))
        self.assertEqual(w.gear_button.text(), "Start date · 14. 03. 2027…")
        w.calendar_mode.setCurrentText("Julian")
        w.model.setCurrentText("Medieval gears")
        self.assertEqual(w.gear_button.text(), "Start date · 01. 03. 2027 (Julian)…")
        w.model.setCurrentText("Sky")
        self.assertTrue(w.gear_button.isHidden())

    def test_gear_setup(self):
        from PySide6.QtWidgets import QDateEdit
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from places import HOME

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.set_place(HOME)
        w.show()
        w.activateWindow()
        app.processEvents()
        rates = [w.rate.itemText(i) for i in range(w.rate.count())]
        self.assertNotIn("Day / s", rates)
        self.assertEqual(rates[-1], "Year / min")
        w.rate.setCurrentIndex(len(rates) - 1)
        self.assertEqual(w.speed, 525600)
        self.assertTrue(w.factor.isHidden())
        instant = datetime(2032, 2, 29, tzinfo=CET)
        w.freeze(instant)
        sky = w.face.s
        w.model.setCurrentText("Medieval gears")
        self.assertTrue(w.gear_button.isVisibleTo(w.preferences))

        def set_start():
            d = app.activeModalWidget()
            d.findChild(QDateEdit).setDate(instant.date())
            d.accept()

        QTimer.singleShot(20, set_start)
        QTest.keyClick(w, Qt.Key_G, Qt.ControlModifier)
        self.assertEqual(w.gear_date, instant.date())
        self.assertEqual(w.gear_button.text(), "Start date · 29. 02. 2032…")
        self.assertEqual(w.now(), instant)
        for field in ("zodiac", "moon", "phase"):
            self.assertAlmostEqual(getattr(w.face.s, field), getattr(sky, field))
        w.close()
        restored = Clock()
        self.assertEqual(restored.gear_date, instant.date())
        self.assertEqual(restored.gear_button.text(), "Start date · 29. 02. 2032…")
        restored.settings.remove("gearDate")
        restored.close()

    def test_feast_dialog(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from orloj import FeastDialog, QDialogButtonBox
        from saints import entry

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.show()
        w.freeze(datetime(2024, 2, 29, 10, 35, 42, tzinfo=CET))
        d = FeastDialog(w, w.now())
        self.assertEqual(d.results.count(), 365)
        for i in range(365):
            d.results.setCurrentRow(i)
            self.assertTrue(
                d.results.item(i).text().endswith(entry(d.selected_time().date()))
            )
        d.search.setText("zzzz")
        self.assertFalse(d.buttons.button(QDialogButtonBox.Ok).isEnabled())

        def select():
            picker = app.activeModalWidget()
            QTest.keyClicks(picker.search, "vaclav")
            picker.year.setValue(2028)
            QTest.keyClick(picker.search, Qt.Key_Down)
            QTest.keyClick(picker.results, Qt.Key_End)
            QTest.keyClick(picker.results, Qt.Key_Return)
            if picker.isVisible():
                picker.reject()

        QTimer.singleShot(20, select)
        w.choose_feast()
        self.assertEqual(w.now(), datetime(2028, 9, 28, 10, 35, 42, tzinfo=CET))
        self.assertEqual(w.speed, 0)
        w.timer.stop()
        w.close()

    def test_search_arrows(self):
        from orloj import FeastDialog
        from location_dialog import LocationDialog
        from places import HOME
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        app = QApplication.instance() or QApplication([])
        w = Clock()
        feast = FeastDialog(w, datetime(2026, 6, 21, tzinfo=CET))
        location = LocationDialog(w, HOME, ":memory:")
        for dialog, results in ((feast, feast.results), (location, location.list)):
            dialog.show()
            dialog.activateWindow()
            app.processEvents()
            start = results.currentRow()
            self.assertGreater(start, 0)
            for key, step in ((Qt.Key_Up, -1), (Qt.Key_Down, 1)):
                results.setCurrentRow(start)
                dialog.search.setFocus()
                QTest.keyClick(dialog.search, key)
                self.assertEqual(results.currentRow(), start + step)
                self.assertTrue(results.hasFocus())
                QTest.keyClick(results, key)
                self.assertEqual(results.currentRow(), start + 2 * step)
                edge = 0 if step < 0 else results.count() - 1
                results.setCurrentRow(edge)
                dialog.search.setFocus()
                QTest.keyClick(dialog.search, key)
                self.assertEqual(results.currentRow(), edge)
            dialog.search.setFocus()
            dialog.search.setText("zzzzzzzz")
            for key in (Qt.Key_Up, Qt.Key_Down):
                QTest.keyClick(dialog.search, key)
                self.assertTrue(dialog.search.hasFocus())
                self.assertEqual(results.currentRow(), -1)
            dialog.close()
        w.close()

    def test_locations(self):
        from places import CITIES, HOME, Place
        from model import daylight, polar_status
        from dataclasses import replace
        from location_dialog import coordinate

        self.assertAlmostEqual(
            coordinate("50° 5′ 13″ N", True), 50 + 5 / 60 + 13 / 3600
        )
        self.assertEqual(coordinate("0 30 W", False), -0.5)
        self.assertEqual(coordinate("14,42", False), 14.42)
        for v in ["91", "50 60", "20 W", "-20 N", "NaN", ""]:
            with self.assertRaises(ValueError):
                coordinate(v, True)
        states = {r["region"] for p, r in CITIES if r["categories"] == "state"}
        self.assertEqual(len(states), 50)
        self.assertEqual(sum("czech" in r["categories"] for p, r in CITIES), 19)
        self.assertGreaterEqual(
            len({r["code"] for p, r in CITIES if "world" in r["categories"]}), 195
        )
        instant = datetime(2026, 6, 21, 12, tzinfo=CET)
        for p, r in CITIES:
            for month in (6, 12):
                t = instant.replace(month=month)
                s = state(t, False, p)
                for event in (s.rise, s.setting):
                    if event:
                        self.assertEqual(event.date(), s.time.date())
        self.assertEqual(replace(HOME, mode=1).wall(instant).hour, 13)
        self.assertEqual(replace(HOME, mode=2, lon=-75).wall(instant).hour, 6)
        for lat, desc in ((90, "Polar day"), (-90, "Polar night")):
            obs = replace(HOME, lat=lat)
            self.assertEqual(daylight(instant.date(), obs), (None, None))
            self.assertEqual(polar_status(instant.date(), obs), desc)
        self.assertIsNotNone(daylight(date(2026, 3, 18), replace(HOME, lat=90))[0])
        self.assertIsNone(daylight(date(2026, 3, 18), replace(HOME, lat=90))[1])

    def test_zone_order(self):
        from location_dialog import zone_order

        expected = (
            ["Africa/Cairo"]
            + [
                "Etc/" + name
                for name in (
                    "GMT GMT+12 GMT+3 GMT+2 GMT+1 GMT+0 GMT0 GMT-0 "
                    "GMT-1 GMT-2 GMT-10 GMT-14 Greenwich UTC Zulu"
                ).split()
            ]
            + ["Europe/Prague", "GMT", "GMT+0", "GMT0", "GMT-0", "Pacific/Auckland"]
        )
        self.assertEqual(sorted(reversed(expected), key=zone_order), expected)

    def test_location_notes(self):
        from pathlib import Path
        from places import HOME, Store
        from location_dialog import LocationDialog, LocationNotes
        from PySide6.QtTest import QTest
        from PySide6.QtCore import Qt

        app = QApplication.instance() or QApplication([])
        w = Clock()
        self.addCleanup(w.close)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "locations.sqlite3"
            d = LocationDialog(w, HOME, path)
            d.show()
            preset = d.ident
            note = "Příliš žluťoučký kůň\nO'Brien <test>"

            def save_note():
                editor = app.activeModalWidget()
                editor.text.setPlainText(note)
                QTest.keyClick(editor.text, Qt.Key_S, Qt.ControlModifier)
                QTest.qWait(170)
                if editor.isVisible():
                    editor.reject()

            d.name.setText("Riverside")
            QTimer.singleShot(50, save_note)
            d.notes.click()
            self.assertEqual(d.store.record(preset)["notes"], note)
            self.assertIn("✎", d.list.currentItem().text())
            self.assertEqual(d.name.text(), "Riverside")
            d.write("new")
            saved = d.ident
            self.assertNotEqual(saved, preset)
            editor = LocationNotes(d)
            self.assertFalse(editor.text.toPlainText())
            editor.text.setPlainText("June solstice")
            editor.accept()
            d.name.setText("Riverside II")
            d.write("update")
            d.reject()
            d = LocationDialog(w, HOME, path)
            d.search.setText("riverside solstice")
            self.assertEqual(d.ident, saved)
            self.assertEqual(d.name.text(), "Riverside II")
            d.search.setText("zlutoucky")
            self.assertEqual(d.ident, preset)
            editor = LocationNotes(d)
            self.assertEqual(editor.text.toPlainText(), note)
            editor.text.clear()
            editor.reject()
            self.assertEqual(d.store.record(preset)["notes"], note)
            note = ""
            QTimer.singleShot(50, save_note)
            d.notes.click()
            self.assertEqual(d.list.count(), 0)
            self.assertEqual(d.ident, preset)
            self.assertEqual(d.store.record(preset)["notes"], "")
            d.store.delete(saved)
            d.reject()
            store = Store(path)
            self.assertFalse(any(r["notes"] for _, r in store.rows()))
            store.db.close()

    def test_location_editor(self):
        from pathlib import Path
        from places import HOME, CITIES
        from location_dialog import LocationDialog
        from PySide6.QtWidgets import QMessageBox
        from unittest.mock import patch
        from dataclasses import replace

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.show()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "locations.sqlite3"
            d = LocationDialog(w, HOME, path)
            d.show()
            zones = [d.zone.itemText(i) for i in range(d.zone.count())]
            from zoneinfo import available_timezones

            self.assertEqual(set(zones), available_timezones())
            for alias in ("GMT-0", "Etc/GMT-0"):
                if alias in zones:
                    d.fill(replace(HOME, zone=alias, minutes=0))
                    self.assertEqual(d.read().zone, alias)
                    self.assertEqual(d.read().minutes, 0)
            d.fill(HOME)
            self.assertFalse(d.offset.isEnabled())
            d.zone.setCurrentText("Asia/Kathmandu")
            self.assertEqual(d.offset.currentData(), 345)
            d.override.click()
            self.assertTrue(d.offset.isEnabled())
            d.offset.setCurrentIndex(d.offset.findData(120))
            d.zone.setCurrentText("Europe/Prague")
            self.assertEqual(d.read().minutes, 120)
            d.mode.setCurrentIndex(1)
            self.assertFalse(d.offset.isEnabled())
            self.assertFalse(d.override.isEnabled())
            d.mode.setCurrentIndex(0)
            self.assertTrue(d.offset.isEnabled())
            d.override.click()
            self.assertEqual(d.read().minutes, 60)
            d.override.click()
            ident = d.store.save(d.read())
            self.assertTrue(next(d.store.rows("custom"))[0].override)
            d.store.delete(ident)
            d.search.setText("viden")
            self.assertEqual(d.read().zone, "Europe/Vienna")
            d.search.setText("wellington")
            self.assertEqual(d.read().zone, "Pacific/Auckland")
            d.name.setText("Zkušební místo")
            d.mode.setCurrentIndex(1)
            d.projection.setCurrentIndex(1)
            d.write("new")
            self.assertEqual([p for p, r in d.store.rows("custom")], [d.read()])
            self.assertEqual(d.search.text(), "wellington")
            self.assertEqual(d.category.currentIndex(), 0)
            self.assertEqual(next(d.store.rows("custom"))[0].projection, 1)
            d.projection.setCurrentIndex(2)
            d.lat.setText("0")
            d.write("update")
            self.assertEqual(next(d.store.rows("custom"))[0].projection, 2)
            self.assertEqual([p for p, r in d.store.rows("custom")][0].lat, 0)
            with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
                d.write("delete")
            self.assertEqual([p for p, r in d.store.rows("custom")], [])
            d.close()
        instant = datetime(2026, 12, 24, 16, 30, tzinfo=CET)
        w.freeze(instant)
        w.set_place(next(p for p, r in CITIES if p.name == "Wellington"))
        self.assertEqual(w.face.s.time.date(), date(2026, 12, 25))
        self.assertEqual(w.now(), instant)
        self.assertTrue(w.home_button.isEnabled())
        w.home_button.click()
        self.assertEqual(w.place, HOME)
        self.assertFalse(w.home_button.isEnabled())
        self.assertEqual(w.now(), instant)
        for lat in (0, -18, -41, 90, -90):
            w.set_place(replace(HOME, lat=lat))
            self.assertFalse(w.face.grab().isNull())
        w.set_place(HOME)
        w.close()

    def test_home_location(self):
        from pathlib import Path
        from places import HOME
        from location_dialog import LocationDialog
        from PySide6.QtTest import QTest
        from PySide6.QtCore import Qt

        app = QApplication.instance() or QApplication([])
        w = Clock()
        self.addCleanup(w.settings.remove, "home")
        w.set_place(HOME)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "locations.sqlite3"
            d = LocationDialog(w, HOME, path)
            d.name.setText("My terrace")
            d.mode.setCurrentIndex(2)
            custom = d.read()
            d.make_home.click()
            d.reject()
            self.assertEqual(w.place, HOME)
            self.assertTrue(w.home_button.isEnabled())
            w.close()
            w = Clock()
            self.assertEqual(w.home, custom)
            d = LocationDialog(w, w.place, path)
            d.search.setText("Wellington")
            d.return_home.click()
            self.assertEqual(d.read(), custom)
            d.reject()
            w.show()
            w.activateWindow()
            app.processEvents()
            QTest.keyClick(w, Qt.Key_H)
            self.assertEqual(w.place, custom)
            self.assertFalse(w.home_button.isEnabled())
            w.set_place(HOME)
            w.toggle_desktop()
            ornament = w.ornament
            ornament.activateWindow()
            app.processEvents()
            QTest.keyClick(ornament, Qt.Key_H)
            self.assertEqual(w.place, custom)
            self.assertIs(w.ornament, ornament)
            self.assertFalse(w.home_button.isEnabled())
            w.toggle_desktop()
            w.set_place(HOME)
            w.close()

    def test_location_country(self):
        import json
        from pathlib import Path
        from dataclasses import replace
        from places import Store, HOME, Place
        from location_dialog import LocationDialog

        previous = json.loads(HOME.encode())
        del previous["country"]
        self.assertEqual(Place.decode(json.dumps(previous)), HOME)
        app = QApplication.instance() or QApplication([])
        w = Clock()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "locations.sqlite3"
            store = Store(path)
            ident = store.save(replace(HOME, name="Riverbank", country="Saved"))
            store.favorite(ident, True)
            store.db.execute("PRAGMA user_version=3")
            store.db.close()
            d = LocationDialog(w, HOME, path)
            self.assertEqual(d.country.currentText(), "Czechia")
            d.search.setText("Riverbank")
            self.assertEqual(d.country.currentText(), "")
            d.country.setCurrentText("  Česko  ")
            d.write("update")
            d.search.setText("cesko")
            self.assertEqual(d.list.count(), 1)
            self.assertIn("Riverbank · Česko", d.list.item(0).text())
            saved = d.read()
            self.assertEqual(Place.decode(saved.encode()), saved)
            d.close()
            store = Store(path)
            self.assertEqual(next(store.rows("favorites"))[0], saved)
            store.db.close()
        w.close()

    def test_southern_catalogue_upgrade(self):
        from pathlib import Path
        from places import Store, CITIES
        from model import polar_status

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "locations.sqlite3"
            store = Store(path)
            ident = next(r["id"] for p, r in store.rows() if p.name == "Ushuaia")
            group = store.category("Voyage")
            store.favorite(ident, True)
            store.assign(ident, group, True)
            with store.db:
                store.db.execute("DELETE FROM locations WHERE id < -288")
            store.db.close()
            store = Store(path)
            self.addCleanup(store.db.close)
            self.assertEqual(len(list(store.rows())), len(CITIES))
            self.assertEqual([p.name for p, r in store.rows(group)], ["Ushuaia"])
            self.assertEqual([p.name for p, r in store.rows("favorites")], ["Ushuaia"])
            other = {p.name: p for p, r in store.rows("other")}
            self.assertIn("Port Stanley", other)
            self.assertLess(other["Puerto Toro"].lat, -55)
            pole = other["Amundsen–Scott South Pole Station"]
            self.assertEqual(pole.lat, -90)
            self.assertEqual(polar_status(date(2026, 6, 21), pole), "Polar night")
            self.assertEqual(polar_status(date(2026, 12, 21), pole), "Polar day")

    def test_sqlite_locations(self):
        import json, sqlite3
        from pathlib import Path
        from places import HOME, Store
        from dataclasses import replace, asdict

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "locations.sqlite3"
            legacy = path.with_name("custom.json")
            old = replace(HOME, name="Testovací místo", mode=2)
            legacy.write_text(json.dumps([asdict(old)]))
            store = Store(path)
            [(imported, row)] = store.rows("custom")
            self.assertEqual(imported, old)
            ident = row["id"]
            cid = store.category("Test")
            store.favorite(ident, True)
            store.assign(ident, cid, True)
            store.save(replace(old, name="Renamed"), ident)
            store.db.close()
            store = Store(path)
            self.assertEqual(len(list(store.rows("custom"))), 1)
            self.assertEqual(list(store.rows(cid)), list(store.rows("favorites")))
            self.assertEqual(next(store.rows(cid))[0].name, "Renamed")
            with self.assertRaises(sqlite3.IntegrityError):
                store.remove_category(cid)
            store.delete(ident)
            store.remove_category(cid)
            store.db.close()
            store = Store(path)
            self.assertEqual(list(store.rows("custom")), [])
            self.assertTrue(legacy.exists())
            store.db.close()

    def test_builtins_and_sort_order(self):
        from pathlib import Path
        from places import HOME, Store, key
        from location_dialog import LocationDialog, Categories
        from PySide6.QtCore import Qt

        app = QApplication.instance() or QApplication([])
        w = Clock()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "locations.sqlite3"
            d = LocationDialog(w, HOME, path)
            for query in ("", "ateny", "  "):
                d.search.setText(query)
                names = [p.name for p, r in d.matches]
                if query.strip():
                    self.assertEqual(names[0], "Athens")
                else:
                    self.assertEqual(names, sorted(names, key=key))
                    self.assertLess(names.index("Athens"), names.index("Zagreb"))
                    self.assertLess(
                        names.index("České Budějovice"), names.index("Zagreb")
                    )
            d.name.setText("Český Krumlov")
            d.write("new")
            ident = d.ident
            c = Categories(d)
            i = next(i for i, row in enumerate(c.rows) if row["id"] == "czech")
            c.items.setCurrentRow(i)
            self.assertFalse(c.rename.isEnabled())
            self.assertFalse(c.delete.isEnabled())
            c.items.item(i).setCheckState(Qt.Checked)
            c.close()
            d.close()
            store = Store(path)
            self.assertIn(ident, [r["id"] for _, r in store.rows("czech")])
            store.assign(ident, "czech", False)
            self.assertNotIn(ident, [r["id"] for _, r in store.rows("czech")])
            self.assertEqual(next(store.rows("custom"))[1]["id"], ident)
            store.db.close()
        w.close()

    def test_category_selection(self):
        from pathlib import Path
        from dataclasses import replace
        from places import HOME
        from location_dialog import LocationDialog

        app = QApplication.instance() or QApplication([])
        w = Clock()
        with tempfile.TemporaryDirectory() as folder:
            d = LocationDialog(w, HOME, Path(folder) / "locations.sqlite3")
            prague = d.ident
            for group in ("czech", "europe", "world", ""):
                d.category.setCurrentIndex(d.category.findData(group))
                self.assertEqual(d.ident, prague)
                self.assertEqual(d.read(), HOME)

            trips = d.store.category("Trips")
            for name in ("Amber", "Zebra"):
                ident = d.store.save(replace(HOME, name=name))
                d.store.favorite(ident, True)
                d.store.assign(ident, trips, True)
            d.groups()
            d.category.setCurrentIndex(d.category.findData("custom"))
            self.assertEqual(d.read().name, "Amber")
            d.list.setCurrentRow(1)
            d.name.setText("Unsaved edit")
            for group in ("favorites", trips, "", "custom"):
                d.category.setCurrentIndex(d.category.findData(group))
                self.assertEqual(d.ident, ident)
                self.assertIn("Zebra", d.list.currentItem().text())
                self.assertEqual(d.name.text(), "Unsaved edit")
            d.search.setText("Zebra")
            d.category.setCurrentIndex(d.category.findData("europe"))
            self.assertEqual(d.list.count(), 0)
            self.assertIsNone(d.ident)
            d.close()
        w.close()

    def test_category_controls(self):
        from pathlib import Path
        from places import HOME
        from location_dialog import LocationDialog, Categories
        from PySide6.QtWidgets import QMessageBox
        from PySide6.QtCore import Qt
        from unittest.mock import patch

        app = QApplication.instance() or QApplication([])
        w = Clock()
        with tempfile.TemporaryDirectory() as folder:
            d = LocationDialog(w, HOME, Path(folder) / "locations.sqlite3")
            d.show()
            d.category.setCurrentIndex(d.category.findData("europe"))
            d.search.setText("wien")
            d.favorite.click()
            self.assertEqual(next(d.store.rows("favorites"))[0].name, "Vienna")
            cid = d.store.category("Places to visit")
            c = Categories(d)
            c.show()
            c.items.item(0).setCheckState(Qt.Checked)
            self.assertFalse(c.delete.isEnabled())
            self.assertEqual(next(d.store.rows(cid))[0].name, "Vienna")
            c.items.item(0).setCheckState(Qt.Unchecked)
            self.assertTrue(c.delete.isEnabled())
            c.close()
            d.name.setText("My Vienna")
            d.write("new")
            self.assertTrue(d.update_button.isEnabled())
            d.name.setText("My Vienna II")
            d.write("update")
            with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
                d.write("delete")
            self.assertEqual(d.search.text(), "wien")
            self.assertEqual(d.category.currentData(), "europe")
            self.assertEqual(d.read().name, "Vienna")
            d.category.setCurrentIndex(d.category.findData("custom"))
            d.search.clear()
            for name in ("One", "Two"):
                d.name.setText(name)
                d.write("new")
            with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
                d.write("delete")
                self.assertEqual(d.read().name, "One")
                d.write("delete")
            self.assertEqual(d.category.currentData(), "custom")
            self.assertFalse(d.remove.isEnabled())
            self.assertEqual(d.list.count(), 0)
            d.close()
        w.close()

    def test_main_shortcuts_and_nested_feast(self):
        from PySide6.QtCore import Qt, QTime
        from PySide6.QtWidgets import QPushButton, QDateTimeEdit
        from PySide6.QtTest import QTest
        from places import HOME, CITIES

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.show()
        w.activateWindow()
        app.processEvents()
        self.assertFalse(w.now_button.isEnabled())
        w.set_place(next(p for p, r in CITIES if p.name == "Wellington"))
        QTest.keyClick(w, Qt.Key_H)
        self.assertEqual(w.place, HOME)
        self.assertFalse(w.home_button.isEnabled())
        t = datetime(2026, 1, 1, 12, tzinfo=CET)
        w.freeze(t)
        QTest.keyClick(w, Qt.Key_Left)
        self.assertEqual(w.now(), t - timedelta(days=1))
        QTest.keyClick(w, Qt.Key_Right)
        self.assertEqual(w.now(), t)
        observed = []

        def pick():
            d = app.activeModalWidget()
            d.search.setText("vaclav")
            d.results.setCurrentRow(d.results.count() - 1)
            d.accept()

        def edit():
            d = app.activeModalWidget()
            field = d.findChild(QDateTimeEdit)
            field.setTime(QTime(14, 32, 1))
            feast = next(b for b in d.findChildren(QPushButton) if b.text() == "Feast…")
            QTimer.singleShot(10, pick)
            if observed:
                field.setFocus()
                QTest.keyClick(field, Qt.Key_F)
            else:
                feast.click()
            observed.append(field.dateTime().toPython())
            if len(observed) == 1:
                d.reject()
            else:
                d.accept()

        QTimer.singleShot(10, edit)
        w.choose()
        self.assertEqual(w.now(), t)
        QTimer.singleShot(10, edit)
        w.choose()
        self.assertEqual(w.now(), datetime(2026, 9, 28, 14, 32, 1, tzinfo=CET))
        self.assertTrue(w.now_button.isEnabled())
        w.now_button.click()
        self.assertFalse(w.now_button.isEnabled())
        self.assertIsNone(w.speed)
        w.close()

    def test_ornament_day_keys(self):
        from unittest.mock import patch
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QMessageBox

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            w = Clock()
            w.show()
            w.toggle_desktop()
            host = w.ornament
            host.activateWindow()
            app.processEvents()
            w.live()
            QTest.keyClick(host, Qt.Key_Left)
            self.assertIsNone(w.speed)
            profile = w.current_profile()
            w.ornament_arrows.setChecked(True)
            self.assertEqual(w.current_profile(), profile)
            QTest.keyClick(host, Qt.Key_Right)
            self.assertEqual(w.speed, 0)
            start = datetime(2026, 12, 31, 14, tzinfo=CET)
            w.freeze(start)
            QTest.keyClick(host, Qt.Key_Right)
            self.assertEqual(w.now(), start + timedelta(days=1))
            QTest.keyClick(host, Qt.Key_Left)
            self.assertEqual(w.now(), start)
            w.ornament_arrows.setChecked(False)
            QTest.keyClick(host, Qt.Key_Right)
            self.assertEqual(w.now(), start)
            w.ornament_arrows.setChecked(True)
            w.apply_profile(profile)
            with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
                w.restore_defaults()
            self.assertTrue(w.ornament_arrows.isChecked())
            w.toggle_desktop()
            w.close()
            fresh = Clock()
            self.assertTrue(fresh.ornament_arrows.isChecked())
            fresh.close()

    def test_ornament_playback(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QCheckBox, QComboBox, QSpinBox
        from PySide6.QtTest import QTest

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.show()
        w.toggle_desktop()
        d = w.ornament
        d.activateWindow()
        app.processEvents()
        for name, n, accept, speed in [
            ("Paused", None, True, 0),
            ("Day per N seconds", 8, True, 10800),
            ("Day per N seconds", 4, True, 21600),
            ("N days per second", 7, False, 21600),
            ("N days per second", 3, True, 259200),
            ("× 60", None, True, 60),
            ("Live", None, True, None),
        ]:
            seen = []
            enabled = w.ornament_arrows.isChecked()

            def edit():
                dialog = app.activeModalWidget()
                seen.append(dialog.windowTitle().startswith("Playback rate"))
                arrows = dialog.findChild(QCheckBox)
                seen.append(arrows.text() == "Enable Left/Right keys")
                seen.append(arrows.isChecked() == enabled)
                arrows.click()
                mode = dialog.findChild(QComboBox)
                factor = dialog.findChild(QSpinBox)
                seen.append(mode.currentText() == w.rate.currentText())
                mode.setCurrentText(name)
                seen.append(factor.isVisible() == (n is not None))
                if n is not None:
                    factor.selectAll()
                    QTest.keyClicks(factor, str(n))
                QTest.keyClick(dialog, Qt.Key_Return if accept else Qt.Key_Escape)
                if dialog.isVisible():
                    dialog.reject()

            QTimer.singleShot(20, edit)
            QTest.keyClick(d, Qt.Key_R)
            app.processEvents()
            self.assertEqual(seen, [True] * 5)
            self.assertEqual(w.ornament_arrows.isChecked(), enabled != accept)
            self.assertEqual(w.speed, speed)
            self.assertIs(w.ornament, d)
        w.toggle_desktop()
        w.rate.setCurrentText("Day per N seconds")
        self.assertEqual(w.factor.value(), 4)
        w.rate.setCurrentText("N days per second")
        self.assertEqual(w.factor.value(), 3)
        w.close()

    def test_location_header(self):
        from places import HOME
        from dataclasses import replace

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.show()
        w.set_place(HOME)
        w.freeze(datetime(2026, 8, 2, 23, 30, tzinfo=CET))
        title, line = w.head.text().splitlines()
        self.assertEqual(title, "PRAŽSKÝ ORLOJ")
        self.assertTrue(line.startswith("Praha, Czechia"))
        self.assertIn("23:30:00 CET", line)
        self.assertTrue(w.info.text().startswith("Civil time   03.08. 00:30 CEST"))
        w.set_place(replace(HOME, name="My terrace", country=""))
        self.assertEqual(w.location_text, "My terrace")
        w.toggle_desktop()
        d = w.ornament
        original = d.text, d.diameter
        d.text = True
        d.diameter = 200
        w.view.setCurrentIndex(1)
        w.set_place(replace(HOME, name="Charles Bridge", country="Czech Republic"))
        d.fit()
        self.assertIn(
            "Charles Bridge, Czech Republic", d.labels[0].text().replace("\n", " ")
        )
        self.assertIn("Civil time", d.labels[1].text())
        d.text, d.diameter = original
        w.toggle_desktop()
        w.set_place(HOME)
        w.view.setCurrentIndex(0)
        w.close()

    def test_lunar_events(self):
        from model import moon_info, HOME, observer, ephem_day, EPHEM_ZERO
        from dataclasses import replace
        from datetime import timezone
        import ephem

        t = datetime(2026, 12, 24, 20, 30, tzinfo=CET)
        m = moon_info(t)
        self.assertEqual(m.phase, "Full moon")
        self.assertGreater(m.percent, 99)
        self.assertAlmostEqual(m.age, 15.8, delta=0.05)
        o = observer()
        for actual, method in (
            (m.rise, o.previous_rising),
            (m.setting, o.next_setting),
        ):
            o.date = ephem_day(t.astimezone(timezone.utc).replace(tzinfo=None))
            expected = EPHEM_ZERO.replace(tzinfo=timezone.utc) + timedelta(
                days=float(method(ephem.Moon()))
            )
            self.assertLess(abs((actual - expected).total_seconds()), 5)
        for lat in (-90, 90):
            polar = moon_info(t, replace(HOME, lat=lat))
            self.assertEqual(polar.rise < t < polar.setting, lat > 0)
            self.assertEqual(polar.setting < t < polar.rise, lat < 0)
            self.assertGreater(abs(polar.rise - polar.setting), timedelta(days=7))
        self.assertGreater(moon_info(t.replace(day=9, hour=1, minute=0)).age, 29)
        self.assertLess(moon_info(t.replace(day=9, hour=4, minute=0)).age, 0.2)
        for instant in [
            datetime(1400, 1, 1, tzinfo=CET),
            datetime(3000, 12, 31, 23, tzinfo=CET),
        ]:
            data = moon_info(instant)
            self.assertTrue(0 <= data.age < 30)
            self.assertTrue(
                min(data.rise, data.setting) <= instant < max(data.rise, data.setting)
            )

    def test_moon_eclipse_sections(self):
        from dataclasses import replace

        app = QApplication.instance() or QApplication([])
        w = Clock()
        self.addCleanup(w.close)
        w.freeze(datetime(2026, 8, 12, 19, 20, tzinfo=CET))
        w.toggle_desktop()
        self.addCleanup(w.toggle_desktop)
        b = w.ornament.moon_bubble
        b.toggle()

        def value(key):
            return b.fields[key][1].text()

        self.assertIn("19:12 CET", value("Solar maximum"))
        self.assertEqual(value("Solar altitude"), "+1.4°")
        self.assertIn("18:19–19:27", value("Solar duration"))
        w.freeze(datetime(2026, 8, 12, 19, 27, tzinfo=CET))
        self.assertIn("2027", value("Solar maximum"))
        w.freeze(datetime(2026, 1, 1, tzinfo=CET))
        w.set_place(replace(w.place, mode=1))
        self.assertIn("20:12 CEST", value("Solar maximum"))
        w.freeze(datetime(3000, 12, 31, tzinfo=CET))
        for body in ("Solar", "Lunar"):
            self.assertEqual(value(body + " type"), "None in date range")
            self.assertTrue(b.fields[body + " maximum"][1].isHidden())
        w.freeze(datetime(1410, 1, 1, tzinfo=CET))
        self.assertTrue(b.fields["Lunar maximum"][1].isVisible())
        self.assertIn("Julian", value("Lunar maximum"))
        self.assertIn("below horizon", value("Solar altitude"))

    def test_moon_surface(self):
        from desktop import moon_picture
        from lunar_art import texture

        app = QApplication.instance() or QApplication([])
        self.assertFalse(texture(134).isNull())
        full = moon_picture(100, True).toImage()
        self.assertEqual(full, moon_picture(100, False).toImage())
        for waxing, x in [(True, 99), (False, 45)]:
            half = moon_picture(50, waxing).toImage()
            self.assertEqual(half.pixel(x, 65), full.pixel(x, 65))
            self.assertNotEqual(half.pixel(144 - x, 65), full.pixel(144 - x, 65))

    def test_moon_bubble(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from dataclasses import replace

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.show()
        w.freeze(datetime(2026, 12, 12, 20, 30, tzinfo=CET))
        w.toggle_desktop()
        self.addCleanup(w.close)
        self.addCleanup(w.toggle_desktop)
        d = w.ornament
        d.activateWindow()
        app.processEvents()
        QTest.keyClick(d, Qt.Key_M)
        b = d.moon_bubble
        self.assertTrue(b.isVisible())
        from PySide6.QtWidgets import QLabel

        self.assertEqual(len(b.fields), 15)
        self.assertEqual(
            [label.text() for label in b.findChildren(QLabel, "heading")],
            ["Next solar eclipse", "Next lunar eclipse"],
        )
        for body in ("Solar", "Lunar"):
            self.assertEqual(b.fields[body + " type"][0].text(), "Type")
        self.assertEqual(len(b.rules), 3)
        self.assertEqual(b.fields["Solar type"][1].text(), "Partial")
        self.assertIn("02. 08. 2027", b.fields["Solar maximum"][1].text())
        self.assertEqual(b.fields["Lunar type"][1].text(), "Penumbral")
        self.assertIn("(-1)", b.fields["Lunar duration"][1].text())
        self.assertEqual(b.timeout.interval(), 10000)
        self.assertEqual(b.location.text(), w.location_text)
        self.assertEqual(b.fields["Phase"][1].text(), "Waxing crescent")
        self.assertEqual(b.fields["Age"][1].text(), "3.8 days")
        self.assertEqual(b.fields["Rise interval"][0].text(), "Until moonrise")
        self.assertEqual(b.fields["Set interval"][0].text(), "Since moonset")
        self.assertIn("13. 12. 2026", b.fields["Moonrise"][1].text())
        picture = b.picture.pixmap().toImage().scaled(144, 144)
        self.assertGreater(
            picture.pixelColor(134, 72).lightness(),
            picture.pixelColor(10, 72).lightness(),
        )
        w.freeze(datetime(2026, 12, 24, 20, 30, tzinfo=CET))
        self.assertEqual(b.fields["Rise interval"][0].text(), "Since moonrise")
        self.assertEqual(b.fields["Set interval"][0].text(), "Until moonset")
        self.assertIn("25. 12. 2026", b.fields["Moonset"][1].text())
        w.set_place(replace(w.place, mode=1))
        w.freeze(datetime(2026, 3, 29, 1, tzinfo=CET))
        self.assertEqual(b.fields["Moonset"][1].text(), "05:31 CEST")
        self.assertEqual(b.fields["Set interval"][1].text(), "3:31")
        QTest.keyClick(d, Qt.Key_I)
        self.assertTrue(d.info_bubble.isVisible())
        self.assertFalse(b.isVisible())
        QTest.keyClick(d, Qt.Key_M)
        self.assertFalse(d.info_bubble.isVisible())
        self.assertTrue(b.isVisible())
        QTest.keyClick(d, Qt.Key_Escape)
        self.assertFalse(b.isVisible())
        QTest.keyClick(d, Qt.Key_M)
        QTest.mouseClick(b.picture, Qt.LeftButton)
        self.assertFalse(b.isVisible())

    def test_bubble_stacking(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QWidget

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.show()
        w.toggle_desktop()
        d = w.ornament
        b = d.bubble
        self.addCleanup(w.close)
        self.addCleanup(w.toggle_desktop)
        d.activateWindow()
        app.processEvents()
        original = d.below
        b.show_for_host(0)
        app.processEvents()
        self.assertEqual(b.windowType(), Qt.Tool)
        self.assertIs(b.windowHandle().transientParent(), d.windowHandle())
        self.assertFalse(
            b.windowFlags() & (Qt.WindowStaysOnTopHint | Qt.WindowTransparentForInput)
        )
        for below in (not original, original):
            d.toggle_below()
            app.processEvents()
            self.assertTrue(b.isVisible())
            self.assertEqual(bool(b.windowFlags() & Qt.WindowStaysOnBottomHint), below)
            self.assertFalse(b.timeout.isActive())
        other = QWidget()
        other.show()
        other.activateWindow()
        app.processEvents()
        self.assertTrue(other.isActiveWindow())
        self.assertTrue(b.isVisible())
        QTest.mouseClick(b.location, Qt.LeftButton)
        self.assertFalse(b.isVisible())
        self.assertTrue(other.isActiveWindow())
        other.close()
        b.show_for_host(5000)
        d.toggle_below()
        d.toggle_below()
        self.assertTrue(b.isVisible())
        self.assertTrue(b.timeout.isActive())
        b.hide()
        self.assertFalse(b.timeout.isActive())

    def test_apparent_solar_time(self):
        from dataclasses import replace
        from model import apparent_solar_zone
        from places import HOME

        app = QApplication.instance() or QApplication([])
        w = Clock()
        self.addCleanup(w.close)
        w.show()
        w.toggle_desktop()
        b = w.ornament.bubble
        for model in ("Sky", "Medieval gears", "Modern gears"):
            w.model.setCurrentText(model)
            w.freeze(datetime(2027, 3, 20, 21, 24, 32, tzinfo=CET))
            b.refresh()
            self.assertEqual(b.fields["Local mean solar time"][1].text(), "21:22:13 LMT")
            self.assertEqual(b.fields["Local apparent solar time"][1].text(), "21:14:47 LAT")
        w.freeze(datetime(2027, 3, 20, 0, 5, tzinfo=CET))
        b.refresh()
        self.assertEqual(
            b.fields["Local apparent solar time"][1].text(), "19.03. 23:54:59 LAT"
        )
        t = datetime(2027, 11, 3, 12, 55, tzinfo=CET)
        for lon, day in ((180, 4), (-180, 3)):
            local = t.astimezone(apparent_solar_zone(t, replace(HOME, lon=lon)))
            self.assertEqual((local.day, local.hour), (day, 0))
        w.toggle_desktop()

    def test_ornament_info(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from places import HOME, CITIES

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.set_place(HOME)
        w.show()
        w.toggle_desktop()
        d = w.ornament
        d.activateWindow()
        app.processEvents()
        text = d.text
        b = d.bubble
        QTest.keyClick(d, Qt.Key_I)
        app.processEvents()
        self.assertTrue(b.isVisible())
        self.assertTrue(d.isActiveWindow())
        self.assertEqual(b.timeout.interval(), 10000)
        for _ in range(2):
            QTest.keyClick(d, Qt.Key_Escape)
            self.assertFalse(b.isVisible())
            self.assertIs(w.ornament, d)
            self.assertTrue(d.isVisible())
        QTest.keyClick(d, Qt.Key_I)
        self.assertTrue(b.isVisible())

        def value(key):
            return b.fields[key][1].text()

        self.assertEqual(value("Playback"), "Live")
        self.assertEqual(value("Model"), "Sky")
        self.assertEqual(b.location.text(), "Praha, Czechia")
        self.assertEqual(value("GPS"), "50°05′13″ N   ·   14°25′16″ E")
        self.assertEqual(value("Altitude"), "195 m")
        self.assertEqual(value("Projection"), "Northern (Prague)")
        from dataclasses import replace

        w.set_place(replace(HOME, lat=-0.5, lon=-179.99999, elevation=-42))
        self.assertEqual(value("GPS"), "0°30′00″ S   ·   180°00′00″ W")
        self.assertEqual(value("Altitude"), "-42 m")
        self.assertEqual(value("Projection"), "Southern")
        w.set_place(replace(HOME, lat=-45, projection=1))
        self.assertEqual(value("Projection"), "Northern (Prague)")
        w.set_place(replace(HOME, projection=2))
        self.assertEqual(value("Projection"), "Southern")
        w.set_place(HOME)
        self.assertEqual(value("Civil time"), w.civil_text)
        self.assertNotIn("Praha", value("Civil time"))
        self.assertIn(w.rise_text, value("Dawn"))
        self.assertIn(w.set_text, value("Dusk"))
        self.assertEqual(value("Dawn stages").count("/"), 2)
        self.assertNotIn("Dawn", w.info.text())
        w.freeze(datetime(2026, 12, 21, 12, tzinfo=CET))
        self.assertEqual(value("Part of day"), "Daylight")
        self.assertEqual(value("Astronomical night"), "18:02–05:59  /  11:57")
        self.assertTrue(b.fields["Astronomical night"][1].isVisible())
        self.assertNotIn("Astronomical night", w.info.text())
        self.assertEqual(value("Daylight"), "07:58–16:02  /  8:04")
        self.assertIn("Sunrise   07:58", w.info.text())
        self.assertIn("Sunset   16:02", w.info.text())
        w.freeze(datetime(2026, 6, 21, 12, 30, 45, tzinfo=CET))
        self.assertIn("12:30:45 CET", b.dial.text())
        self.assertEqual(value("Standard time"), "12:30 CET")
        self.assertEqual(value("Local mean solar time"), "12:28:26 LMT")
        self.assertEqual(value("Civil time"), "13:30 CEST")
        w.set_place(replace(HOME, mode=1, minutes=180, override=True))
        w.freeze(datetime(2026, 6, 21, 22, 30, tzinfo=CET))
        self.assertEqual(value("Standard time"), "22.06. 00:30 UTC+03:00")
        self.assertEqual(value("Civil time"), "23:30 CEST")
        w.set_place(HOME)
        w.freeze(datetime(2026, 6, 21, 12, 30, 45, tzinfo=CET))
        self.assertTrue(b.fields["Astronomical night"][1].isHidden())
        for parent, phases in (
            ("Dawn", "Astro / Naut / Civil"),
            ("Dusk", "Civil / Naut / Astro"),
        ):
            key, duration = b.fields[parent + " stages"]
            self.assertEqual(key.text(), "• " + phases)
            self.assertEqual(key.indent(), 7)
            self.assertEqual(duration.x(), b.fields[parent][1].x())
        self.assertEqual(
            value("Dawn stages").split(), ["1:58", "/", "1:06", "/", "0:45"]
        )
        self.assertEqual(
            value("Dusk stages").split(), ["0:45", "/", "1:06", "/", "1:58"]
        )
        self.assertEqual(value("Calendar"), w.feast)
        self.assertTrue(all(field.isVisible() for field in b.fields["Playback"]))
        self.assertEqual(value("Playback"), "Paused")
        w.gear_date = date(2027, 3, 14)
        for name in ("Medieval gears", "Modern gears"):
            w.model.setCurrentText(name)
            self.assertEqual(value("Model"), name)
            self.assertEqual(value("Start date"), "14. 03. 2027")
            self.assertTrue(all(f.isVisible() for f in b.fields["Start date"]))
        w.calendar_mode.setCurrentText("Julian")
        self.assertEqual(value("Start date"), "01. 03. 2027 (Julian)")
        w.calendar_mode.setCurrentText("Automatic")
        w.model.setCurrentText("Sky")
        self.assertTrue(all(f.isHidden() for f in b.fields["Start date"]))
        w.set_place(next(p for p, r in CITIES if p.name == "Tromsø"))
        self.assertEqual(value("Daylight"), "Polar day")
        for key in ("Dawn", "Dusk", "Dawn stages", "Dusk stages"):
            self.assertTrue(b.fields[key][1].isHidden())
        for rate in ("Day per N seconds", "N days per second"):
            w.rate.setCurrentText(rate)
            w.factor.setValue(17)
            self.assertIn("17", value("Playback"))
            self.assertTrue(b.fields["Playback"][1].isVisible())
        area = d.screen().availableGeometry()
        d.move(area.bottomRight() - d.rect().bottomRight())
        app.processEvents()
        self.assertTrue(area.contains(b.geometry()))
        QTest.keyClick(d, Qt.Key_I)
        self.assertFalse(b.isVisible())
        QTest.keyClick(d, Qt.Key_I)
        b.timeout.start(20)
        QTest.qWait(80)
        self.assertFalse(b.isVisible())
        self.assertEqual(d.text, text)
        QTest.keyClick(d, Qt.Key_I)
        w.toggle_desktop()
        self.assertFalse(b.isVisible())
        w.set_place(HOME)
        w.close()

    def test_ornament_date(self):
        from PySide6.QtCore import Qt, QDate, QTime
        from PySide6.QtWidgets import QDateTimeEdit
        from PySide6.QtTest import QTest
        from places import HOME

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.set_place(HOME)
        w.show()
        w.toggle_desktop()
        d = w.ornament
        d.activateWindow()
        app.processEvents()
        parents = []

        def edit():
            dialog = app.activeModalWidget()
            parents.append(dialog.parentWidget())
            field = dialog.findChild(QDateTimeEdit)
            field.setDate(QDate(2028, 2, 29))
            field.setTime(QTime(12, 34, 56))
            if len(parents) == 1:
                dialog.reject()
            else:
                dialog.accept()

        for count in (1, 2):
            QTimer.singleShot(20, edit)
            QTest.keyClick(d, Qt.Key_D)
            app.processEvents()
            self.assertEqual(parents, [d] * count)
            self.assertIs(w.ornament, d)
            if count == 1:
                self.assertIsNone(w.speed)
        self.assertEqual(w.now(), datetime(2028, 2, 29, 12, 34, 56, tzinfo=CET))
        self.assertEqual(w.speed, 0)
        QTest.keyClick(d, Qt.Key_N)
        self.assertIsNone(w.speed)
        w.toggle_desktop()
        w.close()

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
        from PySide6.QtTest import QTest
        from PySide6.QtCore import Qt

        w.activateWindow()
        app.processEvents()
        for key, expected in [
            (Qt.Key_T, (True, True, True)),
            (Qt.Key_F11, (False, False, False)),
            (Qt.Key_T, (True, True, False)),
            (Qt.Key_T, (False, False, False)),
            (Qt.Key_Escape, (True, True, True)),
        ]:
            QTest.keyClick(w, key)
            app.processEvents()
            self.assertEqual(
                tuple(widget.isVisible() for widget in (w.head, w.info, w.bar)),
                expected,
            )
        w.view.setCurrentIndex(1)
        initial = w.face.gothic
        instant = w.face.s
        for fullscreen in [False, True]:
            if fullscreen:
                w.full()
                app.processEvents()
            first = w.face.grab().toImage()
            QTest.keyClick(w, Qt.Key_G)
            self.assertEqual(w.face.gothic, not initial)
            self.assertEqual(w.face.s, instant)
            self.assertNotEqual(first, w.face.grab().toImage())
            self.assertEqual(w.bar.isVisible(), not fullscreen)
            QTest.keyClick(w, Qt.Key_G)
            self.assertEqual(first, w.face.grab().toImage())
        w.normal()
        w.live()
        self.assertIsNone(w.speed)
        w.hide()

    def test_space_in_live_ornament(self):
        from PySide6.QtTest import QTest
        from PySide6.QtCore import Qt

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.show()
        for full in (False, True):
            if full:
                w.full()
            w.activateWindow()
            app.processEvents()
            QTest.keyClick(w, Qt.Key_Space)
            self.assertEqual(w.speed, 0)
            w.live()
        w.toggle_desktop()
        d = w.ornament
        d.activateWindow()
        app.processEvents()
        QTest.keyClick(d, Qt.Key_Space)
        self.assertIsNone(w.speed)
        w.rate.setCurrentText("× 60")
        QTest.keyClick(d, Qt.Key_Space)
        self.assertEqual(w.speed, 0)
        QTest.keyClick(d, Qt.Key_Space)
        self.assertEqual(w.speed, 60)
        QTest.keyClick(d, Qt.Key_N)
        QTest.keyClick(d, Qt.Key_Space)
        self.assertIsNone(w.speed)
        w.toggle_desktop()
        w.close()

    def test_linux_lock_path(self):
        import sys
        from orloj import instance_lock_path

        if not sys.platform.startswith("linux"):
            self.skipTest("Linux runtime directory")
        self.assertEqual(
            str(instance_lock_path()), f"/run/user/{os.getuid()}/orloj-instance.lock"
        )

    def test_launcher_options(self):
        import launcher
        from contextlib import redirect_stdout, redirect_stderr
        from io import StringIO
        from unittest.mock import patch
        import subprocess

        with patch.object(launcher, "launch") as start:
            for args in (["--wind"], ["--desktop", "--oops"], ["--update", "-v"]):
                with self.assertRaises(SystemExit) as error, redirect_stderr(
                    StringIO()
                ) as err:
                    launcher.main(args)
                self.assertEqual(error.exception.code, 2)
                self.assertIn(args[-1], err.getvalue())
            start.assert_not_called()
            for args in ([], ["--window"], ["--desktop"], ["--update"]):
                launcher.main(args)
                start.assert_called_with(args)

        with patch("launcher.os.access", return_value=True), patch(
            "launcher.subprocess.check_output", return_value="--report --dry-run"
        ), patch("launcher.subprocess.run") as pip:
            for report, expected in [
                ('{"install":[]}', "Up to date"),
                (
                    '{"install":[{"metadata":{"name":"pip","version":"27"}}]}',
                    "Updates available: pip 27",
                ),
            ]:
                pip.return_value = subprocess.CompletedProcess([], 0, report, "")
                with redirect_stdout(StringIO()) as out:
                    launcher.main(["--check-updates"])
                self.assertIn(expected, out.getvalue())
                self.assertIn("--report", pip.call_args.args[0])
            for args in (["-v", "--check-updates"], ["--check-updates", "--verbose"]):
                launcher.main(args)
                self.assertNotIn("--quiet", pip.call_args.args[0])
            for result in (
                subprocess.CompletedProcess(
                    [], 0, '{"install":[]}', "WARNING: Retrying"
                ),
                subprocess.CompletedProcess([], 1, "", ""),
                subprocess.CompletedProcess([], 0, "bad report", ""),
            ):
                pip.return_value = result
                with self.assertRaises(SystemExit):
                    launcher.main(["--check-updates"])

    @unittest.skipUnless(os.name == "posix", "Bash launcher")
    def test_update_guard(self):
        import subprocess
        import sys
        from pathlib import Path
        from unittest.mock import patch
        import launcher

        with tempfile.TemporaryDirectory() as folder, patch.object(
            launcher, "runtime_directory", return_value=Path(folder)
        ):
            root = Path(folder)
            src = Path(__file__).resolve().parent
            for name in ("run.sh", "orloj.py", "launcher.py"):
                text = (src / name).read_text()
                if name == "launcher.py":
                    text = text.replace(
                        "path = runtime_directory()", "path = Path.cwd()"
                    )
                (root / name).write_text(text)
            py = root / ".venv/bin/python"
            py.parent.mkdir(parents=True)
            py.write_text('#!/bin/sh\necho "$@" >> calls\n')
            py.chmod(0o755)
            calls = root / "calls"

            def run(*cmd):
                return subprocess.run(
                    cmd, cwd=root, capture_output=True, text=True, timeout=10
                )

            def blocked(*cmd):
                result = run(*cmd)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Orloj:", result.stderr)
                self.assertFalse(calls.exists())

            fd = launcher.guard()
            try:
                blocked("bash", "run.sh", "--update")
                self.assertEqual(
                    run("bash", "run.sh", "--check-updates", "-v").returncode, 0
                )
                self.assertIn("--outdated", calls.read_text())
                calls.unlink()
            finally:
                os.close(fd)
            fd = launcher.guard(True)
            try:
                blocked("bash", "run.sh", "--update")
                blocked("bash", "run.sh", "--desktop")
                blocked(sys.executable, "-S", "orloj.py")
            finally:
                os.close(fd)
            self.assertEqual(run("bash", "run.sh", "--update").returncode, 0)
            steps = calls.read_text().splitlines()
            self.assertIn("--upgrade pip", steps[0])
            self.assertIn("requirements.txt", steps[1])
            self.assertIn("pip check", steps[2])

    def test_single_instance(self):
        import subprocess
        import sys
        import time
        from pathlib import Path

        # Isolate the subprocesses from any clock running on the user's desktop.
        script = """
import sys
from pathlib import Path
import orloj
orloj.instance_lock_path = lambda: Path.cwd() / "orloj-instance.lock"
orloj.DATABASE = Path.cwd() / "locations.sqlite3"
sys.exit(orloj.main())
"""
        with tempfile.TemporaryDirectory() as folder:
            lock = Path(folder) / "orloj-instance.lock"

            def launch(mode):
                env = dict(
                    os.environ,
                    XDG_CONFIG_HOME=str(Path(folder) / mode),
                    PYTHONPATH=str(Path(__file__).resolve().parent),
                )
                return subprocess.Popen(
                    [sys.executable, "-c", script, mode], env=env, cwd=folder
                )

            running = []
            try:
                for mode in ("--window", "--desktop"):
                    running.append(launch(mode))
                deadline = time.monotonic() + 10
                while (
                    all(p.poll() is None for p in running)
                    and time.monotonic() < deadline
                ):
                    time.sleep(0.05)
                self.assertCountEqual([p.poll() for p in running], [0, None])
                owner = next(p for p in running if p.poll() is None)
                self.assertEqual(int(lock.read_bytes().splitlines()[0]), owner.pid)
                owner.kill()
                owner.wait(timeout=5)
                replacement = launch("--window")
                running.append(replacement)
                deadline = time.monotonic() + 10
                while time.monotonic() < deadline and replacement.poll() is None:
                    if lock.exists() and lock.read_bytes().startswith(
                        f"{replacement.pid}\n".encode()
                    ):
                        break
                    time.sleep(0.05)
                self.assertEqual(
                    int(lock.read_bytes().splitlines()[0]), replacement.pid
                )
                self.assertIsNone(replacement.poll())
            finally:
                for p in running:
                    if p.poll() is None:
                        p.kill()
                    p.wait(timeout=5)

    def test_ornament_dialog_workspaces(self):
        from unittest.mock import patch
        from PySide6.QtTest import QTest
        from location_dialog import LocationDialog

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.show()
        w.toggle_desktop()
        d = w.ornament
        app.processEvents()
        wid = int(d.winId())
        d.shape_timer.stop()
        d.shape_timer.timeout.disconnect()
        d.x11 = True

        def finish():
            dialog = app.activeModalWidget()
            opened.append(requests.called)
            requests.reset_mock()
            if not accept:
                dialog.reject()
            elif isinstance(dialog, LocationDialog):
                dialog.search.setText("Wellington")
                dialog.apply()
            else:
                dialog.accept()

        with patch(
            "orloj.LocationDialog",
            side_effect=lambda parent, place: LocationDialog(parent, place, ":memory:"),
        ), patch("desktop.set_workspaces") as requests, patch(
            "desktop.on_all_workspaces", return_value=True
        ) as actual:
            for choose in (w.choose, w.choose_location):
                for every, accept in ((True, True), (True, False), (False, False)):
                    d.every = every
                    opened = []
                    requests.reset_mock()
                    # Start timing inside the modal loop, after loading the catalogue.
                    QTimer.singleShot(0, lambda: QTimer.singleShot(220, finish))
                    choose()
                    actual.reset_mock()
                    QTest.qWait(500)
                    self.assertEqual(opened, [every])
                    self.assertEqual(d.every, every)
                    if every:
                        requests.assert_called_once_with(wid, True)
                        actual.assert_called_once_with(wid)
                    else:
                        requests.assert_not_called()
                        actual.assert_not_called()
        d.x11 = False
        w.toggle_desktop()
        w.close()

    def test_ornament_minimize(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.show()
        w.toggle_desktop()
        d = w.ornament
        app.processEvents()
        self.assertFalse(d.windowFlags() & Qt.WindowMinimizeButtonHint)
        geometry = d.geometry()
        wid = int(d.winId())
        for _ in range(2):
            d.showMinimized()
            QTest.qWait(50)
            self.assertFalse(d.isMinimized())
            self.assertTrue(d.isVisible())
            self.assertEqual(d.geometry(), geometry)
            self.assertEqual(int(d.winId()), wid)
        d.showMinimized()
        w.toggle_desktop()
        w.showMinimized()
        QTest.qWait(50)
        self.assertIsNone(w.ornament)
        self.assertTrue(w.isMinimized())
        w.showNormal()
        w.close()

    @unittest.skipUnless(os.sys.platform == "linux", "X11")
    def test_ornament_motif_hint(self):
        from unittest.mock import patch, Mock
        from desktop import disable_minimize

        with patch("Xlib.display.Display") as connect:
            d = connect.return_value
            window = d.create_resource_object.return_value
            d.intern_atom.return_value = 123
            for before, after in [
                (None, [1, 9, 0, 0, 0]),
                ([2, 0, 0, 0, 0], [3, 9, 0, 0, 0]),
                ([3, 5, 0, 0, 0], [3, 13, 0, 0, 0]),
                ([3, 44, 0, 0, 0], [3, 36, 0, 0, 0]),
            ]:
                window.get_full_property.return_value = (
                    Mock(value=before) if before else None
                )
                disable_minimize(77)
                d.intern_atom.assert_called_with("_MOTIF_WM_HINTS")
                window.change_property.assert_called_with(123, 123, 32, after)

    def test_ornament_panel(self):
        from unittest.mock import patch

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.show()
        app.processEvents()
        from PySide6.QtTest import QTest

        with patch("desktop.disable_minimize") as minimize, patch(
            "desktop.set_wm_state"
        ) as request, patch("desktop.on_all_workspaces", return_value=True) as actual:
            w.toggle_desktop()
            d = w.ornament
            d.hide()
            d.x11 = True
            with patch.object(d, "input_shape"):
                d.show()
                app.processEvents()
                wid = int(d.winId())
                request.assert_called_with(wid, "_NET_WM_STATE_SKIP_TASKBAR", True)
                minimize.assert_called_with(wid)
                original = d.below
                with patch("desktop.set_workspaces") as desktops, patch.object(
                    d, "setWindowFlag"
                ) as flags:
                    if not d.every:
                        d.toggle_every()
                    desktops.reset_mock()
                    for every in (True, False):
                        if not every:
                            d.toggle_every()
                            desktops.reset_mock()
                        for below in (not original, original):
                            request.reset_mock()
                            desktops.reset_mock()
                            actual.reset_mock()
                            actual.return_value = below
                            d.toggle_below()
                            QTest.qWait(500)
                            request.assert_called_once_with(
                                wid, "_NET_WM_STATE_BELOW", below
                            )
                            self.assertEqual(d.below, below)
                            self.assertEqual(d.every, every)
                            self.assertEqual(int(d.winId()), wid)
                            self.assertTrue(d.isVisible())
                            flags.assert_not_called()
                            if every:
                                actual.assert_called_once_with(wid)
                                self.assertEqual(desktops.call_count, 1 if below else 2)
                                for args in desktops.call_args_list:
                                    self.assertEqual(args.args, (wid, True))
                            else:
                                desktops.assert_not_called()
                                actual.assert_not_called()
                    d.toggle_every()
                    d.toggle_below()
                    desktops.reset_mock()
                    d.toggle_every()
                    QTest.qWait(450)
                    desktops.assert_called_once_with(wid, False)
                    d.toggle_below()
                d.x11 = False
            request.reset_mock()
            w.toggle_desktop()
            w.show_help()
            app.processEvents()
            request.assert_not_called()
        w.close()

    def test_desktop(self):
        from PySide6.QtTest import QTest
        from PySide6.QtCore import Qt, QPoint

        app = QApplication.instance() or QApplication([])
        w = Clock()
        w.show()
        w.freeze(datetime(2026, 6, 21, 10, 30, tzinfo=CET))
        app.processEvents()
        old = w.size()
        QTest.keyClick(w, Qt.Key_O)
        app.processEvents()
        d = w.ornament
        self.assertTrue(d.isVisible() and not w.isVisible())
        self.assertTrue(d.windowFlags() & Qt.FramelessWindowHint)
        self.assertTrue(d.testAttribute(Qt.WA_TranslucentBackground))
        self.assertFalse(w.bar.isVisible())
        self.assertFalse(d.labels[0].isVisible())
        w.view.setCurrentIndex(0)
        w.arrangement.setCurrentText("Horizontal")
        app.processEvents()
        image = d.grab().toImage()
        self.assertEqual(image.width(), image.height() * 2)
        self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
        self.assertEqual(
            image.pixelColor(image.width() // 4, image.height() // 2).alpha(), 255
        )
        QTest.keyClick(d, Qt.Key_A)
        app.processEvents()
        self.assertEqual(d.height(), 2 * d.width())
        QTest.keyClick(d, Qt.Key_T)
        self.assertTrue(all(x.isVisible() for x in d.labels))
        w.freeze(datetime(2026, 12, 24, 23, 59, tzinfo=CET))
        self.assertIn("Štědrý den", d.labels[1].text())
        w.step(1)
        self.assertIn("Narození Krista P.", w.info.text())
        self.assertIn("Narození Krista P.", d.labels[1].text())
        self.assertFalse(w.bar.isVisible())
        QTest.keyClick(d, Qt.Key_V)
        self.assertEqual(w.face.mode, 1)
        before = d.width()
        QTest.keyClick(d, Qt.Key_Minus)
        self.assertLess(d.width(), before)
        pos = d.pos()
        QTest.mousePress(d, Qt.LeftButton, pos=QPoint(40, 40))
        QTest.mouseMove(d, QPoint(60, 70))
        QTest.mouseRelease(d, Qt.LeftButton, pos=QPoint(60, 70))
        self.assertEqual(d.pos(), pos + QPoint(20, 30))
        d.toggle_below()
        self.assertTrue(d.windowFlags() & Qt.WindowStaysOnBottomHint)
        d.activateWindow()
        app.processEvents()
        QTest.keyClick(d, Qt.Key_Escape)
        app.processEvents()
        self.assertIs(w.ornament, d)
        QTest.keyClick(d, Qt.Key_O)
        app.processEvents()
        self.assertTrue(w.bar.isVisible())
        self.assertEqual(old, w.size())
        self.assertIsNone(w.ornament)
        w.toggle_desktop()
        self.assertTrue(w.ornament.text and w.ornament.below)
        self.assertEqual(w.ornament.pos(), pos + QPoint(20, 30))
        w.toggle_desktop()
        w.hide()


if __name__ == "__main__":
    unittest.main()
