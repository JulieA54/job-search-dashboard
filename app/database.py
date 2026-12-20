import os
from pathlib import Path
import streamlit as st
from sqlalchemy import create_engine, text
from dotenv import load_dotenv


def get_database_url() -> str:
    try:
        if "DATABASE_URL" in st.secrets:
            return st.secrets["DATABASE_URL"]
    except Exception:
        pass
    return os.getenv("DATABASE_URL", "sqlite:///job_search.db")


DATABASE_URL = get_database_url()

# Petit garde-fou : certains hébergeurs fournissent postgres:// au lieu de postgresql://
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)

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
