from tkinter import ttk

from PIL import Image, ImageDraw, ImageTk

from Modules.constants import (
    COLORE_ACCENTO, COLORE_ACCENTO_CHIARO, COLORE_ACCENTO_PREMUTO, COLORE_BG,
    COLORE_BORDO, COLORE_BORDO_NAVIGAZIONE, COLORE_BORDO_NON_PREMIBILE, COLORE_NAVIGAZIONE_CHIARO,
    COLORE_PULSANTE_NON_PREMIBILE, COLORE_SECONDARIO, COLORE_SUPERFICIE, COLORE_TESTO,
    COLORE_TESTO_NON_PREMIBILE, COLORE_TESTO_TESTATA,
    FONT, FONT_PICCOLO, FONT_PULSANTE, FONT_SEZIONE, FONT_TITOLO,
)


def _button_image(root, fill, border, thickness):
    side, scale = 32, 3
    image = Image.new("RGBA", (side * scale, side * scale))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, side * scale - 1, side * scale - 1), radius=11 * scale,
                           fill=fill, outline=border, width=thickness * scale)
    return ImageTk.PhotoImage(image.resize((side, side), Image.Resampling.LANCZOS), master=root)


def _rounded_buttons(root, style):
    definitions = (
        ("TButton", COLORE_SUPERFICIE, COLORE_BORDO, COLORE_ACCENTO_CHIARO, COLORE_ACCENTO, COLORE_TESTO),
        ("Primary.TButton", COLORE_ACCENTO, COLORE_ACCENTO, COLORE_ACCENTO_PREMUTO, COLORE_ACCENTO_PREMUTO, "white"),
        ("Navigation.TButton", COLORE_SUPERFICIE, COLORE_BORDO_NAVIGAZIONE, COLORE_NAVIGAZIONE_CHIARO,
         COLORE_BORDO_NAVIGAZIONE, COLORE_TESTO_TESTATA),
    )
    images = []
    disabled = _button_image(root, COLORE_PULSANTE_NON_PREMIBILE, COLORE_BORDO_NON_PREMIBILE, 1)
    images.append(disabled)
    for name, normal_fill, normal_border, hover_fill, hover_border, text in definitions:
        normal = _button_image(root, normal_fill, normal_border, 1)
        hovered = _button_image(root, hover_fill, hover_border, 2)
        focused = _button_image(root, normal_fill, hover_border, 2)
        images.extend((normal, hovered, focused))
        element = name + ".rounded"
        style.element_create(element, "image", normal, ("disabled", disabled), ("pressed", hovered),
                             ("active", hovered), ("focus", focused), border=12, padding=0, sticky="nsew")
        style.layout(name, [(element, {"sticky": "nsew", "children": [
            ("Button.padding", {"sticky": "nsew", "children": [("Button.label", {"sticky": "nsew"})]}),
        ]})])
        style.configure(name, padding=(14, 7), background=COLORE_BG, foreground=text)
        style.map(name, foreground=[("disabled", COLORE_TESTO_NON_PREMIBILE)])
    style.configure("Primary.TButton", font=FONT_PULSANTE)
    style.configure("Surface.Primary.TButton", background=COLORE_SUPERFICIE)
    root.rounded_button_images = images


def configura_tema(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=FONT, background=COLORE_BG, foreground=COLORE_TESTO)
    style.configure("TFrame", background=COLORE_BG)
    style.configure("Surface.TFrame", background=COLORE_SUPERFICIE)
    style.configure("TLabel", background=COLORE_BG, foreground=COLORE_TESTO)
    style.configure("PageTitle.TLabel", font=FONT_TITOLO)
    style.configure("Section.TLabel", font=FONT_SEZIONE)
    style.configure("Muted.TLabel", font=FONT_PICCOLO, foreground=COLORE_SECONDARIO)
    style.configure("Surface.TLabel", background=COLORE_SUPERFICIE)
    style.configure("Summary.TLabel", background=COLORE_ACCENTO_CHIARO,
                    foreground=COLORE_TESTO, font=FONT_PULSANTE, padding=(10, 5))

    _rounded_buttons(root, style)

    style.configure("TEntry", padding=(9, 6), fieldbackground=COLORE_SUPERFICIE, bordercolor=COLORE_BORDO,
                    lightcolor=COLORE_SUPERFICIE, darkcolor=COLORE_SUPERFICIE,
                    insertcolor=COLORE_TESTO, selectbackground=COLORE_ACCENTO_CHIARO, selectforeground=COLORE_TESTO)
    style.map("TEntry", bordercolor=[("focus", COLORE_ACCENTO)],
              fieldbackground=[("readonly", "#ebf3ed")])
    style.configure("Treeview", rowheight=29, background=COLORE_SUPERFICIE, fieldbackground=COLORE_SUPERFICIE,
                    foreground=COLORE_TESTO, bordercolor=COLORE_BORDO)
    style.map("Treeview", background=[("selected", "#bce3c6")], foreground=[("selected", COLORE_TESTO)])
    style.configure("Treeview.Heading", background="#c5deca", foreground=COLORE_TESTO,
                    relief="flat", padding=(6, 7), font=("Segoe UI", 9, "bold"))
    style.map("Treeview.Heading", background=[("active", "#afd1b7")])
    for kind in ("Horizontal", "Vertical"):
        style.configure(f"{kind}.TScrollbar", background="#9fb9a6", troughcolor=COLORE_BG,
                        bordercolor=COLORE_BG, arrowcolor=COLORE_SECONDARIO, arrowsize=13)
    style.configure("Horizontal.TProgressbar", background=COLORE_ACCENTO, troughcolor=COLORE_ACCENTO_CHIARO,
                    lightcolor=COLORE_ACCENTO, darkcolor=COLORE_ACCENTO, bordercolor=COLORE_BG)
