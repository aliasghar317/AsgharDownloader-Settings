#!/usr/bin/env python3
"""Validate the live settings file that AsgharDownloader reads at runtime.

Usage:
    python3 tools/validate.py [path/to/live-settings-v1.json]

The app silently rejects a file it cannot parse and keeps the last good copy,
so a mistake here would never show up on a phone. This script catches those
mistakes before the file is published to the main branch.

Rules mirror LiveSettingsCodec.kt in AsgharDownloader-V2 (schema_version 2).
Exit code 0 = publishable, 1 = the file would be rejected or is unsafe.
"""
import json
import re
import sys
from pathlib import Path

MAX_TEXT = 240
SIZE_RANGE = (5, 32)
OFFSET_RANGE = (-16, 16)

SCREEN_GROUPS = (
    "home", "downloads", "download_status", "folders", "cookies", "dialogs",
    "player", "folder_items", "platforms", "download_progress",
    "welcome_dialog", "splash",
)
QUALITIES = {"4k", "1080p", "720p", "480p", "360p", "240p", "mp3"}
HOME_SECTIONS = {"url", "quality", "ytdlp", "cookies"}
DOWNLOAD_PARTS = {"cookies", "build", "crash", "empty"}
PLAYER_PARTS = {"lock", "eq", "speed", "resize", "rotate", "pip", "audio"}
THEMES = {"dark", "purple", "light"}
RESIZE_MODES = {1, 2, 3, 4, 5, 6}
TOP_LEVEL = {
    "schema_version", "screens", "messages", "cookie_instructions",
    "announcements", "links", "app_options", "dynamic_layouts",
}
MESSAGE_IDS = {
    "updates_are_being_fetched", "an_update_is_already_running", "update_in_progress",
    "no_valid_video_link_was_found_in_the_share", "downloader_is_still_preparing",
    "invalid_or_unsupported_url", "select_a_quality_first",
    "could_not_start_the_download_please_try_again", "could_not_open_link",
    "the_crash_was_copied_paste_it_in_the_chat",
    "screen_is_locked_tap_the_lock_icon_to_unlock", "this_file_cannot_be_played",
    "this_video_cannot_be_resized", "this_phone_has_no_sound_effects",
    "this_phone_has_only_one_sound_effect", "this_is_the_last_video",
    "floating_window_works_while_a_video_is_playing",
    "screen_locked_tap_the_padlock_to_unlock", "cookies_already_saved_help",
    "built_in_cookies_disabled", "file_path_not_available", "paste_a_video_link",
    "cookies_saved_vpn_off", "cookies_expired", "cookies_need_refresh",
    "cookies_added_warning", "cookies_added_confirmed", "no_cookies", "not_signed_in",
    "built_in_cookies_restored", "the_built_in_cookies_could_not_be_restored",
    "all_cookies_cleared", "built_in_cookies_cleared", "all_cookies", "cookies_vpn_only",
}
SECRET_PATTERNS = (
    re.compile(r"__Secure-[13]PSID", re.I),
    re.compile(r"(?i)\b(?:set-cookie|cookie)\s*:"),
    re.compile(r"(?i)\b(?:token|password|secret|api[_-]?key)\s*[=:]"),
    re.compile(r"(?i)[A-Za-z0-9_.-]+\.(?:youtube|google|googleusercontent)\.com\s+TRUE\s+"),
    re.compile(r"^\s*#HttpOnly_", re.M),
    re.compile(r"(?:^|\n)\s*#?\s*(?:SID|HSID|SSID|APISID|SAPISID)\s+"),
)

errors: list[str] = []
warnings: list[str] = []


def fail(msg: str) -> None:
    errors.append(msg)


def warn(msg: str) -> None:
    warnings.append(msg)


def is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_text(value, where: str) -> None:
    if not isinstance(value, str):
        fail(f"{where}: must be text")
    elif not value.strip():
        fail(f"{where}: text is empty")
    elif len(value) > MAX_TEXT:
        fail(f"{where}: text is longer than {MAX_TEXT} characters")


def check_style_item(item: dict, where: str) -> None:
    check_text(item.get("text"), where)
    if "size_sp" not in item:
        return
    for key in ("size_sp", "move_x_dp", "move_y_dp"):
        if key not in item:
            fail(f"{where}: '{key}' is missing (all four style fields are required)")
            return
    size = item["size_sp"]
    if size is not None:
        if not is_number(size):
            fail(f"{where}: size_sp must be a number or null")
        elif not SIZE_RANGE[0] <= size <= SIZE_RANGE[1]:
            fail(f"{where}: size_sp {size} is outside {SIZE_RANGE[0]}-{SIZE_RANGE[1]} "
                 f"(the app ignores it)")
    for key in ("move_x_dp", "move_y_dp"):
        value = item[key]
        if value is None:
            continue
        if not is_number(value):
            fail(f"{where}: {key} must be a number")
        elif not OFFSET_RANGE[0] <= value <= OFFSET_RANGE[1]:
            fail(f"{where}: {key} {value} is outside {OFFSET_RANGE[0]}-{OFFSET_RANGE[1]} "
                 f"(the app ignores it)")


