# Pražský orloj

A desktop model of Prague’s astronomical clock. Watch the astrolabe and
Josef Mánes’s calendar plate in real time, set a date, or run a whole year
in a minute. You can display either dial on its own or both together.

[Astrolabe](screenshots/astrolabe.png) · [Calendar](screenshots/calendar.png) ·
[Normal window](screenshots/normal-window.png) · [Desktop ornament](screenshots/desktop-ornament.png)

## Contents

- [Getting started](#getting-started) · [Updating dependencies](#updating-dependencies) · [Display modes](#display-modes) · [Controls and shortcuts](#controls-and-shortcuts) · [Settings profiles](#settings-profiles)
- [Historical dates](#historical-dates) · [Automatic calendar](#how-automatic-chooses-the-calendar) · [Automatic dial time](#automatic-dial-time)
- [Moving the clock](#moving-the-clock) · [Home location](#home-location) · [Favorites and categories](#favorites-and-categories)
- [Reading the clock](#reading-the-clock) · [Astrolabe](#astrolabe) · [Analemma](#analemma) · [Zodiac](#the-sun-in-the-zodiac) · [Planets](#planets) · [Clock models](#sky-medieval-gears-and-modern-gears) · [Calendar](#calendar-and-feast-days) · [Monthly pictures](#the-twelve-monthly-pictures)
- [Backups](#exporting-and-importing-saved-data) · [Startup and desktop settings](#startup-and-desktop-settings) · [Info bubble sections](#info-bubble-sections) · [Moon info](#moon-info) · [Eclipses](#eclipses) · [Model details and tests](#model-details-and-tests) · [Screenshots](#screenshots)
- [The app and the Prague clock](#how-the-app-differs-from-the-clock-in-prague) · [The 2016–18 restoration](#the-201618-restoration)
- [Artwork and sources](#artwork-and-sources) · [The Orloj in 3D](#inside-the-orloj-in-3d) · [Astrolabe video](#how-to-read-the-astrolabe)

## Getting started

Extract the archive into a writable directory. Open a terminal in the
directory containing `run.sh` and run

```bash
bash run.sh
```

You’ll need Python 3.10 or later with `venv` and `pip`, system time zone
data and the DejaVu fonts (`ttf-dejavu` on Manjaro). The first launch
requires internet access. The launcher creates a virtual environment in
`.venv`, installs PySide6 Essentials, PyEphem, Astronomy Engine and, on Linux, python-xlib,
and starts the clock. Subsequent launches work offline.

Run `bash run.sh --help` to see the available options. An unknown option
prints an error and usage instructions without starting the clock.

For a quick tour, select **Day per N seconds** with **N = 1** to watch
the Sun complete a daily circuit in one second,
then **Year / min** to see how its distance from the centre changes with
the seasons. Press **N** to return to the present.

### Updating dependencies

Run either command from the application directory.
Both commands use Orloj’s own `.venv` and exit without opening the clock.

```bash
bash run.sh --check-updates
```

You can check while Orloj is running. The summary says **Up to date**
or **Updates available** and lists the proposed versions when applicable.
For full pip output, use `bash run.sh --check-updates -v` or replace
`-v` with `--verbose`.

The check previews updates to pip and the libraries allowed by
`requirements.txt` without installing anything. Older versions of pip
that lack a preview option list all outdated packages, including versions
outside Orloj’s limits.

```bash
bash run.sh --update
```

Close Orloj before updating. If the clock or another update is running,
the command exits with a message. While an update is in progress, both
`bash run.sh` and direct launches of `orloj.py` refuse to start the clock.
Retry after the update finishes.

The command creates the environment if needed, upgrades pip first, then updates
the libraries within the version limits and checks their dependencies.
Astronomy Engine stays at the exact version specified in
`requirements.txt` because eclipse calculations use its internal functions.
Normal launches skip update checks.

## Display modes

| Mode | What you see | How to enter |
| --- | --- | --- |
| Normal window | A resizable window with the title, location and dial time above the dials, daily information below and one row of controls. | Press `Esc` in full screen or `O` in ornament mode. |
| Full screen | The dials fill the available screen. The controls stay hidden. The text starts hidden each time. | Press `F11` from the window or ornament. |
| Desktop ornament | A movable, borderless window with a transparent background. The controls stay hidden. The ornament remembers whether to show the text. | Choose **Desktop ornament** in **Settings** or press `O` from the window or full screen. |

Switching modes preserves the displayed time, playback speed and astronomical
model. In ornament mode, press `R` to change the speed. Press `S` in any mode
to choose **Sky**, **Medieval gears** or **Modern gears**. The ornament and normal window keep separate sizes and positions.

## Controls and shortcuts

Press **F1** in any mode to open this guide in a separate, resizable
window. You can also choose **Help** in the normal window or the
ornament’s right-click menu. Press **Esc** in Help to close the guide.
The clock keeps running in its current mode.

In Help, press `Ctrl+F` to focus the search box. Search ignores case.
Without accents, `Manes` finds both *Manes* and *Mánes*. If you type
an accent, the spelling must match, so `Mánes` finds only *Mánes*.
Use **Next** or `Enter` to move forward and **Previous** or `Shift+Enter`
to move back. `F3` and `Shift+F3` also work. The search wraps at either end.

Press `S` in any mode to open **Settings**. You can also click the gear
at the right end of the normal window’s control row or choose **Settings…**
from the ornament’s right-click menu. Under **Window mode**, choosing
**Desktop ornament** or **Standard** switches modes and closes the dialogue.

The upper pane contains five controls that profiles and **Defaults…**
leave unchanged. The lower pane has **Profiles…**, **Defaults…** and
**Info bubble sections** above the tabs. The **Profile** selector appears
above these buttons once you save a profile. Click a tab on
the left or focus the list and use the up and down arrow keys. Hover over
any control for a hint.

| Tab | Controls |
| --- | --- |
| Astrolabe mode and rings | Model, calendar, automatic dial time, both hour rings and the style of the outer numerals. Either gear model shows the current **Start date** on the button below **Model** and **Custom reform** reveals **First Gregorian day**. |
| [Desk elements](screenshots/settings-desk.png) | Tropics and equator, horizon, Babylonian hours, twilight and its shades, night, Earth and the analemma. |
| [Astrolabe objects](screenshots/settings-objects.png) | Hand, Sun and its size, Moon, zodiac, star bar, outer zodiac ring and planets. |

Clear **Gothic outer ring numerals** to use Arabic numerals on the Old
Czech time ring. The `G` shortcut toggles the same checkbox. Hiding the
ring disables the checkbox, shortcut and ornament menu entry. Showing
the ring again restores your chosen numeral style.

Changes take effect immediately. Orloj remembers the positions of
**Settings**, **Eclipses** and **Help** separately across display modes
and restarts. If a saved position is off screen, the window opens on
the clock’s current screen instead.

Help also remembers its normal size and maximisation state. On X11,
Orloj tracks vertical and horizontal maximisation separately. For example,
if you maximise Help vertically, it reopens at full height with your
chosen width and horizontal position. Undo vertical maximisation to
return to the previous height and vertical position. On other platforms,
Orloj restores the normal window or full maximisation using Qt.

**Enable Left/Right keys in ornament mode** lets you press `←` to go back
one day or `→` to go forward one day while the ornament has focus. Either
key pauses playback, including Live. Press `N` to return to the present.
This option starts off. Orloj remembers your choice between sessions,
independently of **Defaults…** and **Profiles…**.

**Info bubble timeout** sets how long
either ornament bubble stays open. Choose 1 to 3,600 seconds
or set it to 0 for **Until dismissed**. Orloj remembers your choice.

**Restoring defaults**

Click **Defaults…** in **Settings** and confirm to restore the following
values. The dialogue stays open so you can review them.

| Setting | Default |
| --- | --- |
| Model | Sky |
| Shared gear start date | Your saved default, initially 1 January 2025 |
| Calendar | Automatic |
| First Gregorian day for a custom reform | 15 October 1582 |
| Automatic dial time | Off |
| Gothic outer ring numerals | On |
| Info bubble sections | All six on |
| Show Sun, Show Moon, Show hand, Show zodiac ring | On |
| Show bar with star, Show outer zodiac ring, Show Earth | On |
| Show Babylonian hours, Show horizon, Show twilight, Show night, Show tropics and equator | On |
| Show Old Czech time ring, Show standard time ring | On |
| Small Sun, Show planets on the zodiac, Show three twilight shades, Show analemma when paused (Sky model) | Off |

**Window mode**, **View dials**, **Arrangement**,
**Enable Left/Right keys in ornament mode** and **Info bubble timeout**
keep their current values. Everything outside Settings also stays unchanged,
including the location, home location, selected instant and playback speed.
The same instant may display a different date or time under the restored
calendar and dial-time rules.

### Settings profiles

Press `P` in any display mode to switch between saved profiles. In ornament
mode you can also right-click a dial and choose **Profiles…**. Both are
available once you have saved a profile.

The list opens with keyboard focus on the active profile, or on the first
entry if none is active. Opening the list leaves the clock unchanged.
Use `↑` and `↓` to see each selection on the clock immediately. Press
`Enter` or double-click to keep the highlighted profile. Press `Esc` to
restore your previous settings, including any unsaved changes.

When you have saved profiles, the **Profile** list appears at the top of
the lower pane in **Settings**. Choosing a name immediately loads its settings. The name
clears as soon as you change a setting the profile controls, even through
a keyboard shortcut or **Info bubble sections**. Your edits stay in effect
and the saved profile stays unchanged. Changing the window mode, visible
dials, arrangement, ornament arrow keys or bubble timeout keeps the name
selected.

Orloj remembers the selected profile across restarts, including its
model. After an edit clears the name, it stays blank even if
you change the setting back. Select the profile again to restore the
name. Orloj also leaves the field blank if the saved profile is missing
or its settings no longer match.

![Settings with a profile selected above the tabs](screenshots/settings-profile.png)

Press `S` and choose **Profiles…** to save or recall exactly the settings
listed in the defaults table above. For example, to demonstrate Babylonian
hours, open **Astrolabe objects**, leave **Show Sun** ticked and tick
**Small Sun**. Hide the Moon, hand and zodiac ring, then choose
**Profiles…** → **Save current…** and enter a name.

[![Example settings profiles](screenshots/profiles.png)](screenshots/profiles.png)

- Select a profile to preview its settings. Click **Load** or double-click
  its name to apply it immediately and return to Settings.
- To change a profile, adjust the settings, open **Profiles…**, select
  the name and click **Update profile**. Confirm to replace its settings
  and keep its name. Selecting a name in **Profiles…** only previews its settings.
- **Save current…** lets you save the current settings under a new name.
  Enter an existing name and confirm to update that profile. Names are
  matched without regard to case or diacritics.
- **Rename…** changes the name only. **Delete…** asks for confirmation.
  Neither operation changes the current clock.
- Loading a profile preserves the location, displayed instant, playback
  and the five controls in the upper pane. Subsequent edits and **Defaults…** leave
  saved profiles intact. Profiles are available at every location.

### Keyboard and mouse

Click a dial to give the clock keyboard focus before using its shortcuts.

| Key or gesture | Action | Available in |
| --- | --- | --- |
| `F1` | Open Help or bring it to the front. | All modes |
| `S` | Open **Settings**. | All modes |
| `Esc` | Leave full screen. | Full screen |
| `F11` | Enter full screen. Press again to return to the normal window. | All modes |
| `O` | Enter the desktop ornament. Press again to return to the normal window. | All modes |
| `P` | Switch profiles with `↑` and `↓`. Press `Enter` to keep the selection or `Esc` to cancel. | All modes with saved profiles |
| `R` | Open **Playback rate…** to choose a speed, set **N** or enable the arrow keys. | Ornament |
| `I` | Show or dismiss the information bubble. | Ornament |
| `E` | Browse solar and lunar **Eclipses…** and jump to maximum. | All modes |
| `M` | Show or dismiss **Moon info**. | Ornament |
| `Esc` | Dismiss either bubble without leaving ornament mode. | Ornament |
| `T` | Show or hide the upper and lower text together. | Full screen, ornament |
| `V` | Cycle through **Both dials**, **Astrolabe** and **Calendar**. | All modes |
| `A` | Switch between **Horizontal** and **Vertical**. | All modes |
| `G` | Switch the outer 24-hour ring between Arabic and Gothic numerals. | All modes while **Show Old Czech time ring** is ticked |
| `Ctrl+G` | Set the shared start date for both gear models. | Normal window, full screen |
| `D` | Open **Date…** and select a date and time on the dial. Confirming pauses the clock. | All modes |
| `L` | Choose **Location…** to change the observer or the time on the dial. | All modes |
| `H` | **Home** restores your home location and its dial settings. | All modes |
| `F` | Open **Feast…** to find a date by saint or feast. | Normal window, full screen, Date dialogue |
| `←` / `→` | The left and right cursor keys step back and forward by 24 hours and pause the clock. | Normal window, full screen, ornament if enabled |
| `Space` | Pause or resume from the displayed time. | All modes except desktop ornament during **Live** playback |
| `N` | Return to **Live**. The **Now** button is disabled while already live. | All modes |
| Left-drag either dial | Move the ornament. | Ornament |
| Scroll up, `+` or `=` | Enlarge the ornament. | Ornament |
| Scroll down or `-` | Shrink the ornament. | Ornament |
| Right-click a dial | Open the ornament menu, including **Date…**, **Location…** and workspace options. | Ornament |
| `Ctrl+Q` | Quit the application, including Help. | All modes and Help |

**Horizontal** places the astrolabe to the left of the calendar.
**Vertical** places it above the calendar. Resizing keeps your chosen
arrangement.

### Time and playback

In ornament mode, press `R` or right-click a dial and choose **Playback rate…**.
Select a mode and enter **N** if the field appears. **Enable Left/Right keys**
controls the same one-day steps as **Enable Left/Right keys in ornament mode**
in Settings. Press **OK** to apply your changes or `Esc` to cancel. The normal window
and the ornament share the same playback settings.

The date selector covers 1400–3000. **Live** follows the system clock.
**× 1** advances from the displayed time at ordinary speed. If you pause
a live clock and resume with `Space`, it continues from the paused instant.
Use `N` to catch up with the current time.

For accelerated playback, **× 60** advances a minute per second,
**× 3 600** an hour per second and **Year / min** 365 days per minute.
For one day per second, use either custom speed with **N = 1**.

For a custom speed, choose one of the following options, type a whole
number from 1 to 86,400 in the **N** field and press `Enter`.

| Speed | With N = 5 |
| --- | --- |
| **Day per N seconds** | One simulated day takes five seconds. |
| **N days per second** | Five simulated days pass each second. |

Each option remembers its own value for the session. Press `Space` to
pause and again to resume at the same speed.

### Historical dates

The date range is **1 January 1400 to 31 December 3000**, inclusive,
in the calendar shown on the dial. Playback pauses at either end.
Press `S` and open **Astrolabe mode and rings**. **Calendar** and
**Automatic dial time** apply to all locations and are remembered between sessions.

| Calendar | How Orloj reads and displays dates |
| --- | --- |
| **Automatic** (default) | Use the location’s reform date. Settings shows the last Julian and first Gregorian day, or “Gregorian throughout” if there is no rule. |
| **Gregorian** | Use Gregorian dates throughout, even before the reform. |
| **Julian** | Use Julian dates throughout. Every fourth year is a leap year, including 1500, 1700 and 1900. |
| **Custom reform** | Enter the **First Gregorian day** as a Gregorian date between 1 January 1401 and 31 December 3000. The preceding day is Julian. This override stays in effect when you change location until you choose another mode. |

**Try the Prague reform.** With **Automatic** selected, choose Prague
and enter 6 January 1584 at noon in **Date…**. Press `→` once. The date
changes to 17 January, and `←` takes you back to the 6th. One day has
elapsed. The calendar plate skips ten inscriptions while the Sun and
Moon continue along their paths.

Julian dates carry a **(Julian)** label. The date and gear start date editors
show the active calendar below the field. When entering a Julian leap
day, set the year first. Dates skipped by a reform cannot be confirmed
in the date, feast or gear start date dialogues. The calendar pointer and feast
follow the displayed date. A calendar change keeps the same instant
and the same gear reference day wherever the date range permits.

#### How Automatic chooses the calendar

Orloj uses the location’s country and, for selected regional exceptions,
the city name. If the country is blank, it tries the time zone of a
known location. The following examples give the dates on either side
of the change.

| Location | Last Julian day | First Gregorian day |
| --- | --- | --- |
| Rome, Madrid, Lisbon, Warsaw | 4 October 1582 | 15 October 1582 |
| Prague and the Czech default | 6 January 1584 | 17 January 1584 |
| Opava and Havířov | 12 January 1584 | 23 January 1584 |
| Brno, Olomouc and Zlín | 3 October 1584 | 14 October 1584 |
| London and Dublin | 2 September 1752 | 14 September 1752 |
| Moscow | 31 January 1918 | 14 February 1918 |
| Athens | 15 February 1923 | 1 March 1923 |

These are regional approximations. The rules cover much of Europe and
use the British reform for the United States and Canada. A modern
country or city may span several historical jurisdictions. For example,
the Ostrava preset uses the Moravian date and Frýdek-Místek uses the
Silesian one. For a different locality, use **Custom reform**.
The [Czech calendar reform table](https://kalendar.beda.cz/data-prijeti-gregorianskeho-kalendare-v-ruznych-zemich)
and the [international adoption list](https://en.wikipedia.org/wiki/List_of_adoption_dates_of_the_Gregorian_calendar_by_country)
give further regional details.

Places without a rule use Gregorian dates throughout. Orloj models
one Julian-to-Gregorian change, with the year beginning on 1 January.
It does not reproduce other historical calendars, temporary reversals
or changes to the feast list over the centuries.

#### Automatic dial time

Tick **Automatic dial time** in **Settings** to use **Local mean solar
time** (LMT) before 1880. From 1 January 1880 in the chosen calendar,
the clock resumes whichever **Dial time** you selected in **Location…**.
The checkbox starts unchecked. Clearing it restores the location’s
choice for every date. No saved location is modified.

For example, with Prague set to standard time, the hand follows LMT
in 1879 and CET in 1880. LMT comes from longitude, so the hand can
jump at the changeover. The threshold is evaluated at midnight in the
location’s selected time mode. It is a common simulation rule, not a
claim that every country adopted standard time in 1880.

The date and feast selectors, sunrise and sunset use the effective
dial time. Both gear models apply the rule at midnight on their shared start date.
**Civil time** continues to follow the selected IANA zone. Early zone
data can be approximate. The model also keeps a fixed ecliptic tilt,
so the extended range is intended for exploration rather than precise
historical observations.

### Equinoxes and solstices

The second line below the dials lists the four events of the displayed
year in chronological order. Each date and time uses the dial’s calendar
and time mode at the event, rounded to the nearest minute. In civil time,
each event uses its own daylight saving adjustment. In a reform year,
**J** or **G** marks a date in a different calendar from the current dial date.

Press `I` in ornament mode for four rows after the twilight details, including
the time zone. The season names follow the location’s hemisphere,
regardless of the projection. On the equator the northern names are used.

All three models use PyEphem for the seasons.
Rounding and model differences can give a minute’s difference from
published tables. Uncertainty increases for distant years.

### Eclipses

Press `E` in any mode or choose **Eclipses…** in the normal window or
the ornament’s context menu. The **Solar** and **Lunar** tabs each start
with an eclipse in progress at the displayed time or the next one.
Use **Previous** and **Next** to browse. **From clock** returns to the
eclipse in progress or the next one at the time now displayed on the clock,
including after **Go to maximum**. It keeps the active tab and visibility
filter and leaves playback unchanged. Each tab remembers its place
while the dialogue is open. The dialogue remembers its screen position
across all three window modes and between sessions.

![Partial solar eclipse in Prague on 12 August 2026, with sunset between maximum and the last contact](screenshots/eclipses.png)

Choose **Visibility map…** on either tab to see where the selected eclipse
can be seen. Teal shading covers places where at least part of the eclipse
is visible. The brighter area shows where it is visible at **global maximum**.
The map gives the date and time of that instant in UTC. The white circle
marks your selected location. For example, the eclipse of 12 August 2026
was total along a narrow path, but only partial in Prague.

![World map of the August 2026 solar eclipse with Prague marked and the shadow centre west of Iceland](screenshots/eclipse-map.png)

For a central solar eclipse, the gold line follows the centre of the Moon’s
shadow and the diamond marks its position at global maximum. The line
shows the centre only, without the edges of the path of totality or
annularity. For a partial solar eclipse the shadow axis misses Earth, so
the diamond estimates the point of greatest eclipse. For a lunar eclipse
it marks where the Moon is directly overhead at maximum. Lunar shading
includes the penumbral phases.

Move the pointer over the map to read coordinates and check visibility.
The map uses a half-degree grid and a level horizon at sea level. Near
a boundary, use the location-specific calculations in **Eclipses** for
a more precise answer. To explore an event outside your area, clear
**Visible from current location only**.

Each tab remembers its own **Type** filter. **All types** includes every
eclipse, including purely partial solar and penumbral lunar eclipses.

- **Solar** offers **Annular or total** to skip purely partial eclipses.
  Choose **Annular** or **Total** to see just that type.
- **Lunar** offers **Partial or total** for both partial and total
  eclipses. Choose **Total** to see only total lunar eclipses.

The filter uses the type shown in the heading. A solar eclipse seen as
partial at your location counts as partial even if it is total elsewhere.
A search for a rare local eclipse may span centuries. You can cancel it
and change the filters.

**Visible from current location only** starts checked. An eclipse qualifies
if any part of it takes place above the local horizon. In the example,
Prague sees the maximum, then the Sun sets before the eclipse ends.
The table shows sunset in teal and the final contact in grey. Times follow
the dial’s time basis and calendar. Here 19:11 CET corresponds to 20:11 CEST.

- **Solar** shows the type seen locally and the percentage of the Sun’s
  disc covered at maximum. Clear the filter to include eclipses elsewhere.
  When the eclipse misses the location, the picture and maximum refer to
  the worldwide event. The altitude column still refers to your location.
- **Lunar** shows the phases of the Moon’s passage through Earth’s shadow.
  Umbra coverage measures the fraction of the Moon in the dark inner
  shadow. It is zero for a purely penumbral eclipse.

The illustration shows the overlap at maximum in a fixed orientation.
Durations cover the entire total or annular phase, even if part is below
the horizon. Altitudes refer to the centre of the disc. Visibility accounts
for the upper edge and standard refraction, so the centre can be just
below zero degrees at rise or set. Local terrain and weather are ignored.

**Go to maximum** pauses the clock at the listed maximum, even if it
falls below the horizon. The dialogue stays open so you can browse and
jump to another eclipse. **Close** or `Esc` dismisses the dialogue and
leaves the clock at the last maximum you selected. If you only browsed,
playback continues unchanged.
The selected clock model stays in effect. The dialogue uses
[Astronomy Engine](https://github.com/cosinekitty/astronomy) for eclipse
predictions and PyEphem for local horizon crossings in all three models.
The dial projects the Moon onto the zodiac, so the positions on the dial
alone cannot establish whether an eclipse occurs. Times are estimates,
especially for centuries far from the present.

### Finding a saint or feast

Press `D` in any mode, then `F` or **Feast…** to search the 365 Czech
inscriptions on the calendar plate. In the normal window and full screen,
`F` also opens the search directly. Capitalisation and accents are optional. Try
`vaclav` to see three entries, then select **S.Václava muč.** for
28 September. From the search box, press `↑` or `↓` to move directly
to the previous or next result. The same keys work in **Location…**.

The year defaults to the displayed year. Change it if needed, then
double-click an entry or press **OK**. If you opened the search directly, the clock
pauses on that date at the same dial time. If you opened it from **Date…**,
the selected date appears in the editor and the time stays as entered. Press **OK** there
to apply the change or `Esc` to discard it.

## Moving the clock

Press `L` in any display mode, or choose **Location…**. Select a group
and search by city, country or US state. You can omit accents and use
some alternative names, such as `Wien` or `Viden` for Vienna. Select a
row and press **OK**, or double-click it. When you change categories,
the selected location and any edits stay in place if the location still
appears in the filtered list.

Locations are sorted by name, ignoring case and accents. A search puts
exact name or alias matches first, followed by names or aliases beginning
with the search text, then other matches.

### Home location

Prague is your initial home. Select a location or enter your own details
and click **Set as home**. This saves a separate copy immediately, including
the time zone, dial time and projection. You can close the dialogue with
**Cancel** to keep viewing your current location. Editing or deleting
a saved location leaves your home copy unchanged.

Press `H` in any mode, click **Home** in the main window or choose **Home**
from the ornament’s right-click menu. The Home action is disabled when
the clock already matches your home settings. In the Location dialogue,
**Return to home location** fills in the fields for you to review before
pressing **OK**. Orloj still opens at the last location you used.

[![Location settings for Buenos Aires](screenshots/location.png)](screenshots/location.png)

The 301 presets include the 18 Czech cities above 50,000 inhabitants
plus Karlovy Vary, the European capitals, national capitals worldwide
(including countries below 100,000), several additional seats of
government and all 50 US state capitals. A city can belong to several
groups. **Other locations** includes Tromsø and Longyearbyen in the north
and a selection of places in the Southern Hemisphere.

- North of 55° S, try Hobart, Port Stanley, Punta Arenas, Río Grande or Puerto Williams.
- Just south of 55° S, compare Puerto Toro with Cape Horn.
- Search for **Antarctica** to find J. G. Mendel, Rothera, Mawson, Davis,
  McMurdo and Amundsen–Scott South Pole Station.

For a striking comparison, select the South Pole and switch between
21 June (polar night) and 21 December (polar day). All meridians meet
there, so the model uses 0° as its reference longitude and New Zealand
standard time for the clock. For the Czech J. G. Mendel Station on James
Ross Island, the preset assumes UTC−03:00. You can adjust the offset
to match an expedition’s schedule.

### Your own locations

Start with a nearby city and edit its name. **Country** is optional.
Choose a country from the list, type your own label or clear the field.
Saved locations show the country beside the name, and you can search by
either. Changing the country leaves the coordinates and time zone unchanged.

Enter the elevation in metres and the latitude and longitude in decimal
degrees such as `-41.28664` or
degrees, minutes and seconds such as `41° 17′ 12″ S`. North and east
are positive. Check the time zone separately, especially near a border.
Editing coordinates leaves the zone unchanged.

Type part of a time zone name to search. The list follows alphabetical
order, with numerical GMT suffixes sorted from west to east. The signs
follow POSIX conventions. For example, `Etc/GMT+3` means UTC−03:00 and
`Etc/GMT-2` means UTC+02:00. Both `GMT+0` and `GMT-0` mean UTC+00:00.

In **Standard time**, the app suggests a fixed offset from the zone’s
current-year rules. Select **Override standard offset** to set your own.
The manual value stays fixed even if you change the zone. Clear the
checkbox to restore the zone’s suggested offset. Saved locations remember
the choice. Civil and solar time ignore this setting.

**OK** applies the settings without saving a new location. **Save new**
stores a named location and its time settings. Use **Update** to edit
it or **Delete** to remove it. Your category and search stay in place.
If a saved entry falls outside the filter, it remains in the editor.

**Location notes**

Select a preset or saved location and click **Notes…** to write or edit
a multiline note. For a new location, click **Save new** first.
Press **Save** or `Ctrl+S` to keep the note, or **Cancel** to discard
your edits. To remove a note, clear the text and save.

[![Notes for Buenos Aires](screenshots/location-notes.png)](screenshots/location-notes.png)

A pencil (✎) marks locations with notes. You can search for words in a
note together with a city or country name. Notes stay with the location
when you rename it or change its categories. **Save new** starts a
separate entry with empty notes. Deleting a location also deletes its notes.

### Favorites and categories

Select a preset or saved location and click **☆ Favorite** to mark it
with a star. Click again to remove the star. Select **Favorites** in
the category list to see your starred locations.

**Optional Czech locations.** To add 434 more places, press `S`, choose
**Import…** and select `optional/Czech-extra-locations.zip` from the Orloj
folder. Leave the ZIP intact and keep **Add to existing data** selected.
If you already have a saved place with the same name, you can compare
the two entries and choose which one to keep.

Open **Location…** and select **Czech extra locations** to browse the
collection. The 251 cities, towns and villages also appear in **Czech
cities**. The other 183 places appear in **Czech landmarks**. Use **Czech
castles**, **Czech châteaux** or **Czech cultural sites** to narrow the
list. Try searching for Opočno to compare the town with **Zámek Opočno**.
The cultural sites include monasteries, theatres, industrial heritage,
observatories and memorials. Many entries have a Czech reference in **Notes…**.

These are editable saved locations. The standard installation adds
none of them automatically.

Open **Categories…** to assign a preset or saved location to any of
the five built-in geographic categories or to a custom category.
For example, save Kashgar and tick **Other locations**, or add Český
Krumlov to **Czech cities**. **All locations** includes every entry,
and **Saved locations** automatically includes your own entries.

Choose **New…** to create a custom category. Tick
one or more boxes to assign the selected location. Untick a box to
remove the location from that category. The number beside each name
counts all members, including those outside the current search.
Only custom categories can be renamed or deleted. To delete one,
first remove all its members.

Changes to saved locations, notes, stars and categories take effect immediately.
**Cancel** closes the dialogue without changing the clock’s location.

### Location database

On first launch, Orloj creates the personal database
`locations/locations.sqlite3` from the bundled `locations/catalogue.sqlite3`.
At startup Orloj adds missing tables and presets while preserving
your saved locations, notes, favorites and category assignments.
On first setup, the app imports any existing `locations/custom.json` once and leaves the file
untouched. If moving from a JSON installation to a new directory, copy
that file into `locations/` before the first launch.

For future moves, close the app and copy `locations/locations.sqlite3`.
This file holds your locations, notes, favorites, categories, named profiles
and all persistent preferences, including window geometry. The application
needs write access to the `locations/` directory. The release
archive contains only the starter catalogue. The local
`locations/.gitignore` excludes the personal database and its SQLite
journal files from Git.

### Choosing the time on the dial

| Dial time | What the golden hand shows |
| --- | --- |
| Standard time | A fixed UTC offset throughout the year. Prague defaults to CET. You can override the suggested offset. |
| Civil time (DST) | Local wall time according to the selected IANA zone, including seasonal clock changes. |
| Local mean solar time | UTC plus four minutes per degree east, or minus four minutes per degree west, rounded to the nearest second. |

With [Automatic dial time](#automatic-dial-time) enabled, local mean solar
time takes precedence before 1880. Changing location normally preserves
the instant and playback speed. The date,
calendar pointer, feast, sunrise and sunset follow the selected dial
time. Beneath **Pražský orloj**, the next line shows the location,
country (if set), dial date and time. **Civil time** below the dials
shows the local time and includes the date if it differs. In civil
mode a 24-hour step can change the displayed hour across a DST boundary.
A skipped hour entered in **Date…** rolls forward through the gap.
For a repeated hour the date selector uses the first occurrence.

### Choosing the projection

Press `L` and choose **Projection**. The clock remembers the active
choice, and each saved location can have its own setting.

| Projection | Outer tropic | Inner tropic |
| --- | --- | --- |
| Automatic | Cancer at or north of the equator, Capricorn south of it | The opposite tropic |
| Northern (Prague) | Cancer (June solstice) | Capricorn (December solstice) |
| Southern | Capricorn (December solstice) | Cancer (June solstice) |

In **Sky**, select Buenos Aires and leave **Automatic** on. Compare the
two solstices at 12:52 local standard time, close to solar noon. In June
the Sun follows the short winter arc near the inner circle. In December
it reaches the outer circle and spends more of the day above the horizon.

[![Buenos Aires at the June and December solstices](screenshots/buenos-aires.png)](screenshots/buenos-aires.png)

Switch to **Northern (Prague)** at the same instant to see Buenos Aires
with the original geometry. The projection reverses the offset of the
zodiac and changes the radial positions of the Sun and Moon. The horizon,
twilight and unequal hours change with them. Noon stays at the top and
the hands move clockwise. Sunrise and sunset times stay the same.

Both projections preserve the 23.44° tilt of the ecliptic. In **Automatic**
the projection switches as you cross the equator. The tropics stay
separate even at the equator, where the horizon is a straight line.
Distance from the pivot represents solar declination. To judge daylight,
follow the Sun against the coloured background.

Try Tromsø in June and December. The clock reports polar day or polar
night when the Sun stays above or below the horizon. A dash marks an
individual missing event. Without a local sunset there is no reference
for Old Czech time, so the outer scale goes blank. The unequal-hour
curves cover only solar paths that cross the horizon. At high latitudes
some inscriptions and hour numbers are omitted to avoid crowding.

Mánes’s pictures and the Czech feast calendar remain the same worldwide.

## Reading the clock

### Astrolabe

The following examples use the default Prague settings.

The golden hand makes one revolution per day. Read **Central European
Time (UTC+1)** on the Roman numerals, with noon at the top and midnight
at the bottom. The upper date and time, sunrise and sunset use CET all
year. The **Civil time** row below the dials follows local civil time, including daylight
saving time. In summer, when the hand shows noon, the footer shows 13:00 CEST.

The outer ring (*čtyřiadvacetník*) shows Old Czech time. At Prague’s
sunset the golden hand points to 24. The curved divisions in the blue
region split daylight into twelve unequal hours. Follow the centre of
the Sun through blue for daylight, a single reddish band for dawn and
dusk, and dark blue for astronomical night.

For more detail, press `S`, open **Desk elements** and tick **Show three
twilight shades** under **Show twilight**.
From the horizon down, orange marks civil twilight (0° to 6° below),
brick red marks nautical twilight (6° to 12°) and burgundy marks
astronomical twilight (12° to 18°). Around the June solstice in Prague,
the Sun remains in the burgundy band at solar midnight. This option is
off by default. Orloj remembers your choice. The information bubble
shows the same twilight times in either view.

The cross rotates with the zodiac. One axis joins the equinoxes and
the other joins the solstices. In **Sky**, at the December solstice the Sun is
closest to the centre, on the Tropic of Capricorn. At the June solstice
it is farthest away, on the Tropic of Cancer.

#### Showing the astrolabe one layer at a time

Press `S` and open **Astrolabe objects** to choose which moving parts
to display. Changes take effect immediately and persist between sessions.

- **Show Sun** controls the solar disc and its rays independently of the hand.
- **Show Moon** controls the Moon and its supporting bar.
- **Show hand** controls the golden hand and its bar. The T-ended
  counterarm appears only when the standard time ring is also visible.
- **Show zodiac ring** controls the twelve signs, their divisions and the
  seasonal cross joining the equinoxes and solstices.
  Hiding the ring also hides the star bar, outer zodiac ring and planets.
  Their checkboxes are disabled until you show the zodiac again. Each
  retains its previous setting.
- **Show bar with star** controls the pointer for star time.
- **Show outer zodiac ring** controls the narrow rim and its tick marks.
  Each 30° sign has six 5° divisions. The Sun takes about five days to
  cross each division.

The three parts of the zodiac rotate together. The top row below shows
all three together and the signs with the seasonal cross. The bottom row shows
the zodiac with the star bar on the left and with the outer rim on the right.

![Zodiac with both optional parts, neither part, the star bar alone and the outer rim alone](screenshots/zodiac-layers.png)

Open **Desk elements** to change the fixed markings and background.

- **Show Earth** controls the central globe and its grid. The pivot belongs
  to the moving parts and can remain visible without the globe.
- **Show Babylonian hours** controls the curved hour lines and numbers.
- **Show horizon** draws the gold horizon line. Below it, any area left
  uncovered by twilight or night appears dark green-grey. With the
  horizon off, the blue sky shows through instead.
- **Show twilight** controls the twilight band and all four inscriptions
  (*AVRORA*, *ORTVS*, *OCCASVS* and *CREPVSCVLVM*). Hiding twilight disables
  **Show three twilight shades** and preserves its setting.
- **Show night** controls the dark area and gold boundary of astronomical
  night, starting 18° below the horizon.
- **Show tropics and equator** controls the three circles marking the
  Tropics of Cancer and Capricorn and the celestial equator.

With the horizon visible, the top row shows the background alone and
then twilight. The bottom row shows night alone and both layers together.

![Twilight and night switched independently](screenshots/sky-layers.png)

Open **Astrolabe mode and rings** to change the two hour scales.

- **Show Old Czech time ring** controls the rotating outer scale with
  Gothic or Arabic numerals and half-hour marks.
- **Show standard time ring** controls the Roman numerals and
  half-hour marks on the inner time scale. Hiding this ring also hides
  the hand’s counterarm. The Moon bar stays unchanged.

The sky extends into the space left by either time ring. The horizon,
twilight and night boundaries continue along their curves.

![Both rings visible, then the outer ring hidden, the inner ring hidden and both hidden](screenshots/hour-rings.png)

These choices affect only the drawing. The information bubble still
reports the same times.

In **Astrolabe objects**, tick **Small Sun** directly below **Show Sun**
to use a small golden dot in all three models, even while the
clock is running. On short winter days, the dot makes it easier to see
which Babylonian hour contains the Sun. The option is off by default. Hiding the Sun disables **Small Sun**
but preserves your choice.

To reproduce the sequence below, start with the default layers. In
**Astrolabe objects**, clear **Show hand**, **Show Sun**, **Show Moon**
and **Show zodiac ring**. Turn **Show Sun** back on to follow its path
across the sky. Then tick **Show zodiac ring** to see which sign the Sun occupies.

[![The bare dial, the Sun alone, then the Sun with the zodiac](screenshots/layers.png)](screenshots/layers.png)

### Analemma

In **Settings** (`S`), choose **Sky** under **Astrolabe mode and rings**.
Open **Desk elements** and tick **Show analemma when paused (Sky model)**.
The option is off by default and remembered between sessions. Pause playback
or select a date with `D`. The curve traces the centre of the Sun at 24-hour
intervals throughout the year. A small golden dot marks the displayed instant.
To see the whole figure eight without the dot, open **Astrolabe objects**
and clear **Show Sun**.

In a normal window, full screen or an ornament with arrow keys enabled, hold `←` or `→` to watch the dot travel
around the curve. Each step keeps the same UTC time, even across a daylight
saving change. Resuming playback hides the curve and restores the selected Sun size.
Both gear models keep the Sun on the hand, so the analemma is available only in **Sky**.

The Sun moves between the tropics as its declination changes. Its sideways
motion reflects the difference between apparent and mean solar time, called
the *equation of time*. Longitude shifts the whole figure relative to the hand.

[![Kashgar at noon on 3 November 2026 with the Moon and zodiac hidden](screenshots/analemma.png)](screenshots/analemma.png)

In Kashgar (39.47° N, 75.99° E), choose **Asia/Shanghai** and standard time.
At noon the hand points straight up, but the Sun is still nearly three hours
short of the meridian. Hide the Moon and zodiac ring to make the separation clear.

### The Sun in the zodiac

Follow a line from the dial’s central pivot through the centre of the
Sun. The two long gold divisions on either side enclose its sign. Each
sign spans 30° of the Sun’s path along the ecliptic. The short marks
divide it into six steps of 5° each.

The table follows one circuit of the ring in **Sky**, from the March
equinox of 2026 to the March equinox of 2027. Dates are in CET. On a
shared date the Sun leaves one sign and enters the next during the day.
The exact time varies from year to year, sometimes shifting the date by
a day.

| Sign | Czech name | Figure | Sun in the sign |
| --- | --- | --- | --- |
| ♈︎ Aries | Beran | Ram | 20 Mar – 20 Apr |
| ♉︎ Taurus | Býk | Bull | 20 Apr – 21 May |
| ♊︎ Gemini | Blíženci | Twins | 21 May – 21 Jun |
| ♋︎ Cancer | Rak | Crab | 21 Jun – 22 Jul |
| ♌︎ Leo | Lev | Lion | 22 Jul – 23 Aug |
| ♍︎ Virgo | Panna | Maiden | 23 Aug – 23 Sep |
| ♎︎ Libra | Váhy | Scales | 23 Sep – 23 Oct |
| ♏︎ Scorpio | Štír | Scorpion | 23 Oct – 22 Nov |
| ♐︎ Sagittarius | Střelec | Archer | 22 Nov – 21 Dec |
| ♑︎ Capricorn | Kozoroh | Sea-goat | 21 Dec – 20 Jan |
| ♒︎ Aquarius | Vodnář | Water bearer | 20 Jan – 18 Feb |
| ♓︎ Pisces | Ryby | Fish | 18 Feb – 20 Mar |

The four arms of the cross mark the beginnings of **Aries** (spring),
**Cancer** (summer), **Libra** (autumn) and **Capricorn** (winter) in
Prague. Try **Year / min** and watch the Sun cross each arm in turn.

This is the *tropical zodiac*. Its starting point, 0° Aries, stays tied
to the March equinox. The constellations of the same names occupy
unequal stretches of sky. Over the centuries the slow wobble of Earth’s
axis (*precession*) has shifted the equinox against the stars, so the
Sun now lies in the constellation Pisces when it enters the sign Aries.

### Planets

Press `S` and open **Astrolabe objects**. Make sure **Show zodiac ring**
is ticked, then tick **Show planets on the zodiac**. Planets are off by
default. Hiding the zodiac hides the planets and preserves your choice.

![Mercury, Venus, Mars, Jupiter, Saturn, Uranus and Neptune](screenshots/planet-key.png)

From left to right, look for **Mercury** with grey craters, **Venus** with
cream clouds, rusty **Mars**, striped **Jupiter** with its Great Red Spot,
golden **Saturn** with its rings, cyan **Uranus** and deep blue **Neptune**.
The sizes preserve their order by diameter, with the smaller planets
enlarged for legibility.

Each disc marks the planet’s longitude as seen from Earth, projected
onto the zodiac ring. If two bodies would overlap, a fine line connects
the displaced disc to its position on the ring. In all three models, PyEphem calculates the planetary longitudes for the displayed
instant. In both gear models the planets ride on the mechanically driven zodiac.

Try **Year / min** and follow Mars against the signs. Occasionally it
appears to reverse direction as Earth overtakes it in its orbit.

The example below also has **Show three twilight shades** enabled.

[![The seven planets on the Prague astrolabe, 2 August 2026](screenshots/planets.png)](screenshots/planets.png)

### Sky, Medieval gears and Modern gears

**Sky** calculates the positions of the Sun, Moon and zodiac for the selected
location, initially Prague (50.087° N, 14.421° E). The Sun can move slightly to either side of the
golden hand because apparent solar time differs from the time on the dial.
The difference can be substantial near a time zone boundary or during
daylight saving time.

Both gear models keep the Sun on the golden hand. The 366-tooth Sun
wheel and the 365-tooth zodiac wheel give the zodiac one extra revolution
per 365 days. The two models differ in how they drive the Moon.

| Model | Time for the Moon to return to the same angle relative to the hand | Lunar phase |
| --- | --- | --- |
| **Medieval gears** | 29.15385 days, from the original 379-tooth Moon wheel | A separate 29.5-day cycle |
| **Modern gears** | 29.53229 days, with the 1866 correction | One cycle per 28½ turns of the lunar arm, about 29.49887 days |

**Medieval gears** preserves the former **Gears** simulation. Older saved
profiles and imported backups that specify **Gears** use this model.
Its phase cycle is a simplification. **Modern gears** models the corrective
transmission designed by Čeněk Daněk and calculated by Gustav Schmidt.
The Moon’s position relative to the hand now tracks the mean lunar month
(about 29.53059 days) much more closely. The sphere turns independently
through two teeth of its 57-tooth wheel per revolution of the lunar arm,
so the phase can still drift.

All three models use the same sunset and calendar calculations. The gear
models run continuously from the chosen date, with no automatic leap-year
or keeper corrections. You can compare them at any date, even before 1866.

**Simulating an adjustment**

In **Settings → Astrolabe mode and rings**, select either gear model and click
the **Start date** button below **Model**. It shows the active date in
the selected calendar. In the normal window or full screen,
`Ctrl+G` opens the same dialogue in all three models. Choose a date from 1400 to 3000.
Both gear models share this date. At midnight in dial time, the zodiac,
lunar arm and lunar phase start at their **Sky** values. The Sun stays
on the hand. To simulate a fresh adjustment, choose **Dial date** and
press **OK**. This resets the calculations for the whole timeline. The
real keeper can adjust the parts separately and uses mean positions.

The dialogue shows the active start date and your saved default.

- **Set default** makes the date in the editor your personal default.
- **Use default** copies the default into the editor.
- **Dial date** copies the date currently displayed by the clock.

Press **OK** to save both dates across sessions or **Cancel** to discard
both changes. To save the date on the dial as your default, click **Dial date**,
**Set default**, then **OK**. You can also edit the start date again before
pressing **OK** to keep a different active date.

**Settings → Defaults…** restores your personal default. Profiles store
the active gear start date and leave your personal default unchanged.

The clock keeps its displayed instant and playback speed. Earlier
dates are calculated by running the same gear ratios backwards.

To compare the models, use Prague and a start date of 1 January 2025. Pause
at 08:00 CET on 15 February 2028 and switch between the three models.
The **Medieval gears** Moon is almost opposite the **Sky** Moon. With
**Modern gears** the difference is about 8.5°. Set the start date to
15 February 2028 and compare again.

### Calendar and feast days

The burgundy pointer at the top marks the date. Each tick represents a
day and every fifth day is numbered. The lower text gives the saint or
feast for the displayed dial date, even when only the astrolabe is visible.
On 29 February both the pointer and the text repeat 28 February because
the plate has 365 positions.

The Czech entries in `saints.py` follow the 1866 Mánes plate. Historical
abbreviations and unusual spellings are intentional. The ellipsis on
30 August marks an incomplete reading. Where the published transcriptions
differ, the 1866 column of the comparison table takes precedence.

### The twelve monthly pictures

Press `D` and choose the 15th of a month to bring its picture upright
near the top of the plate. The large medallions run anticlockwise.
In the smaller circle just inside each one, Mánes painted a zodiac
figure on a gold ground. Look for the two children who play the part
of Gemini beneath May.

Mánes drew on the medieval tradition of the *labours of the months*.
The scenes follow a year in the Bohemian countryside. One task often
explains the next, as when July’s cut grain turns up on the threshing
floor in August.

| Month | Scene and meaning |
| --- | --- |
| **January** (leden) | A family gathers to celebrate the birth of a child. The newborn personifies the New Year. |
| **February** (únor) | A farmer warms his foot by the fire while a woman brings wood. The scene shows the work it takes to keep a household warm. |
| **March** (březen) | A farmer guides a plough behind a team of oxen. The first furrows mark the return to work in the fields. |
| **April** (duben) | A man and a boy tend a sapling. Tying it to a stake protects the young tree until it can stand on its own. |
| **May** (květen) | A young woman picks flowers and a young man decorates his hat. Spring blossom and courtship go together. |
| **June** (červen) | A mower swings a long scythe through meadow grass. Dried as hay, the grass will feed livestock through winter. |
| **July** (červenec) | A reaper cuts ripe wheat with a short, curved sickle. The grain harvest follows the haymaking. |
| **August** (srpen) | A flail swings over the harvested stalks. Threshing frees the grain from the ears. |
| **September** (září) | A sower scatters seed by hand across the furrows. Even as one harvest ends, the next crop goes into the ground. |
| **October** (říjen) | Grape pickers gather bunches in the vineyard. The wine harvest (*vinobraní*) extends the season of plenty into autumn. |
| **November** (listopad) | A woodcutter fells an oak. The work of laying in fuel for winter brings us back to February’s fire. |
| **December** (prosinec) | The household slaughters a pig. The traditional *zabijačka* brings people together and provides meat and fat for winter. |

## Exporting and importing saved data

Press `S` and choose **Export…** or **Import…** at the bottom left of
Settings. The file chooser starts in Downloads when available. On Linux
Orloj honours `XDG_DOWNLOAD_DIR`, including a custom path in
`~/.config/user-dirs.dirs`.

Choose what to export before picking a filename. Each ZIP contains one
UTF-8 file, `orloj.json`. The archive is unencrypted and may contain
private notes and coordinates.

| Contents | What travels in the ZIP | Default import mode |
|---|---|---|
| All saved data | Both groups below and the basic settings | Replace |
| Profiles only | Named profiles, including each model and gear start date | Add |
| Saved locations and categories only | Saved places, custom categories (including empty ones), memberships, favourites, notes and personal changes to catalogue cities | Add |

**Import…** recognises the contents automatically. You can also select
just one group from a complete backup, including complete backups from
earlier versions. Check the contents and choose the import mode.

- **Replace existing data** replaces only the selected data. For example,
  replacing profiles removes profiles missing from the archive and leaves
  locations and basic settings alone. Replacing location data resets
  catalogue changes absent from the file. The bundled cities remain available.
- **Add to existing data** keeps entries absent from the archive. New
  entries are added and identical ones are skipped. Names are compared
  without regard to case or accents. Matching categories are reused.
  Catalogue cities are matched by their catalogue identifier, so a saved
  namesake stays separate.

When adding, Orloj shows the changed fields for each conflicting profile
or location in **Current** and **Imported** columns. Choose **Keep current**
or **Use imported** for that whole entry. A location’s notes, favourite
status and category memberships belong to that decision. Other locations
in the same categories are unaffected.

When adding a complete backup, you also get one decision for all differing
**Basic settings** together. These include the home and current locations,
dial and display preferences, window and dialogue positions, Help window
size and maximisation, and the selected profile name. The selector clears
if the resulting profile no longer matches the clock.

To skip further prompts, tick **Apply this decision to all remaining conflicts**
before choosing **Keep current** or **Use imported**. The choice applies
across settings, profiles and locations for the rest of this import only.
Earlier decisions stand, and new entries are still added. The checkbox
starts unchecked on every import.

**Cancel import** or `Esc` during review discards every decision made so
far. Orloj applies the changes together only after review is complete.

Only saved data travels with the backup. The running clock keeps its
instant, playback mode and speed, and current model.
Restoring another location or calendar may change how that instant is
displayed. If the profile selected at export uses a different model, its
name stays in the list but the selector is blank. Select the profile to apply its model.

## Startup and desktop settings

Only one Orloj instance runs per user. On Linux the lock file is
`/run/user/$UID/orloj-instance.lock`. Orloj removes it on normal exit.
If the clock is running, launching it again exits silently and leaves the
existing clock and its display mode unchanged. This applies to both
`bash run.sh` and direct launches of `orloj.py`, including launches
with `--window` or `--desktop`.

On Linux, `/run/user/$UID/orloj-update.lock` coordinates updates and
startup. The file can remain in place when Orloj is closed. The operating
system releases the lock when the processes exit, even after a crash.
Leave the file in place.

Gothic numerals are the default on first launch. The clock remembers the
active location, dial selection, layout, numeral style and window geometry. It also saves the ornament’s text visibility and window preferences.
Quitting in ornament mode restores the ornament on the next launch.
Otherwise the clock opens in the normal window. Playback always starts in **Live**. The model starts in **Sky** unless
a selected profile restores a gear model.

Orloj stores the current settings in the `preferences` table of
`locations/locations.sqlite3`. Named profiles remain independent snapshots.
When Orloj first adds this table, it automatically imports the previous Qt
preferences (on Linux, normally `~/.config/Orloj/orloj.conf`). If an older
`Praha.conf` also exists, the newer file takes precedence for shared keys.
Orloj leaves the old files untouched and ignores them on subsequent launches
with that database. Once you have verified the migration, you can
safely remove the old configuration files.

Use `--window` or `--desktop` to override the saved startup mode.

```bash
bash run.sh --window
bash run.sh --desktop
```

### Info bubble sections

In desktop ornament mode, press `I` or choose **Information** from the
right-click menu. To choose what appears, press `S` and open **Info bubble sections**.

![The six section checkboxes](screenshots/bubble-settings.png)

| Section | Contents |
| --- | --- |
| Location | Coordinates and altitude |
| Time and calendar | Standard time, local mean and apparent solar time, civil time, part of day and the day’s saint or feast |
| Astronomical clock times | Old Czech, star and Babylonian time |
| Daylight and twilight | Daylight, dawn, dusk, twilight phases and astronomical night |
| Equinoxes and solstices | Dates and times of the four events in the displayed year |
| Astrolabe mode | Playback, projection, model and gear start date when applicable |

All six sections are enabled by default. Saving a
profile records your choices. **Defaults…** turns all six back on and
leaves the timeout unchanged.

Each visible section has a line above it. Clear all six checkboxes to
keep just the header with the clock name, location, country, dial date
and time.

![Header with all six sections hidden](screenshots/bubble-header.png)

**GPS** gives the selected location’s latitude and longitude in degrees,
minutes and seconds (for example, 50°05′13″ N). **Altitude** is the
location’s elevation in metres above sea level.

The four time readings refer to the same instant. Each includes the date
if it differs from the dial date.

- **Standard time** uses the location’s fixed offset, including any override.
- **Local mean solar time** (LMT) follows a uniform clock set by longitude.
- **Local apparent solar time** (LAT) is what a sundial would read.
  It reaches noon when the Sun crosses the local meridian on its upper
  transit. All three models use the calculated Sun for this reading,
  even when the mechanical Sun has drifted.
- **Civil time** follows the selected time zone, including daylight saving.

Subtract LMT from LAT to see the **equation of time**, which accounts
for the sideways motion of the Sun in the [analemma](#analemma).
For example, in Prague on 20 March 2027 at 15:00:00 CET, the bubble shows
14:57:41 LMT and 14:50:11 LAT. The sundial runs 7 minutes and 30 seconds
behind mean solar time at that instant.

**Part of day**, between **Civil time** and **Calendar**, describes the
displayed instant at the selected location. It shows **Daylight**,
**Astronomical night**, or the current stage of dawn or dusk (civil,
nautical or astronomical). A rising Sun means dawn and a sinking Sun
means dusk, even when twilight lasts through midnight. This works
whether or not the dial shows three twilight shades.

Below **Calendar**, three readings follow the astrolabe even when you
hide its moving parts in Settings.

- **Old Czech time** reads the golden hand against the outer ring. The
  dial date’s sunset marks 24:00:00. Without a sunset the row is hidden.
- **Star time** reads the zodiac star on a 24-hour scale. In **Sky** this
  is local sidereal time. In both gear models it follows the mechanical zodiac.
- **Babylonian time** divides the Sun’s path above the geometric horizon
  into twelve hours. The elapsed time **06:20:14** places the Sun in
  **Hour 7**. The row appears only during daylight when the Sun is on
  the unequal-hour scale. It disappears during polar day and polar night.
  Sunrise and sunset include refraction and the Sun’s radius, so the row
  can appear a few minutes after sunrise and disappear before sunset.

[![The three astrolabe readings in Prague at 12:30 CET on 20 March 2026](screenshots/dial-times.png)](screenshots/dial-times.png)

The next sections show daylight and twilight,
then the year’s [equinoxes and solstices](#equinoxes-and-solstices).

**Daylight** shows sunrise, sunset and the duration in hours and minutes,
for example **07:58–16:02 / 8:04**. On polar days and nights it shows
the corresponding description. A dash replaces a missing time or
duration. **Dawn** and **Dusk** use the same format.
The durations follow chronological order, **Astro / Naut / Civil** at dawn
and **Civil / Naut / Astro** at dusk. A dash means that stage has no full minute.
**(-1)** and **(+1)** indicate the previous or following day. Durations
account for clock changes.

Civil twilight lies between sunrise or sunset and the Sun’s centre
being 6° below the horizon. Nautical twilight runs from 6° to 12° below
and astronomical twilight from 12° to 18° below. At dawn the Sun passes
through these stages in reverse order.

If twilight lasts all night, Orloj divides dusk from dawn at the Sun’s
lowest point. During polar night, twilight can still occur on either
side of the Sun’s highest point. Orloj hides a pair of rows when there
is no corresponding daily interval, including during polar day and
at the poles.

**Astronomical night** follows the dusk breakdown. It runs from the end
of dusk until the next dawn, while the Sun’s centre is more than 18° below
the horizon. The row shows the start and end in dial time and the elapsed
duration, including any clock change. The end time omits the next-day
marker. The row appears only when there is a distinct night of at least
one displayed minute with both crossings. All these details appear only
in the information bubble.

The bubble updates while the clock runs. **Playback** shows **Live**,
**Paused** or the selected speed. **Projection** shows
**Northern (Prague)** or **Southern**, even when the location is set
to **Automatic**. For **Medieval gears** and **Modern gears**, **Start date**
appears on its own line below **Model**. **Sky** omits this line.
The bubble sits above the ornament and follows **Keep below other windows**.
You can leave it open while working in another application. Left-click
anywhere on the bubble to dismiss it, even when the dial is covered.
With the ornament focused, `I` or `Esc` also dismisses it. The default
timeout is ten seconds. The `T` setting stays unchanged.

On X11, the ornament asks the window manager to hide its taskbar button
and disable minimization. If a keyboard shortcut still minimizes the
ornament, Orloj restores it automatically when Qt reports the change.
The standard window and Help can still be minimized.
To bring back the normal window, right-click a dial and choose **Normal
window**, or focus the ornament and press `O`. `Esc` leaves the ornament in place. The normal
window and F1 Help keep their usual panel entries.

The ornament menu offers **Keep below other windows** and **All workspaces**.
Both are off by default. **All workspaces** requires X11 and a compatible window
manager. On X11, use a compositor such as picom for transparency. With
the X11 SHAPE extension, clicks in the empty corners pass through to the
desktop or window underneath.

If Qt reports a missing XCB cursor library on Manjaro, install
`xcb-util-cursor`. For Qt library conflicts, launch with `run.sh` so the
libraries bundled with PySide6 take precedence.

### Moon info

In desktop ornament mode, press `M` or right-click a dial and choose
**Moon info**. Press `M` again, press `Esc` or click the bubble to dismiss
it. Pressing `I` and `M` switches between the two bubbles. They share the
**Info bubble timeout**. **Info bubble sections** applies only to `I`.

![Moon info in Prague on 24 December 2026](screenshots/moon-info.png)

The header shows the location and dial time. The picture shows the
illuminated fraction, with the bright side on the right while waxing
and on the left while waning. **Phase** gives the nearest of eight lunar
phases. **Illuminated** gives the percentage of the visible disc lit by
the Sun. **Age** counts days since the last new moon to one decimal place.

**Moonrise** and **Moonset** bracket the displayed instant. When the Moon
is above the horizon, the next two rows show time since moonrise and time
until moonset. Below the horizon, they show time until moonrise and time
since moonset. Event times use the dial clock and include the date when
it differs from the header. Durations use elapsed hours and minutes,
including whole days for long polar intervals.

The **Next solar eclipse** and **Next lunar eclipse** sections show the next
eclipse of each kind visible from the selected location. Each stays on
display until its last visible moment. The filters in the [Eclipses](#eclipses)
dialogue do not affect these summaries.

Each section starts with a **Type** row, followed by the date and dial time of maximum, the
visible interval and its duration in hours and minutes, and the Sun’s or
Moon’s altitude at maximum. Rise and set can shorten the visible interval.
If maximum falls outside it, the altitude is marked **below horizon**.
Times marked **(−1)** or **(+1)** fall on the day before or after the
date of maximum. Times and elapsed durations are rounded independently
to the nearest minute.

The bubble uses astronomical positions in all three models, so you can
compare the sky with the mechanical Moon. Rise and set use the Moon’s
upper limb, a level horizon and the same refraction allowance as sunrise.

## Model details and tests

The astrolabe uses a fixed obliquity of 23.44°. The unequal hours use
the geometric horizon. Sunrise and sunset account for the solar radius
and standard atmospheric refraction. The Moon is projected onto the
ecliptic, ignoring lunar latitude. Its phase is approximated from
elongation, with the waxing side on the right.

The dial artwork and calendar scale are drawn in Qt. The outer calendar
scale omits the printed saint names, Sunday letters and *cisioján*.
The model covers the two dials only, without the statues or bells.

After installation, run the tests from the application directory.

```bash
.venv/bin/python -m unittest -v
```

## Screenshots

The four clock views below show 2 August 2026 at 10:30 CET. Select an image to open
the full-resolution PNG.

### Astrolabe

The outer ring shows Old Czech time in Gothic numerals, the default on first launch.

[![Astrolabe with Gothic numerals on the outer ring](screenshots/astrolabe.png)](screenshots/astrolabe.png)

### Calendar plate

The small burgundy pointer above the August medallion marks the date.

[![Detail of the Mánes calendar plate](screenshots/calendar.png)](screenshots/calendar.png)

### Normal window

In this horizontal layout, the two dials sit side by side above a
single row of controls with **Settings** at the far right.

[![Normal window with a horizontal layout](screenshots/normal-window.png)](screenshots/normal-window.png)

### Desktop ornament

This vertically arranged ornament shows the astrolabe above the calendar
on a transparent background. The text and controls are hidden.

[![Vertical ornament with no text](screenshots/desktop-ornament.png)](screenshots/desktop-ornament.png)

## How the app differs from the clock in Prague

The two dials on the Old Town Hall are stacked vertically. Above
them, the Apostles appear at the windows on the hour. The app leaves out
the architecture, figures and chimes. To reproduce the arrangement of
the dials, open **Settings** and choose **Both dials** under **View dials**
and **Vertical** under **Arrangement**. For the tower’s numeral style,
open **Astrolabe mode and rings** and tick **Show Old Czech time ring**
and **Gothic outer ring numerals**.

[![The Orloj after the restoration, with the Apostles’ windows above the two dials](photos/orloj-after-2018.png)](photos/orloj-after-2018.png)

### Calendar on the tower

Look closely at the rim of the lower dial. On the tower,
the days, letters, saints’ names and syllables of the *cisioján* occupy
a narrow band. The app replaces that band with month names and a numbered
scale, and shows the day’s saint or feast in the footer. Its medallions
come from a photograph of Mánes’s original plate. The tower displays a copy.

[![The 2018 calendar copy with its blue outer band and twelve monthly scenes](photos/calendar-desk-after-2018.png)](photos/calendar-desk-after-2018.png)

### Reading the astrolabe

On the tower, the Roman numerals sit directly on the
coloured sky. The app gives them a separate dark ring and draws the Latin
inscriptions in light lettering. The outer ring can show modern Arabic numerals in place of the
Gothic forms in the photograph.

[![The restored astrolabe with its Gothic hour ring, gilded globe and red twilight band](photos/astrolabe-after-2018.png)](photos/astrolabe-after-2018.png)

**Where to read the Sun.** In the photograph above, look for the narrow
ladder of gold graduations around the zodiac. The centre of the gilded
Sun sits inside that rim, closer to the centre of the zodiac ring.
For a better reading of the Sun’s position, follow the centre line of
the golden hand to the **outer edge of the ladder**. The offset dates
back to the [rebuilding of 1864–66 and subsequent adjustments](https://orloj.eu/cs/zapad_slunce.htm).

In an ideal projection the ecliptic is tangent to the two tropics at
the solstices and crosses the celestial equator at the equinoxes.
Those are different kinds of contact. The Sun reaches its greatest or
least distance from the pivot at a solstice, but passes through the
equatorial circle on its way from one tropic to the other. Even after
the zodiac was enlarged, [measurements of the Prague dial](https://www.orloj.eu/cs/povetron.htm)
showed that its rim still fell short of the painted tropics.

In the app, **use the centre of the Sun**. It follows the calculated
ecliptic in all three models. In **Sky** the Sun reaches the tropics and
crosses the equator according to its calculated longitude. The golden
hand keeps CET in the default Prague configuration, so the Sun can move slightly to either side of it.
In both gear models the Sun stays on the hand as it does on the tower, and the
gear ratios determine when it reaches each seasonal point.

**When the hand obscures the hour.** The broad golden hand can hide a
Roman numeral at any time of year. Near the June solstice, the Sun and
zodiac crowd the scale as well. Follow the bar through the pivot to
its T-shaped end on the opposite side. Both halves of the Roman scale
run from I to XII, so the centre of the T marks the same hour and the
same fraction of the interval to the next hour.

[![Model at 10:00 CET on 21 June 2026, with the opposite T pointing to X at lower right](screenshots/summer-solstice.png)](screenshots/summer-solstice.png)

At 10:00 CET on 21 June 2026, the Sun partly covers the upper-left X.
The T points to the unobstructed X at lower right. Use the golden hand
to distinguish morning from evening and to read the outer 24-hour ring.
On that ring the opposite end is twelve hours away.

## The 2016–18 restoration

Prague [sought a contractor in 2016](https://www.euro.cz/clanky/staromestska-radnice-projde-rekonstrukci-praha-hleda-zhotovitele-1307467/).
[Work on the tower](https://www.avers.cz/vez-staromestska-radnice.html)
began in February 2017. The clock was dismantled early in 2018 and
resumed operation on 28 September, St Wenceslas Day.

| Before the restoration | After the restoration |
| --- | --- |
| [![Old Town Hall clock before 2018](photos/orloj-before-2018.png)](photos/orloj-before-2018.png) | [![Old Town Hall clock after 2018](photos/orloj-after-2018.png)](photos/orloj-after-2018.png) |

**Above the dials**, compare the pale underside of the canopy with the
blue sky painted beneath it after restoration. The Apostles’ windows
also received new stained glass. Behind the façade, the restorers set
the medieval frame back on timber beams and replaced the post-war
winding equipment with three wooden rope drums containing electric drives.

| Astrolabe before 2018 | Astrolabe after 2018 |
| --- | --- |
| [![Earlier astrolabe with a painted map and ochre twilight](photos/astrolabe-before-2018.png)](photos/astrolabe-before-2018.png) | [![Later astrolabe with a gold globe and red twilight](photos/astrolabe-after-2018.png)](photos/astrolabe-after-2018.png) |

**At the centre of the astrolabe**, a gilded globe replaced the painted
map. The later photograph also shows a change made after the unveiling.
The [clock keeper’s log](https://orloj.eu/download/orlojni_kniha.pdf#page=40)
dates completion of the red twilight band to 29 May 2019.

| Calendar before 2018 | Calendar after 2018 |
| --- | --- |
| [![Calendar plate before 2018, showing the painted medallions and densely lettered rim](photos/calendar-desk-before-2018.png)](photos/calendar-desk-before-2018.png) | [![The 2018 calendar copy with its blue outer band and twelve monthly scenes](photos/calendar-desk-after-2018.png)](photos/calendar-desk-after-2018.png) |

**Below the astrolabe**, Stanislav Jirčík’s 2018 copy of the Mánes
calendar replaced the post-war copy by Bohumír Číla. Compare the outer
bands and the figures in the twelve large medallions. The different
positions of the months reflect the dates of the photographs.

## Artwork and sources

The offline eclipse map uses public-domain land outlines from
[Natural Earth at 1:110 million](https://www.naturalearthdata.com/downloads/110m-physical-vectors/).
Orloj calculates the visibility areas with Astronomy Engine.

Moon info and the lunar eclipse preview use a cropped, reduced and
contrast-adjusted version of [Lunar Near Side](https://science.nasa.gov/resource/lunar-near-side-2/)
from the Lunar Reconnaissance Orbiter. Image credit goes to NASA/Goddard
Space Flight Center/Arizona State University. The app keeps the lunar
surface in a fixed orientation and draws the phase or eclipse shadow
over it. The image is bundled for offline use.

The offline catalogue uses names, coordinates and time zones adapted
from [GeoNames](https://www.geonames.org/about.html) via
[geonamescache](https://pypi.org/project/geonamescache/3.0.2/).
GeoNames data are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The selection, aliases, categories and fixed offsets are specific to
this app. Elevations are approximate. The observer model
uses elevation, but assumes a level horizon without local terrain.
Southern references include the Chilean weather stations at
[Puerto Toro](https://climatologia.meteochile.gob.cl/application/informacion/fichaDeEstacion/550003)
and [Cape Horn](https://climatologia.meteochile.gob.cl/application/informacion/fichaDeEstacion/550002),
the [British Antarctic Survey station list](https://legacy.bas.ac.uk/met/READER/surface/stationpt.html)
and [NOAA’s South Pole site](https://gml.noaa.gov/grad/antuv/SouthPole.jsp).

The [Czech city selection](https://en.wikipedia.org/wiki/Czech_Republic#Largest_cities)
uses municipal populations at 1 January 2026. The optional Czech collection
uses selected names, coordinates and approximate elevations from the
[GeoNames Czechia extract](https://download.geonames.org/export/dump/CZ.zip)
([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), with adapted
labels and categories. Additional landmark coordinates are rounded from
the Czech Wikipedia articles linked in the location notes. Their approximate
ground elevations use [Mapzen Terrain Tiles](https://registry.opendata.aws/terrain-tiles/)
([sources and attribution](https://github.com/tilezen/joerd/blob/master/docs/attribution.md)).
The following two observatories publish their own coordinates and elevations,
as listed by
[Ondřejov](https://www1.asu.cas.cz/english/kontakt/) and
[Kleť](https://klet.org/en/contact) ([altitude](https://klet.org/en/about-klet-observatory)).


Ltosnar photographed Josef Mánes’s calendar plate on 2 January 2019.
The [original photograph](https://commons.wikimedia.org/wiki/File:Kalendářní_deska_(originál_uložený_v_muzeu_hlavního_města_Prahy).jpg)
is included as `manes.jpg`. The app crops the photograph, adds a date
scale and keeps the central disc upright. The photograph and adapted
calendar artwork are licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

The six photographs in `photos/` are separate from `manes.jpg` and are
included as supplied in PNG format.

For the distinction between signs and constellations, see the entry on
the [zodiac in the Cambridge Illustrated Dictionary of Astronomy](https://www.cambridge.org/core/books/abs/cambridge-illustrated-dictionary-of-astronomy/z/DDDAB9A4FC15632848A42C989785741B).

Further reading in Czech on [orloj.eu](https://www.orloj.eu/)

- [Petr Skála on the gear ratios, lunar phase and manual adjustments (PDF)](https://orloj.eu/download/serizovani_astrolabu_orloje.pdf)
- [Astrolabe gearing](https://www.orloj.eu/cs/zuby_kol_astrolabu.htm)
- [The Old Czech hour ring](https://www.orloj.eu/cs/orloj_ctyriadvacetnik.htm)
- [Mánes’s calendar](https://www.orloj.eu/cs/orloj_manes_kalendar.htm)
- [Comparison of the 1866 and 1946 plates (PDF)](https://www.orloj.eu/download/Desky_1866_1946+tabulka.pdf)
- [Calendar simulator](https://www.orloj.eu/cs/simulator_kalendaria.htm)
- [Restoration of the dial and mechanism in 2018](https://www.orloj.eu/cs/2018.htm)
- [The 2018 calendar copy](https://www.novinky.cz/clanek/domaci-praha-necha-nahradit-kalendarium-z-orloje-40431586)
- [Bohumír Číla and the post-war calendar copy](https://orloj.eu/cs/cila.htm)

## Inside the Orloj in 3D

[CESNET’s interactive 3D model](https://orloj.cesnet.cz/app/) lets you
look behind the two dials and watch the entire clock in motion, from
Romuald Božek’s chronometer and the winding mechanism to the procession
of the Apostles. Set a date and time, zoom in on individual gears or
speed up the clock to follow their movement.

The [project website](https://orloj.cesnet.cz/) explains how the team
recorded more than 750 principal parts without dismantling the clock.
They used a periscopic lens to photograph hard-to-reach places and
combined the photographs with historical drawings and measurements
taken on site. The 3D viewer downloads about 250 MB of data.

## How to read the astrolabe

The YouTube video [The Prague Astronomical Clock](https://www.youtube.com/watch?v=vgV3yzS5R8o)
offers an excellent introduction to the Orloj, especially its astrolabe.
It explains how the dial was designed, what its lines, curves and numerals
mean, and how to read the positions of the Sun, the Moon and the zodiac ring.
