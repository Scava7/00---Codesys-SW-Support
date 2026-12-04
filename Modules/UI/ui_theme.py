from tkinter import ttk

from Modules.UI.constants import (
    COLORE_ACCENTO, COLORE_ACCENTO_CHIARO, COLORE_ACCENTO_PREMUTO, COLORE_BG,
    COLORE_BORDO, COLORE_BORDO_NAVIGAZIONE, COLORE_BORDO_NON_PREMIBILE, COLORE_NAVIGAZIONE_CHIARO,
    COLORE_PULSANTE_NON_PREMIBILE, COLORE_SECONDARIO, COLORE_SUPERFICIE, COLORE_TESTATA, COLORE_TESTO,
    COLORE_TESTO_NON_PREMIBILE, COLORE_TESTO_TESTATA,
    FONT, FONT_PICCOLO, FONT_PULSANTE, FONT_SEZIONE, FONT_TITOLO,
)


def _rgb(color):
    return tuple(bytes.fromhex(color[1:]))


def _mix(color, other, amount):
    channels = (round(value + (target - value) * amount) for value, target in zip(_rgb(color), _rgb(other)))
    return "#" + bytes(channels).hex()


def _luminance(color):
    channels = (value / 255 for value in _rgb(color))
    linear = (value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in channels)
    return sum(weight * value for weight, value in zip((0.2126, 0.7152, 0.0722), linear))


def testo_leggibile(background, preferred=COLORE_TESTO):
    luminance = _luminance(background)
    darker, lighter = sorted((luminance, _luminance(preferred)))
    if (lighter + 0.05) / (darker + 0.05) >= 4.5:
        return preferred
    return "#ffffff" if luminance < 0.179 else "#000000"


def _configure_buttons(style, background, muted, accent, pressed, tint, border, nav_border, nav_hover):
    definitions = (
        ("TButton", COLORE_SUPERFICIE, border, tint, accent, COLORE_TESTO, COLORE_TESTO),
        ("Primary.TButton", accent, accent, pressed, pressed, "#ffffff", "#ffffff"),
        ("Navigation.TButton", COLORE_SUPERFICIE, nav_border, nav_hover, nav_border,
         COLORE_TESTO_TESTATA, COLORE_TESTO_TESTATA),
        ("Appearance.TButton", background, background, tint, accent, muted, COLORE_TESTO),
    )
    for name, normal_fill, normal_border, hover_fill, hover_border, text, hover_text in definitions:
        style.configure(name, padding=(14, 7), background=normal_fill, foreground=text,
                        borderwidth=1, relief="flat", bordercolor=normal_border,
                        lightcolor=normal_border, darkcolor=normal_border)
        fills = [("disabled", COLORE_PULSANTE_NON_PREMIBILE), ("pressed", hover_fill), ("active", hover_fill)]
        focus_border = muted if name == "Appearance.TButton" else hover_border
        borders = [("disabled", COLORE_BORDO_NON_PREMIBILE), ("pressed", hover_border),
                   ("active", hover_border), ("focus", focus_border)]
        style.map(name, foreground=[("disabled", COLORE_TESTO_NON_PREMIBILE), ("pressed", hover_text),
                                    ("active", hover_text)], background=fills,
                  bordercolor=borders, lightcolor=borders, darkcolor=borders)
    style.configure("Primary.TButton", font=FONT_PULSANTE)
    style.configure("Appearance.TButton", font=FONT_PICCOLO, padding=(8, 4))