def check_screens(data: dict) -> None:
    screens = data.get("screens")
    if not isinstance(screens, dict):
        fail("screens: must be an object")
        return
    if not isinstance(screens.get("home"), dict):
        fail("screens.home: must be an object (the app rejects the file without it)")
    for group, entries in screens.items():
        if group not in SCREEN_GROUPS:
            warn(f"screens.{group}: the app does not read this group")
        if not isinstance(entries, dict):
            fail(f"screens.{group}: must be an object")
            continue
        for key, entry in entries.items():
            where = f"screens.{group}.{key}"
            if isinstance(entry, str):
                check_text(entry, where)
            elif isinstance(entry, dict):
                check_style_item(entry, where)
                for name in sorted(set(entry) - {"text", "size_sp", "move_x_dp",
                                                 "move_y_dp", "built_in_size_sp"}):
                    warn(f"{where}: unknown field '{name}'")
                design = entry.get("built_in_size_sp")
                if "size_sp" in entry and not (
                        is_number(design) or
                        (isinstance(design, str) and design.startswith("responsive"))):
                    warn(f"{where}: built_in_size_sp should be the built-in sp size "
                         f"or a 'responsive: ...' note")
            else:
                fail(f"{where}: must be text or an object with a 'text' field")


def check_messages(data: dict) -> None:
    messages = data.get("messages")
    if not isinstance(messages, dict):
        fail("messages: must be an object")
        return
    for key, value in messages.items():
        where = f"messages.{key}"
        if not re.fullmatch(r"[a-z0-9_]+", key):
            fail(f"{where}: message id must be lowercase letters, digits and underscores")
        check_text(value, where)
        if key not in MESSAGE_IDS:
            warn(f"{where}: not a message id the app knows; it will be ignored")
    for known in sorted(MESSAGE_IDS - set(messages)):
        warn(f"messages: the app knows '{known}' but the file has no value for it")


def check_announcements(data: dict) -> None:
    announcements = data.get("announcements")
    if announcements is None:
        return
    if not isinstance(announcements, dict):
        fail("announcements: must be an object")
        return
    for name in ("message", "popup"):
        part = announcements.get(name)
        if part is None:
            continue
        where = f"announcements.{name}"
        if not isinstance(part, dict):
            fail(f"{where}: must be an object")
            continue
        if not isinstance(part.get("show"), bool):
            fail(f"{where}.show: must be true or false")
        ident = part.get("id")
        if not isinstance(ident, str) or not ident.strip():
            fail(f"{where}.id: a new id is required, otherwise it is shown only once")
    message = announcements.get("message")
    if isinstance(message, dict):
        check_text(message.get("text"), "announcements.message.text")
    popup = announcements.get("popup")
    if isinstance(popup, dict):
        for field in ("title", "body"):
            if field in popup:
                check_text(popup[field], f"announcements.popup.{field}")


def check_links(data: dict) -> None:
    links = data.get("links")
    if links is None:
        return
    if not isinstance(links, dict):
        fail("links: must be an object")
        return
    for key, value in links.items():
        if key not in ("whatsapp", "telegram"):
            warn(f"links.{key}: the app only reads whatsapp and telegram")
        if not isinstance(value, str) or not value.startswith("https://"):
            fail(f"links.{key}: must be a full https:// address")


def check_cookie_instructions(data: dict) -> None:
    steps = data.get("cookie_instructions")
    if steps is None:
        return
    if not isinstance(steps, list) or not all(isinstance(x, str) and x.strip() for x in steps):
        fail("cookie_instructions: must be a list of non-empty lines")


def check_player(player: dict) -> None:
    parts = player.get("parts")
    if parts is not None:
        if not isinstance(parts, dict):
            fail("app_options.player.parts: must be an object")
        else:
            for key, value in parts.items():
                if key not in PLAYER_PARTS:
                    fail(f"app_options.player.parts: unknown part '{key}'")
                if not isinstance(value, bool):
                    fail(f"app_options.player.parts.{key}: must be true or false")
    speeds = player.get("speeds")
    if speeds is not None:
        if (not isinstance(speeds, list) or not speeds or
                not all(is_number(x) and x > 0 for x in speeds)):
            fail("app_options.player.speeds: must be a list of positive numbers")
    order = player.get("resize_order")
    if order is not None:
        if not isinstance(order, list) or any(x not in RESIZE_MODES for x in order):
            fail("app_options.player.resize_order: values must be 1-6")
    if "default_resize" in player and player["default_resize"] not in RESIZE_MODES:
        fail("app_options.player.default_resize: must be 1-6")
    presets = player.get("eq_presets")
    if presets is not None and (not isinstance(presets, list) or
                                not all(isinstance(x, str) and x.strip() for x in presets)):
        fail("app_options.player.eq_presets: must be a list of preset names")
    labels = player.get("labels")
    if labels is not None and not isinstance(labels, dict):
        fail("app_options.player.labels: must be an object")


