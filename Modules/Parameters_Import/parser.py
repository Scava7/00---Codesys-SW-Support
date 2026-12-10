# parser.py
import re
from dataclasses import dataclass, field

# Esempi di righe valide:
#   _101_From_PLC_to_HMI_Parameters.PAR_BOOL[0]:=FALSE
#   _101_From_PLC_to_HMI_Parameters.PAR_INT[12]:=-350
#   _101_From_PLC_to_HMI_Parameters.Customer_Name:='Cliente'
LINE_RE = re.compile(r"^(?P<path>[^:=]+?)\s*:=\s*(?P<value>.*?)\s*;?\s*$")
ARRAY_RE = re.compile(r"(?:^|\.)(?P<table>PAR_BOOL|PAR_INT)\[\s*(?P<index>\d+)\s*\]$", re.IGNORECASE)


@dataclass
class RecipeValues:
    par_bool: dict = field(default_factory=dict)   # {n: "TRUE"/"FALSE"}
    par_int: dict = field(default_factory=dict)    # {n: int}
    tags: dict = field(default_factory=dict)       # {nome tag in minuscolo: (nome, valore testo)}
    invalid: list = field(default_factory=list)    # righe con valore non interpretabile


def tag_name(variable):
    """Ultimo segmento del nome (dopo l'ultimo punto), es. 'GVL.Customer_Name' -> 'Customer_Name'."""
    return str(variable or "").strip().rsplit(".", 1)[-1].strip()


def _unquote(value):
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        return value[1:-1]
    return value


def parse_txtrecipe(path):
    values = RecipeValues()
    with open(path, "r", encoding="utf-8-sig") as f:
        for number, raw in enumerate(f, start=1):
            line = raw.strip()
            match = LINE_RE.match(line) if line else None
            if not match:
                continue
            target, value = match.group("path").strip(), match.group("value")
            array = ARRAY_RE.search(target)
            if array:
                table, index = array.group("table").upper(), int(array.group("index"))
                try:
                    if table == "PAR_BOOL":
                        text = value.upper()
                        if text not in ("TRUE", "FALSE"):
                            raise ValueError
                        values.par_bool[index] = text
                    else:
                        values.par_int[index] = int(value)
                except ValueError:
                    values.invalid.append(f"Riga {number}: {target} · valore non valido «{value}»")
                continue
            name = tag_name(target)
            if name:
                values.tags[name.lower()] = (name, _unquote(value))
    return values
