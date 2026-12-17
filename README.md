# OctoPrint-SDPrintDetect (SD Print Detect)

OctoPrint plugin that makes OctoPrint see a print from the printer's SD card
that was already running when OctoPrint connected.

Written for an Anycubic i3 Mega S with an MKS Robin Nano V2 board, Marlin
`bugfix-2.1.x` and OctoPrint 2.0.

## The problem

OctoPrint notices a print started from the printer's own screen only when it
is connected as the print starts: Marlin then sends
`File opened: <file> Size: <size>`, OctoPrint selects that SD file, and its
`M27` polling finds the print running. If OctoPrint connects during the print
(for example after restarting the OctoPi), Marlin doesn't send that line
again, and OctoPrint stays "Operational" while the printer prints. It would
then allow starting another print or sending commands.

Don't select the file in OctoPrint's SD list to fix it: that sends `M23`, and
Marlin aborts the running print when it opens another file.

## How it works

A few seconds after OctoPrint connects, the plugin sends `M27` (SD print
status) and `M27 C` (current file). Neither changes the print. If a print from
the SD card is running (`SD printing byte <pos>/<size>`), the plugin hands the
`M27 C` answer to OctoPrint as `File opened: <file> Size: <size>`, the line
Marlin sends when a print starts. OctoPrint then selects that file, its own
`M27` polling finds the print running, and it shows **Printing from SD** with
the progress and Cancel. OctoPrint sends no command to the printer for this.

If nothing is printing, or OctoPrint already knows about the job, nothing
changes.

A print paused on the printer's screen also answers `SD printing byte`, so
OctoPrint shows it as "Printing from SD" with the progress stopped.

## Requirements

- **OctoPrint 2.0** or newer, connected through its serial connector. Tested on
  OctoPrint 2.0.2 (OctoPi, Python 3.11) with an MKS Robin Nano V2.
- **Marlin** with `SDSUPPORT`. `M27 C` gives the file name; with
  `LONG_FILENAME_HOST_SUPPORT` it also gives the long name (not used).

## Install

In OctoPrint: **Settings > Plugin Manager > Get More... > ...from URL**, with

```
https://github.com/lincolncoutinho/LCoutinho-OctoPrint-SDPrintDetect/archive/main.zip
```

Or over SSH on the OctoPrint host (OctoPi paths):

```bash
/opt/octopi/oprint/bin/pip install https://github.com/lincolncoutinho/LCoutinho-OctoPrint-SDPrintDetect/archive/main.zip
sudo service octoprint restart
```

To try the work in progress, use `archive/develop.zip` instead.

Updates: OctoPrint's Software Update offers the new GitHub releases with a
one-click update. The plugin's settings choose the **update channel**:
**Stable** (the releases of `main`) or **Development** (also the pre-releases
built from `develop`). After changing it, use "Check for updates" in
Settings > Software Update.

This feature was part of
[SD Binary Upload](https://github.com/lincolncoutinho/LCoutinho-OctoPrint-SDBinaryUpload)
0.4.2. SD Binary Upload 0.5.0 leaves it to this plugin.

## Settings

| Setting | Default | |
| :-- | :-- | :-- |
| Update channel | Stable | Development also gets the pre-releases built from `develop` |
| On connect, show an SD print that is already running | on | |
| Wait after connecting | 5 s | So OctoPrint's own handshake (`M115`, `M20`) goes first |
