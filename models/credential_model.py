from core.base_model import BaseModel
from core.database import get_connection
from core.security import decrypt_secret, encrypt_secret


class CredentialModel(BaseModel):
    """Repositório unificado para credenciais por sistema na tabela 'users'."""

    table_name = "users"
    default_system_name = "SEI"

    def __init__(self, db_connection=None, system_name: str | None = None):
        self.db = db_connection if db_connection is not None else get_connection()
        if system_name is not None:
            self.default_system_name = system_name

    def buscar_credenciais(self, system_name: str | None = None):
        """Busca as credenciais salvas para o sistema especificado, descriptografando a senha."""
        target = system_name or self.default_system_name
        cursor = self.db.cursor()
        cursor.execute(
            "SELECT username, password FROM users WHERE system_name = ? LIMIT 1",
            (target,),
        )
        row = cursor.fetchone()
        if not row:
            return None
        username, stored_password = row[0], row[1]
        return (username, decrypt_secret(stored_password))

    def salvar_credenciais(
        self, username: str, password: str, system_name: str | None = None
    ):
        """Insere ou atualiza as credenciais no SQLite com senha protegida via DPAPI."""
        target = system_name or self.default_system_name
        protected_password = encrypt_secret(password)
        cursor = self.db.cursor()

        cursor.execute("SELECT id FROM users WHERE system_name = ?", (target,))
        registro = cursor.fetchone()

        if registro:
            cursor.execute(
                "UPDATE users SET username = ?, password = ?, system_name = ? WHERE id = ?",
                (username, protected_password, target, registro[0]),
            )
        else:
            cursor.execute(
                "INSERT INTO users (username, password, system_name) VALUES (?, ?, ?)",
                (username, protected_password, target),
            )
        self.db.commit()
