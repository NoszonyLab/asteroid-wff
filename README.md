# asteroid-wff

Converts watch faces of the [Watch Face Format](https://developer.android.com/training/wearables/wff) of Wear OS
to ordinary QML watch faces of [AsteroidOS](https://asteroidos.org).

![Modular 24h on AsteroidOS](docs/modular-24h.png)

- from a source project or an APK, on the computer; there is no engine on the watch
- time, weather, complications, conditions, bitmap fonts, gradients, masks, ambient mode
- over the wallpaper, or with the background of the face
- the options of the face and the sources of its complications in the settings of the watch
- everything that cannot be converted is named, and stops the conversion
- a directory or a package

## Requirements

- Python 3.11 or later with [fontTools](https://github.com/fonttools/fonttools) and
  [Pillow](https://python-pillow.org).
- AsteroidOS with Qt 6.8 or later on the watch.
- The right to convert the face.

## Use

```sh
pip install .
wff2asteroid face.apk -o out --ipk
```

It prints what it had to approximate or refuse, with the lines of `watchface.xml`.

| Option | |
|---|---|
| `--name NAME` | file name of the face |
| `--set ID=VALUE` | default of a configuration, or of a complication slot: `--set slot0=battery` |
| `--background wallpaper\|own` | default of the background |
| `--allow-missing` | go on without what is refused |
| `--font-rights` | take fonts along that do not say they may be passed on |
| `--preview IMAGE` | another preview than the face's own |
| `--require-ambient-offload` | fail without an `ambient.json`, see below |
| `--ipk` | also a package, with `--package-version` and `--license` |

Sources for complications: `battery`, `steps`, `heart-rate`, `notifications`, `date`, `weekday`, `temperature`,
`feels-like`, `uv`, `high`, `low`, `weather`.

## Install

The package:

```sh
opkg install asteroid-watchface-*.ipk
```

Or, without root, copy `out/<name>/usr/share/asteroid-launcher/` to `~/.local/share/asteroid-launcher/` of the
user `ceres`. Then choose the face in *Settings → Watchface*. A long press there opens its options, and removes a
face that was copied.

The options of a face are in dconf below `/org/asteroidos/watchfaces/<name>/`, the steps of all converted faces below
`/org/asteroidos/wff2asteroid/`. Both stay when a face is removed.

## What AsteroidOS does not have

- chance of rain. Weather now, feels-like and steps of three hours come from an AsteroidOSSync that sends them; without
  it the face gets the highest and lowest temperature of the days. The UV index only if the phone sends one
- sources of other apps: a slot gets the nearest one of the watch, or stays empty
- pictures from the phone, animated pictures, taps on a face, motion effects

A watch whose display shows the time by itself in ambient mode does not draw the face then. For a face whose ambient
mode is one or two digital clocks in bitmap fonts, over rectangles and pictures that stand still, the converter writes
`<name>/ambient.json` with pictures: the launcher can give those to the display, and they look like the face. For
other faces the report says why there is no such file; `--require-ambient-offload` makes that an error.

## How it works

The elements become QML items, expressions become bindings, and a binding depends only on what it names: what
does not name seconds is not evaluated every second. Arcs are
shapes, without shaders of their own. Fonts are reduced to the characters they need and renamed. Sensors run only for a face
that shows them, the heart rate once in ten minutes.

A plain background of a face gives way to the wallpaper, a picture or a gradient stays, and so does one that the
face hides things with. Ambient mode always has that of the face. The page of the face in the settings has both.

[`coverage.py`](src/wff2asteroid/coverage.py) says what becomes of each element, and
[`sources.py`](src/wff2asteroid/sources.py) of each data source. A test compares both with the names in the
specification.

## Build

```sh
podman build -t wff-tests tests
podman run --rm -v "$PWD":/w:z -w /w wff-tests tests/run.sh
```

`tools/gen-names.py` reads the specification again.

## License

GPL-3.0-or-later for the converter and BSD-3-Clause for what it copies into the faces, see
[`LICENSE.md`](LICENSE.md).
