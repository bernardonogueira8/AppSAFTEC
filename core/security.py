import base64
import ctypes
import sys
from ctypes import wintypes

_DPAPI_PREFIX = "dpapi:"


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def _bytes_to_blob(data: bytes) -> tuple[_DATA_BLOB, ctypes.Array]:
    buffer = ctypes.create_string_buffer(data, len(data))
    blob = _DATA_BLOB(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    return blob, buffer


def _dpapi_protect(plaintext: bytes) -> bytes:
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    blob_in, _buf = _bytes_to_blob(plaintext)
    blob_out = _DATA_BLOB()

    if not crypt32.CryptProtectData(
        ctypes.byref(blob_in),
        None,
        None,
        None,
        None,
        0,
        ctypes.byref(blob_out),
    ):
        raise OSError("Falha ao criptografar credencial com Windows DPAPI.")

    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def _dpapi_unprotect(ciphertext: bytes) -> bytes:
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    blob_in, _buf = _bytes_to_blob(ciphertext)
    blob_out = _DATA_BLOB()

    if not crypt32.CryptUnprotectData(
        ctypes.byref(blob_in),
        None,
        None,
        None,
        None,
        0,
        ctypes.byref(blob_out),
    ):
        raise OSError("Falha ao descriptografar credencial com Windows DPAPI.")

    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def encrypt_secret(secret: str) -> str:
    """
    Protege uma senha usando Windows DPAPI vinculada ao usuário atual do Windows.
    Mantém o formato string prefixado com 'dpapi:' para coexistir com bancos legados.
    """
    if not secret:
        return ""
    if secret.startswith(_DPAPI_PREFIX):
        return secret
    if sys.platform != "win32":
        return secret

    encrypted = _dpapi_protect(secret.encode("utf-8"))
    encoded = base64.b64encode(encrypted).decode("ascii")
    return f"{_DPAPI_PREFIX}{encoded}"


def decrypt_secret(stored_value: str) -> str:
    """
    Descriptografa uma senha protegida por DPAPI.
    Se o valor ainda estiver em texto puro (banco legado), retorna como está
    para migração transparente no próximo salvamento.
    """
    if not stored_value:
        return ""
    if not stored_value.startswith(_DPAPI_PREFIX):
        return stored_value
    if sys.platform != "win32":
        return stored_value

    raw = base64.b64decode(stored_value[len(_DPAPI_PREFIX) :])
    return _dpapi_unprotect(raw).decode("utf-8")
