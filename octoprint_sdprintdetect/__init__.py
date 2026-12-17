"""
OctoPrint-SDPrintDetect (SD Print Detect): makes OctoPrint see a print from the
printer's SD card that was already running when OctoPrint connected.

OctoPrint detects a print started from the printer's own screen only when it
saw the printer open the file ("File opened: <name> Size: <size>"). After
connecting mid-print (e.g. the OctoPi restarted) it never sees that line and
stays "Operational".

A few seconds after OctoPrint connects, this plugin sends M27 (SD print status)
and M27 C (current file) through OctoPrint's connection. When an SD print is
running, the octoprint.comm.protocol.gcode.received hook turns the M27 C answer
("Current file: DOSNAME Long name") into "File opened: DOSNAME Size: <total>".
OctoPrint then selects that SD file, and its own M27 polling finds the print
running and switches to "Printing from SD" (startPrint with external_sd sends
no command to the printer). Nothing this plugin sends changes the print.

Don't select the file in OctoPrint's SD list instead: that sends M23, and
Marlin aborts the running print when it opens another file.
"""

import re
import threading
import time

import octoprint.plugin
from octoprint.events import Events

# Marlin's answers to M27 (CardReader::report_status) and M27 C
SD_PRINTING = 'SD printing byte'     # "SD printing byte <pos>/<size>": printing or paused
SD_NOT_PRINTING = 'Not SD printing'
SD_CURRENT_FILE = 'Current file:'    # "Current file: DOSNAME Long name" or "Current file: (no file)"
QUERY_TIMEOUT = 5                    # Seconds to wait for the answers


class SdPrintDetectPlugin(octoprint.plugin.SettingsPlugin,
                          octoprint.plugin.TemplatePlugin,
                          octoprint.plugin.EventHandlerPlugin):

  def __init__(self):
    super().__init__()
    self._waiter = None                # The M27 / M27 C answers being collected

  ## SettingsPlugin

  def get_settings_defaults(self):
    return dict(
      update_channel='stable',   # Software Update: 'stable' (main releases) or 'develop' (pre-releases too)
      enabled=True,              # Look for a running SD print after OctoPrint connects
      delay=5,                   # Seconds after connecting, so OctoPrint's handshake (M115, M20) goes first
    )

  ## TemplatePlugin

  def get_template_configs(self):
    return [dict(type='settings', custom_bindings=False)]

  def is_template_autoescaped(self):
    return True                  # The template has no unescaped variables

  ## EventHandlerPlugin

  def on_event(self, event, payload):
    if event == Events.CONNECTED and self._settings.get_boolean(['enabled']):
      threading.Thread(target=self._detect, daemon=True).start()

  ## Detection

  def _detect(self):
    time.sleep(max(self._settings.get_int(['delay']) or 0, 0))
    if (not self._printer.is_operational()
        or self._printer.is_printing() or self._printer.is_paused()):
      return                     # Disconnected again, or OctoPrint already knows about a job
    waiter = dict(event=threading.Event(), status='', file=None, opened='')
    self._waiter = waiter
    try:
      self._printer.commands(['M27', 'M27 C'])
      if not waiter['event'].wait(QUERY_TIMEOUT):
        self._logger.info(f'SD Print Detect: no answer to M27 / M27 C in {QUERY_TIMEOUT}s')
        return
    finally:
      self._waiter = None
    if waiter['opened']:
      self._logger.info(f'SD Print Detect: running SD print found, told OctoPrint "{waiter["opened"]}"')

  def on_gcode_received(self, comm, line, *args, **kwargs):
    """octoprint.comm.protocol.gcode.received: reads the answers to _detect's
    M27 and M27 C, and rewrites the M27 C answer while an SD print runs."""
    waiter = self._waiter
    if waiter is None:
      return line
    if not waiter['status'] and (SD_PRINTING in line or SD_NOT_PRINTING in line):
      waiter['status'] = line.strip()
    elif waiter['file'] is None and line.startswith(SD_CURRENT_FILE):
      waiter['file'] = line.strip()
      printing = re.search(r'(\d+)/(\d+)', waiter['status']) if SD_PRINTING in waiter['status'] else None
      parts = waiter['file'][len(SD_CURRENT_FILE):].split()
      if printing and parts and parts[0] != '(no':
        waiter['opened'] = f'File opened: {parts[0]} Size: {printing.group(2)}'
        line = waiter['opened'] + '\n'
    if waiter['status'] and waiter['file'] is not None:
      waiter['event'].set()
    return line


__plugin_name__ = 'SD Print Detect'
__plugin_pythoncompat__ = '>=3.7,<4'
__plugin_implementation__ = SdPrintDetectPlugin()

GITHUB_USER = 'lincolncoutinho'
GITHUB_REPO = 'LCoutinho-OctoPrint-SDPrintDetect'


def _get_update_information(*args, **kwargs):
  """Software Update: new versions are the GitHub releases (tag = version).

  Two channels, chosen in the plugin's settings:
    stable   releases of main (e.g., 0.1.0)
    develop  also the pre-releases built from develop (e.g., 0.2.0rc1)
  """
  plugin = __plugin_implementation__
  version = plugin._plugin_version
  develop = plugin._settings.get(['update_channel']) == 'develop'
  return dict(sdprintdetect=dict(
    displayName='SD Print Detect',
    displayVersion=version,
    type='github_release',
    user=GITHUB_USER,
    repo=GITHUB_REPO,
    current=version,
    prerelease=develop,
    prerelease_channel='develop' if develop else None,
    stable_branch=dict(branch='main', name='Stable', commitish=['main']),
    prerelease_branches=[dict(branch='develop', name='Development', commitish=['develop', 'main'])],
    pip=f'https://github.com/{GITHUB_USER}/{GITHUB_REPO}/archive/{{target_version}}.zip',
  ))


__plugin_hooks__ = {
  'octoprint.plugin.softwareupdate.check_config': _get_update_information,
  'octoprint.comm.protocol.gcode.received': __plugin_implementation__.on_gcode_received,
}
