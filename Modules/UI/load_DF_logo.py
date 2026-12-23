from PIL import Image, ImageFilter, ImageTk
import tkinter as tk

import os
import sys

def carica_logo(larghezza=220, altezza=50, sfondo="#f0f4f8"):
    percorso_logo = resource_path("logo_dragflow.png")  # resa ad alta risoluzione di logo_dragflow.svg

    try:
        img = Image.open(percorso_logo)
        img = img.resize((larghezza, altezza), Image.Resampling.LANCZOS)
        logo = ImageTk.PhotoImage(img)

        def crea_label(parent):
            label = tk.Label(parent, image=logo, bg=sfondo, name="logo")
            label.image = logo  # evita che venga garbage collectato
            return label

        return crea_label
    except Exception as e:
        print(f"[ERRORE] Impossibile caricare il logo: {e}")

        def crea_label_placeholder(parent):
            return tk.Label(parent, text="[Logo mancante]", bg=sfondo, fg="red")

        return crea_label_placeholder



def resource_path(relative_path):
    """Ottiene il path assoluto, anche in eseguibile compilato."""
    if getattr(sys, 'frozen', False):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.dirname(__file__), relative_path)


BLU_DRAGFLOW = "#0065a7"


def _luminanza(colore):
    canali = (int(colore[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lineari = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canali]
    return 0.2126 * lineari[0] + 0.7152 * lineari[1] + 0.0722 * lineari[2]


def _contrasto(a, b):
    chiaro, scuro = sorted((_luminanza(a), _luminanza(b)), reverse=True)
    return (chiaro + 0.05) / (scuro + 0.05)


def colore_logo(sfondo):
    """Blu Dragflow se si legge sullo sfondo, altrimenti bianco o blu notte (il più leggibile)."""
    if _contrasto(BLU_DRAGFLOW, sfondo) >= 3:
        return BLU_DRAGFLOW
    return max(("#ffffff", "#0b2a44"), key=lambda colore: _contrasto(colore, sfondo))


def colore_bordo(colore):
    """Bordo a contrasto: bianco attorno a un logo scuro, blu notte attorno a un logo chiaro."""
    return max(("#ffffff", "#0b2a44"), key=lambda bordo: _contrasto(bordo, colore))


def immagine_logo(colore, larghezza=236, master=None, bordo=2):
    """Logo (sagoma di logo_dragflow.png) ricolorato, con un bordo a contrasto e lo sfondo trasparente.

    ``bordo`` è lo spessore del contorno in pixel (0 = nessun contorno).
    """
    try:
        sagoma = Image.open(resource_path("logo_dragflow.png")).getchannel("A")
    except Exception as e:
        print(f"[ERRORE] Impossibile caricare il logo: {e}")
        return None
    # Lavora al doppio della misura finale: il contorno viene più morbido dopo il rimpicciolimento.
    doppia = (2 * larghezza, round(2 * sagoma.height * larghezza / sagoma.width))
    margine = 2 * bordo
    sagoma = sagoma.resize(doppia, Image.Resampling.LANCZOS)
    piena = Image.new("L", (doppia[0] + 2 * margine, doppia[1] + 2 * margine), 0)
    piena.paste(sagoma, (margine, margine))
    logo = Image.new("RGBA", piena.size, (0, 0, 0, 0))
    if bordo:
        contorno = piena.filter(ImageFilter.MaxFilter(2 * margine + 1))
        logo.paste(colore_bordo(colore), (0, 0), contorno)
    logo.paste(colore, (0, 0), piena)
    logo = logo.resize((piena.width // 2, piena.height // 2), Image.Resampling.LANCZOS)
    return ImageTk.PhotoImage(logo, master=master)
