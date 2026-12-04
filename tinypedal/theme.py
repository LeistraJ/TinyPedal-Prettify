"""Shared decorative accent; race and telemetry colors remain independent."""

import re

from PySide2.QtGui import QColor

DEFAULT_ACCENT = "#f3943e"


def normalize_accent(value):
    if isinstance(value, str) and re.fullmatch(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})", value):
        return QColor(value).name()
    return None


def accent_color():
    from . import cfg
    return normalize_accent(cfg.application.get("accent_color")) or DEFAULT_ACCENT


def overlay_accent(options):
    if not options.get("enable_global_accent", True):
        return normalize_accent(options.get("accent_color")) or DEFAULT_ACCENT
    return accent_color()


def luminance(color):
    channels = QColor(color).getRgbF()[:3]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
    return sum(v * weight for v, weight in zip(linear, (.2126, .7152, .0722)))


def foreground(color):
    """Choose black or white using relative luminance and contrast ratio."""
    light = luminance(color)
    return "#000000" if (light + .05) / .05 >= 1.05 / (light + .05) else "#ffffff"


def readable_accent(color, background):
    """Keep accent text readable even for white or black accent choices."""
    base, target = QColor(color), QColor(foreground(background))
    back = luminance(background)
    for step in range(101):
        ratio = step / 100
        candidate = QColor(*(round(a + (b - a) * ratio)
                             for a, b in zip(base.getRgb()[:3], target.getRgb()[:3])))
        light = luminance(candidate)
        if (max(light, back) + .05) / (min(light, back) + .05) >= 4.5:
            return candidate.name()
    return target.name()


def accent_shade(original, accent):
    """Recolor the warm part of player-row gradients, preserving their fade."""
    color, chosen = QColor(original), QColor(accent)
    hue, saturation, value, alpha = color.getHsvF()
    # Neutral stops are the background, not part of the decorative highlight.
    if saturation < .35:
        return original
    shaded = QColor.fromHsvF(max(0, chosen.hueF()),
                            min(1, chosen.saturationF() * saturation),
                            chosen.valueF() * value, alpha)
    return shaded.name(QColor.HexArgb)
