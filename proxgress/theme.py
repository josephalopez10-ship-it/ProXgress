"""Colours and themes for the ProXgress GUI, taken from the ProXecurity Solutions logo.

    BRAND_RED   the red X             -> the main action on each screen, the selected tab
    CHARCOAL    the grey X, "SOLUTIONS" -> secondary buttons, icons
    INK         "PRO" / "ECURITY"      -> text in light mode, the background in dark mode
    PAPER       the page               -> the background in light mode, text in dark mode

Progress has its OWN colours, so red never means both "our brand" and "problem":
    DONE (green), IN_PROGRESS (amber), NOT_STARTED (grey), CONSTRAINED (purple, 2026-12-13)

HOW FLET THEMES WORK
    A Theme tells every control which colours to use. You don't colour each button yourself:
        page.theme = light_theme()          # used when page.theme_mode is LIGHT
        page.dark_theme = dark_theme()      # used when page.theme_mode is DARK
    Flipping page.theme_mode (then page.update()) re-colours the whole app at once.
    Material 3 builds a full palette (hover shades, borders, containers...) from the few
    colours given here.
"""

import flet as ft

BRAND_RED = "#C8202F"
BRAND_RED_BRIGHT = "#E5484D"   # the same red, lifted so it stays readable on a dark background
CHARCOAL = "#4B4F54"
CHARCOAL_LIGHT = "#A9AEB4"     # charcoal for dark mode
INK = "#121315"
PAPER = "#F5F6F7"

DONE = "#2E9E5B"
IN_PROGRESS = "#E0A100"
NOT_STARTED = "#8A9096"
CONSTRAINED = "#8E5BD0"        # blocked: stands out without looking like the brand red

# (2026-12-13) The colour of each stage, wherever a stage is drawn. One dict, used by the
# rows, the panel and the dashboard bars, so a stage is the same colour everywhere.
STAGE_COLORS = {"Not started": NOT_STARTED, "In progress": IN_PROGRESS,
                "Constrained": CONSTRAINED, "Complete": DONE}


def light_theme():
    return ft.Theme(
        color_scheme_seed=BRAND_RED,
        color_scheme=ft.ColorScheme(primary=BRAND_RED, secondary=CHARCOAL, surface=PAPER, on_surface=INK),
        use_material3=True,
    )


def dark_theme():
    return ft.Theme(
        color_scheme_seed=BRAND_RED,
        color_scheme=ft.ColorScheme(primary=BRAND_RED_BRIGHT, secondary=CHARCOAL_LIGHT,
                                    surface=INK, on_surface=PAPER),
        use_material3=True,
    )


def status_color(percent):
    """The progress colour for a percent: 100 -> DONE, 0 -> NOT_STARTED, anything else IN_PROGRESS."""
    if percent >= 100:
        return DONE
    if percent <= 0:
        return NOT_STARTED
    return IN_PROGRESS


def logo(size=22):
    """The app name as text, styled like the logo: Pro + a red X + gress."""
    return ft.Text(
        spans=[
            ft.TextSpan("Pro"),
            ft.TextSpan("X", style=ft.TextStyle(color=BRAND_RED, weight=ft.FontWeight.W_900)),
            ft.TextSpan("gress"),
        ],
        size=size,
        weight=ft.FontWeight.BOLD,
    )
