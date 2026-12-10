"""Verifica sull'HMI che ogni tag del catalogo esista e sia leggibile via OPC UA.

La verifica si esegue solo se l'HMI risponde al ping: offline viene saltata.
Ricava anche l'indice reale del namespace CODESYS, che il gateway usa nel prefisso dei nodi.
"""

import asyncio
from dataclasses import dataclass, field

from Modules.Parameters_Import.opcua_import import NAMESPACE_URI, NODE_PREFIX, ping_machine

from .configurazione import endpoint_opcua

LOTTO = 32
TEMPO_MASSIMO_S = 60


@dataclass
class EsitoVerifica:
    eseguita: bool
    messaggio: str
    namespace: int | None = None
    lette: int = 0
    problemi: list = field(default_factory=list)


async def _leggi(endpoint, tags):
    from asyncua import Client, ua

    async def leggi_lotto(client, nodi):
        try:
            return await client.read_attributes(nodi, ua.AttributeIds.Value)
        except ua.uaerrors.BadTooManyOperations:
            if len(nodi) == 1:
                raise
            meta = len(nodi) // 2
            return await leggi_lotto(client, nodi[:meta]) + await leggi_lotto(client, nodi[meta:])

    async with asyncio.timeout(TEMPO_MASSIMO_S), Client(endpoint, timeout=4) as client:
        try:
            namespace = await client.get_namespace_index(NAMESPACE_URI)
        except ValueError as errore:
            raise RuntimeError(f"L'HMI non pubblica il namespace {NAMESPACE_URI}.") from errore
        nodi = [client.get_node(ua.NodeId(NODE_PREFIX + tag["name"], namespace)) for tag in tags]
        risultati = []
        for inizio in range(0, len(nodi), LOTTO):
            lotto = nodi[inizio:inizio + LOTTO]
            letti = await leggi_lotto(client, lotto)
            if len(letti) != len(lotto):
                raise RuntimeError("L'HMI ha restituito un numero inatteso di valori.")
            risultati.extend(letti)
        return namespace, risultati


def _problema(tag, valore):
    stato = valore.StatusCode
    if stato is not None and not stato.is_good():
        if stato.name == "BadNodeIdUnknown":
            return "nodo non trovato sull'HMI"
        return f"qualità OPC UA {stato.name}"
    if valore.Value is None or valore.Value.Value is None:
        return "nessun valore restituito"
    if tag.get("data_type") == "BOOL" and type(valore.Value.Value) is not bool:
        return f"atteso BOOL, l'HMI restituisce {valore.Value.VariantType.name}"
    return None


def verifica_nodi(tags, indirizzo):
    try:
        raggiungibile = ping_machine(indirizzo)
    except Exception:
        raggiungibile = False
    if not raggiungibile:
        return EsitoVerifica(False, f"{indirizzo} non risponde: verifica dei nodi saltata.")

    endpoint = endpoint_opcua(indirizzo)
    try:
        namespace, valori = asyncio.run(_leggi(endpoint, tags))
    except ImportError:
        return EsitoVerifica(False, "Libreria OPC UA non disponibile: verifica dei nodi saltata.")
    except TimeoutError:
        return EsitoVerifica(False, f"{endpoint} non ha risposto in tempo: verifica dei nodi saltata.")
    except Exception as errore:
        return EsitoVerifica(False, f"Verifica dei nodi non riuscita su {endpoint}: {errore}")

    problemi = []
    for tag, valore in zip(tags, valori, strict=True):
        motivo = _problema(tag, valore)
        if motivo:
            problemi.append(f"{tag['tag_ID']} · {tag['name']} · {motivo}")
    lette = len(tags) - len(problemi)
    messaggio = f"Verifica nodi su {endpoint}: {lette}/{len(tags)} tag leggibili, namespace ns={namespace}."
    return EsitoVerifica(True, messaggio, namespace, lette, problemi)
