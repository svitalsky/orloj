# Pražský orloj

Extract the archive into a writable folder. In that folder run

    bash run.sh

The launcher creates an isolated Python environment in .venv and installs
Qt for Python and PyEphem on first use. Requires Python 3.10+ with venv,
pip, an internet connection for setup, system time zone data and DejaVu
fonts (ttf-dejavu on Manjaro). After installation it works offline.
If Qt reports a missing xcb cursor library, install xcb-util-cursor.
With dependencies already available you can simply run python3 orloj.py.

## Exploring

- N returns to the current time. D opens the date selector (1800–2199, fixed CET).
- Left and Right step by 24 hours and pause. Space pauses or continues simulated time.
- The speed menu includes one day per second and 365 days per minute.
- V cycles both dials, astrolabe and calendar. Resize the window to stack the dials.
- G switches the outer 24-hour ring between modern Arabic and reconstructed Gothic numerals. This setting is saved.
- T toggles both text lines in full screen while keeping controls hidden.
- F11 hides the controls in full screen. Escape restores them. Q quits.
- Window geometry is stored via QSettings under Orloj/Praha.

Try June and December at noon. The Sun reaches opposite ends of its
radial travel. At sunset the golden hand points at 24 on the outer scale.
The old Czech scale is set to the selected day's Prague sunset. The golden
hand runs on CET year round, while the lower line gives Prague civil time.
The 365-day plate holds February 28 for one extra day in leap years.
The small burgundy pointer marks the date. Every fifth day is numbered.

## How close is the model?

This is an interpretation. The brasswork, hand, date scale, inscriptions
and celestial background are drawn in Qt. Saints, Sunday letters and
cisioján are omitted. No statues, bells, desktop embedding or transparent
wallpaper mode are included.

Sky uses PyEphem for the ecliptic longitudes, local sidereal time and
rise/set of the Sun at 50.087 N, 14.421 E. The Sun can depart slightly from
the CET hand. The Moon is projected onto the ecliptic, ignoring lunar latitude.
Its illuminated shape uses phase angle approximated by elongation, with
waxing on the right. The projection uses a fixed obliquity of 23.44 degrees.
The unequal hours use the geometric horizon. Sunrise and sunset include
a standard refraction allowance and the solar radius.

Gears uses the 366, 365 and 379 tooth ratios with a 29.5-day phase cycle.
It starts from calculated zodiac and lunar positions at midnight CET on
1 January 2025 and runs without manual corrections. The Sun stays on the
hand. Sunset and calendar follow the same rules as Sky. This illustrates
drift and cannot predict the exact settings on the actual tower.

Tests after installation

    .venv/bin/python -m unittest -v

## Credits

manes.jpg is the original photograph by Ltosnar, 2 January 2019, of Josef
Mánes's calendar plate, via Wikimedia Commons.
https://commons.wikimedia.org/wiki/File:Kalendářní_deska_(originál_uložený_v_muzeu_hlavního_města_Prahy).jpg

Photo and adapted calendar artwork (cropped in the application, overlaid
with a new date scale and fixed central disc) are licensed under CC BY-SA 4.0
https://creativecommons.org/licenses/by-sa/4.0/

Reference material
https://www.orloj.eu/cs/zuby_kol_astrolabu.htm
https://www.orloj.eu/cs/orloj_ctyriadvacetnik.htm
https://www.orloj.eu/cs/orloj_manes_kalendar.htm
