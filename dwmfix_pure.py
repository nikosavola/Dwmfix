"""Pure-Python logic extracted from DWMfix.py for unit testing.

This module intentionally has no PyQt6 or pywin32 (win32gui/win32api/win32con)
imports so it can be imported and tested on any platform, including Linux CI,
where those Windows-only dependencies are unavailable.

DWMfix.py delegates to these functions so the shipped app and the test suite
share a single implementation instead of two copies that could drift apart.
"""


def is_newer_version(online: str, current: str) -> bool:
    """Return True if `online` version string is newer than `current`.

    Mirrors UpdateCheckThread.is_newer's exact behavior: numeric dotted-version
    comparison, padding the shorter version with zeros, falling back to a plain
    string comparison if either version string fails to parse as dotted
    integers. This fallback (and any other quirks) is preserved as-is; fixing
    the comparison algorithm itself is out of scope for this change.
    """
    try:
        o_parts = [int(p) for p in online.split(".")]
        c_parts = [int(p) for p in current.split(".")]
        max_len = max(len(o_parts), len(c_parts))
        o_parts += [0] * (max_len - len(o_parts))
        c_parts += [0] * (max_len - len(c_parts))
        return o_parts > c_parts
    except Exception:
        return online > current


def format_display_text(labels_and_checked: list) -> str:
    """Return the combo-box display text for a list of (item_text, is_checked) pairs.

    Mirrors CheckableComboBox.get_display_text's exact parsing rule: for each
    checked item, split its text on " " and take parts[1] if the text contains
    "Display"; otherwise fall back to the item's index (as a string) in place
    of the live Qt model row index used by the original method.
    """
    checked_texts = []
    for i, (txt, checked) in enumerate(labels_and_checked):
        if checked:
            if "Display" in txt:
                parts = txt.split(" ")
                if len(parts) > 1:
                    checked_texts.append(parts[1])
            else:
                checked_texts.append(str(i))

    if not checked_texts:
        return "None"
    elif len(checked_texts) == 1:
        return f"Display {checked_texts[0]}"
    else:
        return f"Displays: {', '.join(checked_texts)}"
