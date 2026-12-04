# Tiny Pedal Prettify


A portable Windows telemetry overlay for **Le Mans Ultimate**, built on TinyPedal. Translucent panels and orange driver highlights keep standings, lap times and vehicle condition visible from the cockpit.

![Standings, lap timing, weather and pedal inputs at Daytona in Le Mans Ultimate](docs/screenshots/daytona-cockpit.png)

## Getting started

Extract the Windows ZIP to a writable folder, open `TinyPedal-Prettify`, and launch `tinypedal.exe`. Select the **Prettify** preset and enter a driving session in Le Mans Ultimate.

## Customize your HUD

The main window is an overlay control center with a dark-and-orange theme, left navigation, expandable overlay cards, and a live preview. Choose **Overlays**, search for a panel, and select its card to enable it or adjust width, height, and background opacity. **More settings** opens searchable options organized into Appearance, Layout, Behavior, and Advanced categories. Use **Preview overlays** to show enabled overlays outside a session. Unlock the layout to move or resize panels on screen, then lock it again before driving. **Presets**, **Settings**, and **Tools** are available in the sidebar. **Settings > Accent color** changes the main app and decorative overlay headers and highlights, with a color picker, hex field, and reset to orange. Flags, warnings, telemetry, and class colors keep their meanings. Per-overlay configuration remains available; disable **Enable Global Accent** and choose **Accent Color** under Appearance to override one overlay.

| Damage & Tyres | Input Telemetry |
| --- | --- |
| ![Tyre temperatures, wear and damage by component](docs/screenshots/damage-and-tyres.png) | ![Pedal traces, gear, speed and steering angle](docs/screenshots/input-telemetry.png) |

## Credits and license

Tiny Pedal Prettify is based on [TinyPedal 2.53.0](https://github.com/TinyPedal/TinyPedal) and is distributed under the [GNU General Public License, version 3 or later](LICENSE.txt). See the [upstream contributors](docs/contributors.md) and [third-party notices](docs/licenses).
