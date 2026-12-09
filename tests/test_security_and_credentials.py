import sqlite3

from core.security import decrypt_secret, encrypt_secret
from models.credential_model import CredentialModel


def _make_memory_db():
    conn = sqlite3.connect(":memory:")
    conn.execute(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            password TEXT NOT NULL,
            system_name TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def test_encrypt_decrypt_roundtrip():
    secret = "S3nh@SuperSecreta!#2026"
    protected = encrypt_secret(secret)

    assert protected != secret
    assert protected.startswith("dpapi:")
    assert decrypt_secret(protected) == secret
    # Idempotente se chamado novamente
    assert encrypt_secret(protected) == protected


def test_decrypt_legacy_plaintext_value():
    assert decrypt_secret("senha_antiga_texto_puro") == "senha_antiga_texto_puro"
    assert decrypt_secret("") == ""


def test_credential_model_save_and_lookup_encrypted():
    conn = _make_memory_db()
    model = CredentialModel(db_connection=conn, system_name="SEI")

    model.salvar_credenciais("usuario.sei", "minha_senha_123", "SEI")
    # Verifica que no banco não está em texto puro
    raw_password = conn.execute(
        "SELECT password FROM users WHERE system_name = 'SEI'"
    ).fetchone()[0]
    assert raw_password != "minha_senha_123"
    assert raw_password.startswith("dpapi:")

    # Busca retorna descriptografado
    assert model.buscar_credenciais("SEI") == ("usuario.sei", "minha_senha_123")

    # Atualização sobrescreve o mesmo sistema sem duplicar
    model.salvar_credenciais("usuario.novo", "nova_senha_456", "SEI")
    assert model.buscar_credenciais("SEI") == ("usuario.novo", "nova_senha_456")
    count = conn.execute(
        "SELECT COUNT(*) FROM users WHERE system_name = 'SEI'"
    ).fetchone()[0]
    assert count == 1


def test_credential_model_reads_legacy_plaintext_row():
    conn = _make_memory_db()
    conn.execute(
        "INSERT INTO users (username, password, system_name) VALUES (?, ?, ?)",
        ("legado", "senha_legada", "SIGAF"),
    )
    conn.commit()

    model = CredentialModel(db_connection=conn, system_name="SIGAF")
    assert model.buscar_credenciais("SIGAF") == ("legado", "senha_legada")
