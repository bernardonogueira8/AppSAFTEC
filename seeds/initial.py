def run(db):
    db.execute(
        """
        INSERT OR IGNORE INTO users (username, password, system_name)
        VALUES ('admin', 'fleting', 'SEI')
        """
    )
