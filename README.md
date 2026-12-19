# AsgharDownloader-Settings

Live settings for the **Asghar Downloader** Android app
(`aliasghar317/AsgharDownloader-V2`).

This repository is public on purpose: the installed app downloads the settings
file itself, and a private repository cannot be read anonymously. The app
therefore reads its settings from here, and the app's own repository can stay
private.

## What the app reads

| | |
|---|---|
| File | `live-settings-v1.json` on `main` |
| Address the app uses | `https://raw.githubusercontent.com/aliasghar317/AsgharDownloader-Settings/main/live-settings-v1.json` |
| Schema | `schema_version` **2** |

The app checks this file when it opens and about once a minute while it is in
the foreground. A change becomes visible **without installing a new APK**.
Holding the app title on the home screen forces an immediate re-read.

## How to change the settings

1. Edit `live-settings-v1.json`.
2. Check it before publishing:

   ```bash
   python3 tools/validate.py live-settings-v1.json
   ```

3. Commit to `main`.

CI runs the same validator on every push and pull request, so a broken file is
reported before it can reach a phone.

### Rules that matter

- Only these values are editable: `text`, `size_sp` (5–32, or `null` to keep
  the built-in responsive size), `move_x_dp` and `move_y_dp` (-16 to +16).
  Any value outside that range is silently ignored by the app.
- Do not rename keys, rename groups, add messages, or change `schema_version`.
  A message ID the app does not know is simply not shown.
- The app keeps the last good copy on the phone. If this file is malformed or
  the wrong schema version, the app keeps running with the previous settings.
- `announcements.message` and `announcements.popup` are shown **once** per
  `id`. Give a new `id` for every new announcement.
- **Never** put cookies, passwords, tokens or private URLs in this repository.
  It is public. The validator rejects files that look like cookie exports.

## What this repository cannot change

Anything that lives in the APK: button positions, new screens, new features,
the download engine (yt-dlp) itself, the launcher icon and splash artwork.
Those need a new build of the app.

The app's own `live-settings-v1.json` is only a build-time copy used by the
project's unit tests; this repository is the file the installed app reads.
