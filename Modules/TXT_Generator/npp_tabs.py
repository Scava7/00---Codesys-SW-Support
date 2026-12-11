"""Chiude in Notepad++ le tab dei file TXT esportati in precedenza.

Un export si riconosce dalla prima riga del file su disco, fatta solo di
EXPORT_HEADER. Le tab vengono chiuse senza salvare: gli export sono
rigenerabili e non vanno modificati a mano.
"""
import ctypes
from ctypes import wintypes

from Modules.TXT_Generator.constants import EXPORT_HEADER

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

_user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
_user32.FindWindowW.restype = wintypes.HWND
_user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
_user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
_user32.SendMessageW.restype = ctypes.c_ssize_t
_kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_kernel32.OpenProcess.restype = wintypes.HANDLE
_kernel32.VirtualAllocEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
_kernel32.VirtualAllocEx.restype = ctypes.c_void_p
_kernel32.VirtualFreeEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD]
_kernel32.ReadProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                        ctypes.POINTER(ctypes.c_size_t)]
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

_NPPMSG = 0x400 + 1000
_NPPM_GETNBOPENFILES = _NPPMSG + 7
_NPPM_ACTIVATEDOC = _NPPMSG + 28
_NPPM_MENUCOMMAND = _NPPMSG + 48
_NPPM_GETPOSFROMBUFFERID = _NPPMSG + 57
_NPPM_GETFULLPATHFROMBUFFERID = _NPPMSG + 58
_NPPM_GETBUFFERIDFROMPOS = _NPPMSG + 59
_NPPM_RELOADBUFFERID = _NPPMSG + 61
_IDM_FILE_CLOSE = 41003

_PROCESS_VM_ACCESS = 0x0008 | 0x0010 | 0x0020  # VM_OPERATION | VM_READ | VM_WRITE
_PATH_CHARS = 1024  # NPPM_GETFULLPATHFROMBUFFERID scrive al massimo MAX_PATH caratteri


def _is_export(path):
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            return f.readline(len(EXPORT_HEADER) + 2).rstrip("\r\n") == EXPORT_HEADER
    except OSError:  # tab senza file su disco ("nuovo 1") o file non leggibile
        return False


def _open_buffers(hwnd, proc):
    """Restituisce (buffer_id, percorso) di ogni tab aperta, in entrambe le viste."""
    size = _PATH_CHARS * ctypes.sizeof(ctypes.c_wchar)
    remote = _kernel32.VirtualAllocEx(proc, None, size, 0x3000, 0x04)  # MEM_COMMIT|MEM_RESERVE, PAGE_READWRITE
    if not remote:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        buffers = {}
        for view, nb_flag in ((0, 1), (1, 2)):  # MAIN_VIEW / PRIMARY_VIEW, SUB_VIEW / SECOND_VIEW
            for pos in range(_user32.SendMessageW(hwnd, _NPPM_GETNBOPENFILES, 0, nb_flag)):
                buffer_id = _user32.SendMessageW(hwnd, _NPPM_GETBUFFERIDFROMPOS, pos, view)
                if not buffer_id or buffer_id in buffers:
                    continue
                if _user32.SendMessageW(hwnd, _NPPM_GETFULLPATHFROMBUFFERID, buffer_id, remote) < 0:
                    continue
                local = ctypes.create_unicode_buffer(_PATH_CHARS)
                if _kernel32.ReadProcessMemory(proc, remote, local, size, None):
                    buffers[buffer_id] = local.value
        return buffers
    finally:
        _kernel32.VirtualFreeEx(proc, remote, 0, 0x8000)  # MEM_RELEASE


def _close_buffer(hwnd, buffer_id):
    # Riallinea la tab al file su disco: eventuali modifiche vengono scartate
    # e la chiusura non chiede di salvare.
    _user32.SendMessageW(hwnd, _NPPM_RELOADBUFFERID, buffer_id, 0)
    for _ in range(2):  # un file può essere aperto in entrambe le viste
        pos = _user32.SendMessageW(hwnd, _NPPM_GETPOSFROMBUFFERID, buffer_id, 0)
        if pos == -1:
            return
        _user32.SendMessageW(hwnd, _NPPM_ACTIVATEDOC, (pos >> 30) & 0x3, pos & 0x3FFFFFFF)
        _user32.SendMessageW(hwnd, _NPPM_MENUCOMMAND, 0, _IDM_FILE_CLOSE)


def close_exported_tabs():
    """Chiude in Notepad++ tutte le tab il cui file inizia con EXPORT_HEADER.

    Restituisce i percorsi chiusi. Se Notepad++ non è aperto non fa nulla.
    """
    hwnd = _user32.FindWindowW("Notepad++", None)
    if not hwnd:
        return []
    pid = wintypes.DWORD()
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    proc = _kernel32.OpenProcess(_PROCESS_VM_ACCESS, False, pid.value)
    if not proc:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        buffers = _open_buffers(hwnd, proc)
    finally:
        _kernel32.CloseHandle(proc)

    closed = []
    for buffer_id, path in buffers.items():
        if _is_export(path):
            _close_buffer(hwnd, buffer_id)
            closed.append(path)
    return closed