def configura_tema(root, main_color=COLORE_BG, secondary_color=COLORE_TESTATA):
    default_main = main_color == COLORE_BG
    default_secondary = secondary_color == COLORE_TESTATA
    ink = testo_leggibile(main_color)
    muted = testo_leggibile(main_color, COLORE_SECONDARIO)
    accent = COLORE_ACCENTO if default_main else _mix(main_color, "#363636", 0.78)
    pressed = COLORE_ACCENTO_PREMUTO if default_main else _mix(main_color, "#0b0b0b", 0.88)
    tint = COLORE_ACCENTO_CHIARO if default_main else _mix(main_color, "#ffffff", 0.76)
    border = COLORE_BORDO if default_main else _mix(main_color, "#686868", 0.74)
    nav_border = COLORE_BORDO_NAVIGAZIONE if default_secondary else _mix(secondary_color, "#686868", 0.74)
    nav_hover = COLORE_NAVIGAZIONE_CHIARO if default_secondary else _mix(secondary_color, "#ffffff", 0.72)
    readonly = "#ebf3ed" if default_main else _mix(main_color, "#ffffff", 0.90)
    selection = "#bce3c6" if default_main else _mix(main_color, "#ffffff", 0.65)
    heading = "#c5deca" if default_main else tint
    heading_hover = "#afd1b7" if default_main else selection
    stripe = "#edf6ef" if default_main else readonly
    scrollbar = "#9fb9a6" if default_main else _mix(main_color, "#9d9d9d", 0.74)

    root.configure(background=main_color)
    style = ttk.Style(root)
    if style.theme_use() != "clam":
        style.theme_use("clam")
    style.configure(".", font=FONT, background=main_color, foreground=ink)
    style.configure("TFrame", background=main_color)
    style.configure("Header.TFrame", background=secondary_color)
    style.configure("DatabaseBorder.TFrame", background=border)
    style.configure("Surface.TFrame", background=COLORE_SUPERFICIE)
    style.configure("TLabel", background=main_color, foreground=ink)
    style.configure("Header.TLabel", background=secondary_color,
                    foreground=testo_leggibile(secondary_color, COLORE_TESTO_TESTATA), font=FONT_TITOLO)
    style.configure("PageTitle.TLabel", font=FONT_TITOLO)
    style.configure("Section.TLabel", font=FONT_SEZIONE)
    style.configure("Muted.TLabel", font=FONT_PICCOLO, foreground=muted)
    style.configure("Surface.TLabel", background=COLORE_SUPERFICIE, foreground=COLORE_TESTO)
    style.configure("DatabaseStatus.TLabel", font=FONT_PICCOLO, padding=(8, 3), foreground=muted)
    style.configure("DatabaseSelected.TLabel", font=FONT_PICCOLO, padding=(8, 3),
                    background=tint, foreground=COLORE_TESTO)
    style.configure("DatabaseWarning.TLabel", font=FONT_PICCOLO, padding=(8, 3),
                    background="#ffe4aa", foreground="#5b350b")
    style.configure("Summary.TLabel", background=tint,
                    foreground=COLORE_TESTO, font=FONT_PULSANTE, padding=(10, 5))
    style.configure("Error.TLabel", foreground=testo_leggibile(main_color, "#a12922"))
    style.configure("Success.TLabel", foreground=testo_leggibile(main_color, "#17613e"))

    _configure_buttons(style, main_color, muted, accent, pressed, tint, border, nav_border, nav_hover)

    style.configure("TEntry", padding=(9, 6), fieldbackground=COLORE_SUPERFICIE, bordercolor=border,
                    foreground=COLORE_TESTO,
                    lightcolor=COLORE_SUPERFICIE, darkcolor=COLORE_SUPERFICIE,
                    insertcolor=COLORE_TESTO, selectbackground=tint, selectforeground=COLORE_TESTO)
    style.map("TEntry", bordercolor=[("focus", accent)], fieldbackground=[("readonly", readonly)])
    style.configure("Treeview", rowheight=29, background=COLORE_SUPERFICIE, fieldbackground=COLORE_SUPERFICIE,
                    foreground=COLORE_TESTO, bordercolor=border, stripebackground=stripe)
    style.map("Treeview", background=[("selected", selection)], foreground=[("selected", COLORE_TESTO)])
    style.configure("Treeview.Heading", background=heading, foreground=COLORE_TESTO,
                    relief="flat", padding=(6, 7), font=("Segoe UI", 9, "bold"))
    style.map("Treeview.Heading", background=[("active", heading_hover)])
    for kind in ("Horizontal", "Vertical"):
        style.configure(f"{kind}.TScrollbar", background=scrollbar, troughcolor=main_color,
                        bordercolor=main_color, arrowcolor=testo_leggibile(scrollbar, COLORE_SECONDARIO), arrowsize=13)
    style.configure("Horizontal.TProgressbar", background=accent, troughcolor=tint,
                    lightcolor=accent, darkcolor=accent, bordercolor=main_color)
