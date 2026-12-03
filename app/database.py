import os
from pathlib import Path
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DEFAULT_SQLITE_URL = f"sqlite:///{BASE_DIR / 'job_search.db'}"
DATABASE_URL = os.getenv("DATABASE_URL") or DEFAULT_SQLITE_URL

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True)


def init_db() -> None:
    is_sqlite = DATABASE_URL.startswith("sqlite")
    pk_col = "INTEGER PRIMARY KEY AUTOINCREMENT" if is_sqlite else "SERIAL PRIMARY KEY"

    with engine.begin() as conn:
        conn.execute(
            text(
                f"""
                CREATE TABLE IF NOT EXISTS candidatures (
                    id {pk_col},
                    entreprise TEXT NOT NULL,
                    site_web TEXT,
                    secteur TEXT,
                    poste TEXT NOT NULL,
                    description_poste TEXT,
                    lien_offre TEXT,
                    date_candidature TEXT,
                    canal TEXT,
                    statut TEXT DEFAULT 'Envoyée',
                    contact_nom TEXT,
                    contact_fonction TEXT,
                    contact_email TEXT,
                    contact_telephone TEXT,
                    salaire TEXT,
                    date_relance TEXT,
                    interet INTEGER DEFAULT 3,
                    ressenti TEXT,
                    cree_le TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        )

        conn.execute(
            text(
                f"""
                CREATE TABLE IF NOT EXISTS historique_candidature (
                    id {pk_col},
                    candidature_id INTEGER NOT NULL,
                    date_evenement TEXT NOT NULL,
                    type_evenement TEXT NOT NULL,
                    commentaire TEXT,
                    cree_le TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (candidature_id) REFERENCES candidatures(id) ON DELETE CASCADE
                )
                """
            )
        )

        conn.execute(
            text(
                f"""
                CREATE TABLE IF NOT EXISTS contacts_candidature (
                    id {pk_col},
                    candidature_id INTEGER NOT NULL,
                    nom_prenom TEXT NOT NULL,
                    fonction TEXT,
                    coordonnees TEXT,
                    notes TEXT,
                    FOREIGN KEY (candidature_id) REFERENCES candidatures(id) ON DELETE CASCADE
                )
                """
            )
        )

        conn.execute(
            text(
                f"""
                CREATE TABLE IF NOT EXISTS documents_candidature (
                    id {pk_col},
                    candidature_id INTEGER NOT NULL,
                    type_document TEXT NOT NULL,
                    nom_fichier TEXT NOT NULL,
                    version_label TEXT,
                    chemin_stockage TEXT NOT NULL,
                    date_ajout TEXT NOT NULL,
                    FOREIGN KEY (candidature_id) REFERENCES candidatures(id) ON DELETE CASCADE
                )
                """
            )
        )


def fetch_all(query: str, params: dict | None = None) -> list[dict]:
    with engine.connect() as conn:
        result = conn.execute(text(query), params or {})
        return [dict(row._mapping) for row in result]


def execute_query(query: str, params: dict | None = None) -> None:
    with engine.begin() as conn:
        conn.execute(text(query), params or {})
