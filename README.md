# Hipcam PTZ for Home Assistant

Pan/tilt control for cheap Hi3510 / "Hipcam" IP cameras: the ones whose web UI lives at
`http://<ip>/web/` and sends PTZ commands to `cgi-bin/hi3510/ptzctrl.cgi`.

- **Actions** `hipcam_ptz.set_view` / `hipcam_ptz.save_view`: jump to or save numbered views (1, 2, 3…)
- **Nudge buttons**: Left / Right / Up / Down, for aiming the camera before you save a view

## Install

**HACS:** HACS → ⋮ → Custom repositories → `https://github.com/tgxn/hacs-hipcam-ptz`, type *Integration*.
Install it, then restart Home Assistant.

**Manual:** copy `custom_components/hipcam_ptz` into your Home Assistant `config/custom_components/` folder,
then restart.

Then go to **Settings → Devices & services → Add integration → Hipcam PTZ**. Enter the camera's IP and the
username/password you use for its web UI.

## Actions

| Action | Fields | What it does |
|---|---|---|
| `hipcam_ptz.set_view` | `view` | Move to saved view N |
| `hipcam_ptz.save_view` | `view` | Save the current position as view N (overwrites) |
| `hipcam_ptz.remove_view` | `view` | Delete view N |
| `hipcam_ptz.move` | `direction`, optional `duration_ms`, `speed` | Move left/right/up/down briefly, then stop |

All actions take an optional `config_entry_id`. You only need it if you have more than one camera set up.

View numbers are the camera's preset slots, numbered the same as the preset box in the camera's web UI.
Presets you already saved there work as views straight away.

```yaml
action: hipcam_ptz.set_view
data:
  view: 2
```

## Saving a view

1. Aim the camera with the Nudge buttons (or `hipcam_ptz.move`).
2. Developer tools → Actions → **Hipcam PTZ: Save view**, pick a number.

## Example dashboard card

```yaml
type: vertical-stack
cards:
  - type: picture-entity        # your camera's video entity, if you have one
    entity: camera.front
  - type: grid
    columns: 3
    square: false
    cards:
      - type: button
        name: View 1
        icon: mdi:numeric-1-box
        tap_action: { action: perform-action, perform_action: hipcam_ptz.set_view, data: { view: 1 } }
      - type: button
        name: View 2
        icon: mdi:numeric-2-box
        tap_action: { action: perform-action, perform_action: hipcam_ptz.set_view, data: { view: 2 } }
      - type: button
        name: View 3
        icon: mdi:numeric-3-box
        tap_action: { action: perform-action, perform_action: hipcam_ptz.set_view, data: { view: 3 } }
  - type: grid
    columns: 4
    square: false
    cards:
      - type: button
        entity: button.ptz_camera_192_168_1_50_nudge_left
        tap_action: { action: perform-action, perform_action: button.press, target: { entity_id: button.ptz_camera_192_168_1_50_nudge_left } }
      - type: button
        entity: button.ptz_camera_192_168_1_50_nudge_up
        tap_action: { action: perform-action, perform_action: button.press, target: { entity_id: button.ptz_camera_192_168_1_50_nudge_up } }
      - type: button
        entity: button.ptz_camera_192_168_1_50_nudge_down
        tap_action: { action: perform-action, perform_action: button.press, target: { entity_id: button.ptz_camera_192_168_1_50_nudge_down } }
      - type: button
        entity: button.ptz_camera_192_168_1_50_nudge_right
        tap_action: { action: perform-action, perform_action: button.press, target: { entity_id: button.ptz_camera_192_168_1_50_nudge_right } }
```

Nudge button entity IDs come from the device name. Check yours on the device page.

## Options

On the integration, choose **Configure**:

| Option | Default | Meaning |
|---|---|---|
| Movement speed | 45 | 1 (slow) to 63 (fast) |
| Nudge duration | 300 ms | How long a Nudge button moves the camera |

## Protocol notes

```
GET /web/cgi-bin/hi3510/ptzctrl.cgi?-step=0&-act=left&-speed=45     # starts moving
GET /web/cgi-bin/hi3510/ptzctrl.cgi?-step=0&-act=stop&-speed=45     # stops
GET /web/cgi-bin/hi3510/param.cgi?cmd=preset&-act=goto&-status=1&-number=0   # view 1 (0-based on the wire)
```

The requests use HTTP Basic auth. The camera closes every connection, so the client never reuses sockets. The
camera has no command that lists which presets are in use.
