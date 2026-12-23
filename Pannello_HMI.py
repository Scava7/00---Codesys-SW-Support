"""Piccolo programma a parte: chiede l'IP del pannello HMI e apre la WebVisu nel browser.

Build: venv\\Scripts\\pyinstaller.exe --noconfirm Pannello_HMI.spec
"""
import ctypes
import sys
import tkinter as tk
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from tkinter import ttk

from Modules.Pannello_Web.controllo import (
    INDIRIZZO_PREDEFINITO, PAGINA, PAGINA_PACKAGE_LOADER, ErrorePannello, apri_nel_browser, controlla_pannello,
    indirizzo_valido, url_pannello,
)

COLORE_ERRORE = "#a12922"
COLORE_GRIGIO = "#5f6368"


class FinestraPannello(ttk.Frame):
    def __init__(self, root):
        super().__init__(root, padding=(20, 16))
        self.root = root
        self.occupato = False
        self.indirizzo = tk.StringVar(self, INDIRIZZO_PREDEFINITO)

        ttk.Label(self, text="Indirizzo IP del pannello", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.campo = ttk.Entry(self, textvariable=self.indirizzo, font=("Segoe UI", 13), width=34)
        self.campo.pack(fill="x", pady=(8, 4))
        self.url = ttk.Label(self, foreground=COLORE_GRIGIO, justify="left")
        self.url.pack(anchor="w")
        self.messaggio = ttk.Label(self, justify="left")

        pulsanti = ttk.Frame(self)
        pulsanti.pack(side="bottom", fill="x", pady=(16, 0))
        self.apri_loader = ttk.Button(pulsanti, text="Apri Package Loader",
                                      command=lambda: self.avvia(PAGINA_PACKAGE_LOADER))
        self.apri_loader.pack(side="right")
        self.apri = ttk.Button(pulsanti, text="Apri pannello", command=self.avvia, default="active")
        self.apri.pack(side="right", padx=(0, 8))
        ttk.Button(pulsanti, text="Annulla", command=root.destroy).pack(side="right", padx=(0, 8))

        self.indirizzo.trace_add("write", self._indirizzo_cambiato)
        self._indirizzo_cambiato()
        root.bind("<Return>", lambda event: self.avvia())
        root.bind("<KP_Enter>", lambda event: self.avvia())
        root.bind("<Escape>", lambda event: root.destroy())
        self.campo.focus_set()
        self.campo.selection_range(0, "end")
        self.campo.icursor("end")

    def _indirizzo_cambiato(self, *_):
        indirizzo = self.indirizzo.get().strip()
        valido = indirizzo_valido(indirizzo)
        self.url.configure(text=f"Pannello: {url_pannello(indirizzo)}\n"
                                f"Package Loader: {url_pannello(indirizzo, PAGINA_PACKAGE_LOADER)}"
                           if valido else "Scrivi un indirizzo IP valido.\n")
        for pulsante in (self.apri, self.apri_loader):
            pulsante.state(["!disabled"] if valido else ["disabled"])
        self._mostra("")

    def _mostra(self, testo, colore=COLORE_GRIGIO):
        if testo:
            self.messaggio.configure(text=testo, foreground=colore, wraplength=self.campo.winfo_width())
            self.messaggio.pack(anchor="w", fill="x", pady=(12, 0))
        else:
            self.messaggio.pack_forget()

    def _imposta_occupato(self, occupato):
        self.occupato = occupato
        for controllo in (self.campo, self.apri, self.apri_loader):
            controllo.state(["disabled"] if occupato else ["!disabled"])

    def avvia(self, pagina=PAGINA):
        indirizzo = self.indirizzo.get().strip()
        if self.occupato or not indirizzo_valido(indirizzo):
            return
        risultati = Queue()

        def lavoro():
            try:
                risultati.put((controlla_pannello(indirizzo, pagina), None))
            except Exception as errore:  # noqa: BLE001 - qualsiasi errore va mostrato nella finestra
                risultati.put((None, errore))

        self._imposta_occupato(True)
        self._mostra("Controllo il collegamento…")
        Thread(target=lavoro, daemon=True).start()
        self.after(80, self._attendi, risultati)

    def _attendi(self, risultati):
        try:
            url, errore = risultati.get_nowait()
        except Empty:
            self.after(80, self._attendi, risultati)
            return
        if errore is None:
            try:
                apri_nel_browser(url)
            except ErrorePannello as errore_browser:
                errore = errore_browser
            else:
                self.root.destroy()
                return
        self._imposta_occupato(False)
        self._mostra(str(errore) or type(errore).__name__, COLORE_ERRORE)
        self.campo.focus_set()


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # testo nitido con lo zoom di Windows
    except (AttributeError, OSError):
        pass
    root = tk.Tk()
    root.withdraw()
    root.title("Pannello HMI")
    root.resizable(False, False)
    cartella = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    root.iconbitmap(cartella / "icona_pannello_hmi.ico")
    FinestraPannello(root).pack(fill="both", expand=True)
    root.update_idletasks()
    x = (root.winfo_screenwidth() - root.winfo_reqwidth()) // 2
    y = (root.winfo_screenheight() - root.winfo_reqheight()) // 3
    root.geometry(f"+{x}+{y}")
    root.deiconify()
    root.mainloop()


if __name__ == "__main__":
    main()