def check_app_options(data: dict) -> None:
    options = data.get("app_options")
    if options is None:
        return
    if not isinstance(options, dict):
        fail("app_options: must be an object")
        return
    sections = options.get("home_sections")
    if sections is not None:
        if not isinstance(sections, list):
            fail("app_options.home_sections: must be a list")
        else:
            for item in sections:
                if not isinstance(item, dict) or item.get("id") not in HOME_SECTIONS:
                    fail(f"app_options.home_sections: unknown part {item!r}")
    qualities = options.get("quality_choices")
    if qualities is not None:
        if not isinstance(qualities, list):
            fail("app_options.quality_choices: must be a list")
        else:
            for value in qualities:
                if str(value).lower() not in QUALITIES:
                    fail(f"app_options.quality_choices: unknown quality '{value}'")
    theme = options.get("theme")
    if theme is not None and theme not in THEMES:
        fail(f"app_options.theme: must be one of {sorted(THEMES)}")
    parts = options.get("downloads_parts")
    if parts is not None:
        if not isinstance(parts, dict):
            fail("app_options.downloads_parts: must be an object")
        else:
            for key, value in parts.items():
                if key not in DOWNLOAD_PARTS:
                    fail(f"app_options.downloads_parts: unknown part '{key}'")
                if not isinstance(value, bool):
                    fail(f"app_options.downloads_parts.{key}: must be true or false")
    player = options.get("player")
    if player is not None:
        if not isinstance(player, dict):
            fail("app_options.player: must be an object")
        else:
            check_player(player)
    ytdlp = options.get("ytdlp")
    if ytdlp is not None:
        if not isinstance(ytdlp, dict):
            fail("app_options.ytdlp: must be an object")
        else:
            minutes = ytdlp.get("interval_minutes")
            if minutes is not None and (not isinstance(minutes, int) or not 5 <= minutes <= 1440):
                fail("app_options.ytdlp.interval_minutes: must be an integer between 5 and 1440")
            for flag in ("show_build", "auto_on_metered", "auto_on_vpn"):
                if flag in ytdlp and not isinstance(ytdlp[flag], bool):
                    fail(f"app_options.ytdlp.{flag}: must be true or false")


def check_dynamic_layouts(data: dict) -> None:
    layouts = data.get("dynamic_layouts")
    if layouts is None:
        return
    if not isinstance(layouts, dict):
        fail("dynamic_layouts: must be an object")
        return
    for key, item in layouts.items():
        where = f"dynamic_layouts.{key}"
        if not isinstance(item, dict):
            fail(f"{where}: must be an object")
            continue
        size = item.get("size_sp")
        if size is not None:
            if not is_number(size):
                fail(f"{where}.size_sp: must be a number or null")
            elif not SIZE_RANGE[0] <= size <= SIZE_RANGE[1]:
                fail(f"{where}.size_sp: {size} is outside {SIZE_RANGE[0]}-{SIZE_RANGE[1]}")
        for name in ("move_x_dp", "move_y_dp"):
            value = item.get(name)
            if value is None:
                continue
            if not is_number(value):
                fail(f"{where}.{name}: must be a number")
            elif not OFFSET_RANGE[0] <= value <= OFFSET_RANGE[1]:
                fail(f"{where}.{name}: {value} is outside {OFFSET_RANGE[0]}-{OFFSET_RANGE[1]}")


def check_secrets(raw: str) -> None:
    for pattern in SECRET_PATTERNS:
        if pattern.search(raw):
            fail(f"the file looks like it contains cookies, a token or a password "
                 f"(matched {pattern.pattern!r}); this repository is public")


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "live-settings-v1.json")
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except FileNotFoundError:
        print(f"Not found: {path}")
        return 1
    except ValueError as exc:
        print(f"The file is not valid JSON: {exc}")
        return 1
    if not isinstance(data, dict):
        print("The file must be a JSON object")
        return 1

    check_secrets(raw)

    if data.get("schema_version") != 2:
        fail("schema_version: must be the number 2 (the app rejects any other version)")
    for key in sorted(set(data) - TOP_LEVEL):
        warn(f"{key}: the app does not read this top-level key")
    for required in ("screens", "messages"):
        if required not in data:
            fail(f"{required}: required section is missing")
    check_screens(data)
    check_messages(data)
    check_announcements(data)
    check_links(data)
    check_cookie_instructions(data)
    check_app_options(data)
    check_dynamic_layouts(data)

    for line in warnings:
        print(f"warning: {line}")
    for line in errors:
        print(f"error:   {line}")
    if errors:
        print(f"\nFAILED: {len(errors)} problem(s). "
              f"The app would reject this file or it is unsafe to publish.")
        return 1
    print(f"OK: {path} is a valid schema 2 settings file"
          + (f" ({len(warnings)} warning(s))" if warnings else "") + ".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
