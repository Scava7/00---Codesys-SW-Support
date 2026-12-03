from tkinter import filedialog, messagebox

from Modules.DB_Excel.sqlite_workbook import export_workbook


def scegli_salvataggio(titolo, tipo_file):
    return filedialog.asksaveasfilename(title=titolo, defaultextension=tipo_file[1], filetypes=[tipo_file])


def esporta_sqlite_in_excel(db_path):
    xlsx_path = scegli_salvataggio("Salva il file Excel", ("Excel Workbook", ".xlsx"))
    if not xlsx_path:
        return

    try:
        export_workbook(db_path, xlsx_path)
    except Exception as error:
        messagebox.showerror("Errore esportazione", str(error))
        return

    messagebox.showinfo("Completato", f"Esportazione completata in:\n{xlsx_path}")
