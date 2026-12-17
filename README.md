# Pražský orloj

Extract the archive into a writable folder. In that folder run

    bash run.sh

The launcher creates an isolated Python environment in .venv and installs
Qt for Python, PyEphem and (on Linux) python-xlib on first use. Requires Python 3.10+ with venv,
pip, an internet connection for setup, system time zone data and DejaVu
fonts (ttf-dejavu on Manjaro). After installation it works offline.
If Qt reports a missing xcb cursor library, install xcb-util-cursor.
With dependencies already available you can simply run python3 orloj.py.

## Desktop ornament

Choose Desktop or press O. The dials appear in a separate frameless window.
O or Escape brings back the ordinary window. Right-click a dial for a menu.
Keyboard shortcuts work when the clock has focus. Click a dial to focus it.

- Drag either dial to move the ornament. Resize with the mouse wheel or + and −.
- A cycles Auto, Horizontal and Vertical in every mode. Auto follows the available
  screen shape on the desktop and the dial area in the normal and full-screen windows.
- V cycles both dials, astrolabe alone and calendar alone. T toggles the text.
- The right-click menu includes Keep below other windows and All workspaces.
  Both are off initially. All workspaces requires X11 and a compatible window
  manager. X11 SHAPE lets clicks in empty corners reach the desktop.
- Use an active compositor such as picom on X11 for transparency. Window manager
  decorations and shadows can depend on compositor settings.
- The app remembers the last mode (normal or desktop), dial selection, layout,
  desktop size, position, text and window preferences. Use bash run.sh --window
  or bash run.sh --desktop to override the startup mode.
- To upgrade from 0.3, extract to a fresh folder and run bash run.sh. To reuse
  an existing .venv, copy orloj.py, desktop.py, saints.py, requirements.txt and run.sh.
  The launcher prioritizes the bundled Qt libraries and installs missing dependencies.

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
and celestial background are drawn in Qt. Saints on the painted ring, Sunday letters and
cisioján are omitted. The ornament runs as a standalone window. Statues and bells are omitted.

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

## Historical daily entries

The footer follows the 365 positions of the 1866 Mánes plate, including on
29 February when the dial repeats 28 February. The app uses the simulated
CET date. Feast names, abbreviations and unusual spellings are intentional.
30 August is incomplete in the historical transcription. The ellipsis
marks the missing reading. Entries are stored locally in saints.py.

The 1866 column of the comparison table takes precedence where the
simulator gives a different reading. Spacing and punctuation may vary.
https://www.orloj.eu/download/Desky_1866_1946+tabulka.pdf
https://www.orloj.eu/cs/simulator_kalendaria.htm
