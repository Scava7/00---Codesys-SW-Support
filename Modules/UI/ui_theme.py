from PIL import Image, ImageDraw, ImageTk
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
        ("Browse.TButton", tint, tint, accent, accent, COLORE_TESTO, "#ffffff"),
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
    style.configure("Browse.TButton", font=FONT_PULSANTE, padding=(4, 4))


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
    _configure_sidebar(style, secondary_color, accent, nav_hover)
    _configure_checkbutton(root, style)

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


def _configure_sidebar(style, secondary_color, accent, nav_hover):
    """Stili della barra laterale: usa il colore secondario (lo stesso dell'intestazione della vecchia home)."""
    ink = testo_leggibile(secondary_color, COLORE_TESTO_TESTATA)
    muted = testo_leggibile(secondary_color, COLORE_SECONDARIO)
    disabled = _mix(ink, secondary_color, 0.55)  # voce non disponibile: volutamente sbiadita
    status = testo_leggibile(secondary_color, COLORE_ACCENTO)
    style.configure("Sidebar.TFrame", background=secondary_color)
    style.configure("SidebarLogo.TLabel", background=secondary_color)
    style.configure("SidebarTitle.TLabel", background=secondary_color, foreground=ink, font=("Segoe UI", 14, "bold"))
    style.configure("SidebarGroup.TLabel", background=secondary_color, foreground=ink, font=("Segoe UI", 9, "bold"))
    style.configure("SidebarMuted.TLabel", background=secondary_color, foreground=muted, font=FONT_PICCOLO)
    style.configure("SidebarStatus.TLabel", background=secondary_color, foreground=status, font=FONT_PICCOLO)
    style.configure("SidebarStatusSelected.TLabel", background=accent, foreground="#ffffff", font=FONT_PICCOLO)
    style.configure("SidebarRow.TFrame", background=secondary_color)
    style.configure("SidebarRowSelected.TFrame", background=accent)
    for name, fill, text, font in (("SidebarItem.TButton", secondary_color, ink, FONT),
                                   ("SidebarSelected.TButton", accent, "#ffffff", ("Segoe UI", 10, "bold"))):
        selected = fill == accent
        hover = fill if selected else nav_hover
        focus = "#ffffff" if selected else accent
        style.configure(name, anchor="w", padding=(10, 4), background=fill, foreground=text, font=font,
                        borderwidth=1, relief="flat", bordercolor=fill, lightcolor=fill, darkcolor=fill)
        style.map(name, background=[("disabled", fill), ("pressed", hover), ("active", hover)],
                  foreground=[("disabled", "#ffffff" if selected else disabled), ("active", text)],
                  bordercolor=[("focus", focus)], lightcolor=[("focus", focus)], darkcolor=[("focus", focus)])


DIMENSIONE_SPUNTA = 22


def _immagine_spunta(root, checked, enabled=True):
    """Quadrato arrotondato con la V di spunta (stesso disegno della tabella di Importa parametri, più grande)."""
    size, scale = DIMENSIONE_SPUNTA, 4
    fill = "#107347" if enabled else "#9aa59e"
    outline = fill if checked else ("#4f5f57" if enabled else "#9aa59e")
    image = Image.new("RGBA", (size * scale, size * scale))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((4, 4, size * scale - 5, size * scale - 5), radius=16, width=6,
                           fill=fill if checked else "#ffffff", outline=outline)
    if checked:
        draw.line(((20, 46), (36, 62), (68, 28)), fill="#ffffff", width=10, joint="curve")
    casella = image.resize((size, size), Image.Resampling.LANCZOS)
    con_margine = Image.new("RGBA", (size + 8, size))  # 8 px trasparenti tra casella e testo
    con_margine.paste(casella, (0, 0))
    return ImageTk.PhotoImage(con_margine, master=root)


def _configure_checkbutton(root, style):
    """Caselle di spunta più grandi con la V al posto della X del tema clam (per tutte le pagine)."""
    if "Spunta.indicator" not in style.element_names():
        images = {(checked, enabled): _immagine_spunta(root, checked, enabled)
                  for checked in (False, True) for enabled in (False, True)}
        root._immagini_spunta = images  # riferimento: senza, Tk perde le immagini
        style.element_create("Spunta.indicator", "image", images[(False, True)],
                             ("disabled", "selected", images[(True, False)]),
                             ("disabled", images[(False, False)]),
                             ("selected", images[(True, True)]),
                             sticky="")
        style.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
            ("Spunta.indicator", {"side": "left", "sticky": ""}),
            ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [
                ("Checkbutton.label", {"sticky": "nswe"})]})]})])
    style.configure("TCheckbutton", padding=(0, 3))
