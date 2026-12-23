"""Controllo e apertura della WebVisu del pannello HMI (usato da Codesys Support e da Pannello_HMI.py).

Solo libreria standard: Pannello_HMI.exe deve restare piccolo.
"""
import http.client
import ipaddress
import subprocess
import webbrowser

INDIRIZZO_PREDEFINITO = "192.168.10.30"  # proposto a ogni apertura, mai l'ultimo usato
PORTA = 8080
PAGINA = "/webvisu.htm"
PAGINA_PACKAGE_LOADER = "/webvisu_pl.htm"  # quando l'HMI è in modalità package_loader
ATTESA_PAGINA = 6    # secondi: in VPN la risposta può essere lenta
ATTESA_PING_MS = 1500


class ErrorePannello(Exception):
    """Pannello non raggiungibile: il testo è già pronto da mostrare."""


def indirizzo_valido(indirizzo):
    try:
        ipaddress.IPv4Address(indirizzo)
    except ValueError:
        return False
    return True


def url_pannello(indirizzo, pagina=PAGINA):
    return f"http://{indirizzo}:{PORTA}{pagina}"


def _avvia_ping(indirizzo):
    return subprocess.Popen(["ping", "-n", "2", "-w", str(ATTESA_PING_MS), indirizzo], stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            creationflags=subprocess.CREATE_NO_WINDOW)


def _ha_risposto(ping):
    # Il codice di uscita non basta: ping dà 0 anche con "Host di destinazione non raggiungibile".
    return b"TTL=" in ping.communicate()[0].upper()


def _stato_pagina(indirizzo, pagina):
    """Codice HTTP della pagina. Connessione diretta, senza il proxy di Windows."""
    connessione = http.client.HTTPConnection(indirizzo, PORTA, timeout=ATTESA_PAGINA)
    try:
        connessione.request("GET", pagina)
        return connessione.getresponse().status
    finally:
        connessione.close()


def controlla_pannello(indirizzo, pagina=PAGINA):
    """Restituisce l'URL se la pagina risponde, altrimenti solleva ErrorePannello.

    Decide la pagina web, non il ping: in VPN il ping può essere bloccato anche se la pagina funziona.
    Il ping serve solo a spiegare il motivo e parte subito per non allungare l'attesa.
    """
    ping = _avvia_ping(indirizzo)
    try:
        stato = _stato_pagina(indirizzo, pagina)
    except (OSError, http.client.HTTPException) as errore:
        if _ha_risposto(ping):
            raise ErrorePannello(
                f"Il dispositivo {indirizzo} è in rete (risponde al ping), ma la pagina web del pannello non "
                f"risponde.\nControlla che l'applicazione CODESYS sia in RUN, che la WebVisu sia attiva e che "
                f"la porta {PORTA} non sia bloccata.") from errore
        raise ErrorePannello(
            f"Il dispositivo {indirizzo} non è raggiungibile: non rispondono né il ping né la pagina web.\n"
            "Controlla che sia acceso, il cavo di rete e l'indirizzo IP. Se sei in VPN, verifica che sia "
            "connessa e usa l'IP virtuale.") from errore
    finally:
        if ping.poll() is None:
            ping.kill()
        ping.stdout.close()
    if stato >= 400:
        raise ErrorePannello(
            f"Il dispositivo {indirizzo} risponde, ma la pagina {pagina} non è disponibile (errore HTTP {stato}).\n"
            "L'HMI potrebbe essere nell'altra modalità: prova l'altro pulsante. Altrimenti controlla che l'indirizzo "
            "sia quello del pannello.")
    return url_pannello(indirizzo, pagina)


def apri_nel_browser(url):
    if not webbrowser.open(url):
        raise ErrorePannello(f"Il pannello risponde, ma non riesco ad aprire il browser.\nApri a mano: {url}")
