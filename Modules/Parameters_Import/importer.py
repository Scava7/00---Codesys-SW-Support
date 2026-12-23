from functools import partial
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from tkinter import filedialog, ttk

from Modules.UI.buttons_home import crea_button_generico

from .db_access import PARAMETER_TABLES, ParameterDifference, leggi_valori_db, same_value, scrivi_valori
from .gui import ParameterResults
from .opcua_import import IP_ADDRESS, apply_opcua_changes, compare_opcua_parameters
from .parser import parse_txtrecipe, tag_name


def confronta_ricetta(db_path, recipe_path):
    """Verifica ogni tag del DB nel file .txtrecipe.

    Ritorna (differenze, tag non trovate o non valide, numero di tag confrontate).
    """
    recipe = parse_txtrecipe(recipe_path)
    parameters = leggi_valori_db(db_path)
    differences, missing = [], list(recipe.invalid)
    compared = 0
    by_index = {"PAR_BOOL": recipe.par_bool, "PAR_INT": recipe.par_int}

    for table in PARAMETER_TABLES:
        for index, stored, description, unit, variable in parameters[table]:
            variable = variable or ""
            label = f"{table}[{index}]" + (f" · {variable}" if variable.strip() else "")
            if table in by_index:
                if index not in by_index[table]:
                    missing.append(f"{label} · non trovata nel file")
                    continue
                value = by_index[table][index]
            else:
                name = tag_name(variable)
                if not name:
                    missing.append(f"{label} · global_variable mancante nel database")
                    continue
                if name.lower() not in recipe.tags:
                    missing.append(f"{label} · tag «{name}» non trovata nel file")
                    continue
                value = recipe.tags[name.lower()][1]
            compared += 1
            if not same_value(table, stored, value):
                differences.append(ParameterDifference(table, index, description or "", unit or "",
                                                       stored, value, variable))

    for table, values in by_index.items():
        known = {row[0] for row in parameters[table]}
        missing.extend(f"{table}[{index}] · presente nel file ma non nel database"
                       for index in sorted(values) if index not in known)
    return differences, missing, compared


class ParameterImportView(ttk.Frame):
    def __init__(self, parent, db_path, close=None):
        super().__init__(parent, padding=(26, 20))
        self.db_path = db_path
        self.poll_id = None

        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 13))
        if close is not None:  # nella finestra con barra laterale non serve tornare a un menu
            ttk.Button(header, text="← Menu principale", style="Navigation.TButton", command=close).pack(anchor="w", pady=(0, 14))
        ttk.Label(header, text="Importa parametri", style="PageTitle.TLabel").pack(anchor="w")
        ttk.Label(header, text=f"Database: {Path(db_path).name}", style="Muted.TLabel").pack(anchor="w", pady=(3, 0))
        ttk.Label(header, text="Confronta i parametri del database con una ricetta dell'HMI o con i valori letti "
                  "dalla macchina via OPC UA, poi importa nel database le differenze scelte.",
                  wraplength=700, justify="left").pack(anchor="w", pady=(8, 0))
        ttk.Separator(self).pack(fill="x", pady=(0, 15))
        self.notice = ttk.Label(self, wraplength=440)
        self.content = ttk.Frame(self)
        self.content.pack(fill="both", expand=True)
        self.bind("<Configure>", lambda event: self.notice.configure(wraplength=max(140, event.width - 30)))
        self.show_sources()

    def _cancel_poll(self):
        if self.poll_id is not None:
            self.after_cancel(self.poll_id)
            self.poll_id = None

    def destroy(self):
        self._cancel_poll()
        super().destroy()

    def _show_notice(self, text="", *, error=False):
        if text:
            self.notice.configure(text=text, style="Error.TLabel" if error else "Success.TLabel")
            self.notice.pack(fill="x", pady=(0, 8), before=self.content)
        else:
            self.notice.pack_forget()

    def _clear_content(self):
        self._cancel_poll()
        for child in self.content.winfo_children():
            child.destroy()
        self._show_notice()

    def show_sources(self):
        self._clear_content()
        ttk.Label(self.content, text="Sorgente dei parametri", style="Section.TLabel").pack(anchor="w", pady=(0, 9))
        choices = ttk.Frame(self.content)
        choices.pack(fill="x")
        choices.columnconfigure((0, 1), weight=1, uniform="source")
        recipe = ttk.Frame(choices)
        machine = ttk.Frame(choices)
        recipe.grid(row=0, column=0, sticky="new", padx=(0, 7))
        machine.grid(row=0, column=1, sticky="new", padx=(7, 0))
        crea_button_generico("Da file .txtrecipe", self.import_recipe, recipe,
                             description="Apri una ricetta esportata dall’HMI.")
        crea_button_generico("Da macchina via OPC UA", self.import_opcua, machine,
                             description=f"Leggi i valori da {IP_ADDRESS}.")

    def import_recipe(self):
        path = filedialog.askopenfilename(parent=self.winfo_toplevel(),
                                          filetypes=[("Parameters Recipe", "*.txtrecipe")], title="Seleziona file")
        if not path:
            return
        try:
            differences, missing, compared = confronta_ricetta(self.db_path, path)
        except Exception as error:
            self._show_notice(f"Errore durante l'importazione: {error}", error=True)
            return
        self.show_comparison(differences, scrivi_valori, source_label="Valore File",
                             unread=missing, compared=compared)

    def import_opcua(self):
        self._clear_content()
        ttk.Label(self.content, text=f"Verifica rete e lettura dei parametri da {IP_ADDRESS}…").pack(anchor="w", pady=(4, 10))
        bar = ttk.Progressbar(self.content, mode="indeterminate")
        bar.pack(fill="x")
        bar.start()
        results = Queue()

        def read():
            try:
                results.put((compare_opcua_parameters(self.db_path), None))
            except Exception as error:
                results.put((None, str(error)))

        def display_result():
            self.poll_id = None
            try:
                comparison, error = results.get_nowait()
            except Empty:
                self.poll_id = self.after(100, display_result)
                return
            if error is not None:
                self.show_sources()
                self._show_notice(error, error=True)
                return
            apply_changes = partial(apply_opcua_changes, originals=comparison.originals)
            self.show_comparison(comparison.differences, apply_changes, source_label="Valore OPC UA",
                                 unread=comparison.unread, compared=comparison.compared)

        Thread(target=read, daemon=True).start()
        self.poll_id = self.after(100, display_result)

    def show_comparison(self, differences, write, **options):
        """Mostra la tabella delle differenze dentro la pagina (prima era una finestra separata)."""
        self._clear_content()
        ttk.Button(self.content, text="← Scegli un'altra sorgente", style="Navigation.TButton",
                   command=self.show_sources).pack(anchor="w", pady=(0, 8))
        if not differences:
            ParameterResults(self.content, differences, None, **options).pack(fill="both", expand=True)
            return

        def apply(changes):
            try:
                write(self.db_path, changes)
            except Exception as error:
                self._show_notice(f"Errore aggiornamento database: {error}", error=True)
                return
            self.show_sources()
            self._show_notice(f"Parametri importati nel database: {len(changes)}.")

        ParameterResults(self.content, differences, apply, **options).pack(fill="both", expand=True)
