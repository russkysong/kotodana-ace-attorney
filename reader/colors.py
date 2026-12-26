"""Page colours of the two series, and speaker colours that stay readable on them."""
from __future__ import annotations

import colorsys
from dataclasses import dataclass, fields

MIN_CONTRAST = 4.5
DARK_SHADOW = "rgb(0 0 0 / 55%)"
LIGHT_THEME = 'html[data-theme="light"]'
SYSTEM_LIGHT_THEME = 'html:not([data-theme="dark"])'
TESTIMONY = ".scene-panel:has(> .statement)"


@dataclass(frozen=True)
class Colors:
    paper: str
    surface: str
    ink: str
    muted: str
    line: str
    accent: str
    shadow: str = ""

    def css(self) -> str:
        return " ".join(f"--{item.name}: {value};" for item in fields(self) if (value := getattr(self, item.name)))


@dataclass(frozen=True)
class Series:
    dark: Colors
    light: Colors
    testimony_dark: Colors
    testimony_light: Colors


KENJI = Series(
    dark=Colors("#170d10", "#24161a", "#ecdfdc", "#a98f90", "#3a262b", "#e09a97", DARK_SHADOW),
    light=Colors("#f8f0ef", "#ffffff", "#2a1c1c", "#735a59", "#e4d0ce", "#7a2e2e", "rgb(70 20 20 / 14%)"),
    testimony_dark=Colors("#3a151d", "#4d1f29", "#fbeae6", "#d9b5b3", "#6b3540", "#f0bd74"),
    testimony_light=Colors("#7a2e2e", "#8b3d3b", "#fff4ef", "#f0d2cb", "#a45f5b", "#ffd9a0"),
)
SAIBAN = Series(
    dark=Colors("#0b1220", "#142036", "#dee6f3", "#8c9cb8", "#24334f", "#8db4ff", DARK_SHADOW),
    light=Colors("#eef4fd", "#ffffff", "#17233a", "#52627d", "#cfdcef", "#0550ae", "rgb(10 40 90 / 14%)"),
    testimony_dark=Colors("#11285e", "#1a3777", "#eef4ff", "#b3c5ea", "#345196", "#ffc2a8"),
    testimony_light=Colors("#0550ae", "#1a60b6", "#ffffff", "#dbe7ff", "#4a83c9", "#ffe08a"),
)


def page_css(series: Series) -> str:
    """Night colours by default, day colours when the reader or the system asks for light."""
    dark, light = f"color-scheme: dark; {series.dark.css()}", f"color-scheme: light; {series.light.css()}"
    return _themed(":root", dark, light)


def speaker_css(series: Series, colors: dict[str, str]) -> str:
    def names_on(background: str) -> str:
        return " ".join(f"--name-{author}: {readable(color, background)};" for author, color in colors.items())

    rules = [
        _themed(":root", names_on(series.dark.surface), names_on(series.light.surface)),
        _themed(
            TESTIMONY,
            f"{series.testimony_dark.css()} {names_on(series.testimony_dark.surface)}",
            f"{series.testimony_light.css()} {names_on(series.testimony_light.surface)}",
        ),
    ]
    rules += [f'.vn-line[data-author="{author}"] .speaker-name {{ color: var(--name-{author}); }}' for author in colors]
    return "\n".join(rules)


def _themed(selector: str, dark: str, light: str) -> str:
    def under(theme: str) -> str:
        return theme if selector == ":root" else f"{theme} {selector}"

    return (
        f"{selector} {{ {dark} }}\n"
        f"{under(LIGHT_THEME)} {{ {light} }}\n"
        f"@media (prefers-color-scheme: light) {{ {under(SYSTEM_LIGHT_THEME)} {{ {light} }} }}"
    )


def _rgb(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def _luminance(color: str) -> float:
    def linear(value: int) -> float:
        share = value / 255
        return share / 12.92 if share <= 0.04045 else ((share + 0.055) / 1.055) ** 2.4

    red, green, blue = map(linear, _rgb(color))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first: str, second: str) -> float:
    darker, lighter = sorted((_luminance(first), _luminance(second)))
    return (lighter + 0.05) / (darker + 0.05)


def readable(color: str, background: str) -> str:
    """The speaker's colour, made lighter on dark cards or darker on light ones until its name can be read."""
    hue, light, saturation = colorsys.rgb_to_hls(*(value / 255 for value in _rgb(color)))
    step = 0.01 if _luminance(background) < 0.5 else -0.01
    for number in range(101):
        if contrast(color, background) >= MIN_CONTRAST:
            break
        level = min(1.0, max(0.0, light + (number + 1) * step))
        color = "#" + "".join(f"{round(value * 255):02x}" for value in colorsys.hls_to_rgb(hue, level, saturation))
    return color
