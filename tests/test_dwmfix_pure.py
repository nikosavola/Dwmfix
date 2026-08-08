"""Tests for the pure-Python logic extracted into dwmfix_pure.py.

These tests import only dwmfix_pure (no PyQt6 / pywin32 dependency), so they
can run on any platform, including Linux CI.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dwmfix_pure import is_newer_version, format_display_text


class TestIsNewerVersion:
    def test_clearly_newer(self):
        assert is_newer_version("2.0.0", "1.0.0") is True

    def test_clearly_older(self):
        assert is_newer_version("1.0.0", "2.0.0") is False

    def test_equal(self):
        assert is_newer_version("1.2.3", "1.2.3") is False

    def test_differing_segment_counts_shorter_online(self):
        # "1.2" is padded to "1.2.0" for comparison -> equal, not newer.
        assert is_newer_version("1.2", "1.2.0") is False

    def test_differing_segment_counts_newer_online(self):
        # "1.2.1" vs "1.2" (padded to "1.2.0") -> online is newer.
        assert is_newer_version("1.2.1", "1.2") is True

    def test_non_numeric_fallback_behavior(self):
        # Locks in CURRENT (buggy/limited) behavior: when either version fails
        # to parse as dotted integers, is_newer_version falls back to a plain
        # string comparison instead of a proper semver comparison. This is a
        # known limitation tracked separately and intentionally NOT fixed here;
        # this test only documents/preserves the existing behavior.
        # String comparison: "10.0" < "9.0" lexicographically ("1" < "9"),
        # even though 10.0 is numerically newer than 9.0.
        assert is_newer_version("10.0", "9.0beta") is False


class TestFormatDisplayText:
    def test_no_items_checked(self):
        items = [("Display 1 (1920x1080) [Primary]", False), ("Display 2 (2560x1440)", False)]
        assert format_display_text(items) == "None"

    def test_one_checked(self):
        items = [("Display 1 (1920x1080) [Primary]", False), ("Display 2 (2560x1440)", True)]
        assert format_display_text(items) == "Display 2"

    def test_multiple_checked(self):
        items = [
            ("Display 1 (1920x1080) [Primary]", True),
            ("Display 2 (2560x1440)", True),
            ("Display 3 (1280x1024)", False),
        ]
        assert format_display_text(items) == "Displays: 1, 2"

    def test_empty_list(self):
        assert format_display_text([]) == "None"

    def test_checked_item_without_display_falls_back_to_index(self):
        items = [("Some Unrelated Label", True), ("Display 2 (2560x1440)", False)]
        assert format_display_text(items) == "Display 0"
