from datetime import date
from pathlib import Path
import re
import streamlit as st
from app.database import execute_query, fetch_all

BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "documents_storage"

TYPES_DOCUMENTS = [
    "CV",
    "Lettre de motivation",
    "Fiche de poste (archive)",
    "Portfolio / Réalisations",
    "Autre document",
]


def _sanitize_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", name.strip())
    return cleaned or "document"


def render_documents() -> None:
    st.title("📎 Gestion des documents")
    st.caption(
        "Conservez les versions exactes des CV, lettres de motivation et pièces jointes associées à chaque candidature."
    )

    STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    apps = fetch_all("SELECT id, entreprise, poste, date_candidature FROM candidatures ORDER BY id DESC")
    if not apps:
        st.info("Ajoutez d'abord une candidature dans **Mes candidatures** pour y associer des documents.")
        return

    app_labels = {
        f"#{a['id']} — {a['entreprise']} ({a['poste']})": a["id"] for a in apps
    }

    with st.expander("➕ Ajouter un document à une candidature", expanded=True):
        with st.form("form_upload_doc", clear_on_submit=True):
            selected_label = st.selectbox("Candidature concernée *", list(app_labels.keys()))
            c1, c2 = st.columns(2)
            type_doc = c1.selectbox("Type de document", TYPES_DOCUMENTS)
            version_label = c2.text_input("Version / Libellé (ex. : CV Data v3, LM adaptée)")

            uploaded_file = st.file_uploader(
                "Fichier (PDF, DOCX, etc.) *",
                type=["pdf", "docx", "doc", "odt", "txt", "png", "jpg", "jpeg"],
            )

            if st.form_submit_button("Enregistrer le document"):
                if uploaded_file is not None:
                    app_id = app_labels[selected_label]
                    app_folder = STORAGE_DIR / f"candidature_{app_id}"
                    app_folder.mkdir(parents=True, exist_ok=True)

                    safe_name = _sanitize_filename(uploaded_file.name)
                    target_path = app_folder / f"{date.today().isoformat()}_{safe_name}"
                    target_path.write_bytes(uploaded_file.getbuffer())

                    rel_path = str(target_path.relative_to(BASE_DIR))

                    execute_query(
                        """
                        INSERT INTO documents_candidature (
                            candidature_id, type_document, nom_fichier, version_label, chemin_stockage, date_ajout
                        ) VALUES (
                            :candidature_id, :type_document, :nom_fichier, :version_label, :chemin_stockage, :date_ajout
                        )
                        """,
                        {
                            "candidature_id": app_id,
                            "type_document": type_doc,
                            "nom_fichier": uploaded_file.name,
                            "version_label": version_label.strip() or type_doc,
                            "chemin_stockage": rel_path,
                            "date_ajout": str(date.today()),
                        },
                    )
                    st.success(f"Document « {uploaded_file.name} » enregistré !")
                    st.rerun()
                else:
                    st.error("Veuillez sélectionner un fichier avant d'enregistrer.")

    st.divider()
    st.subheader("Documents archivés par candidature")

    filter_choice = st.selectbox(
        "Filtrer par candidature",
        ["Toutes les candidatures"] + list(app_labels.keys()),
    )

    if filter_choice == "Toutes les candidatures":
        docs = fetch_all(
            """
            SELECT d.*, c.entreprise, c.poste
            FROM documents_candidature d
            JOIN candidatures c ON c.id = d.candidature_id
            ORDER BY d.id DESC
            """
        )
    else:
        target_id = app_labels[filter_choice]
        docs = fetch_all(
            """
            SELECT d.*, c.entreprise, c.poste
            FROM documents_candidature d
            JOIN candidatures c ON c.id = d.candidature_id
            WHERE d.candidature_id = :app_id
            ORDER BY d.id DESC
            """,
            {"app_id": target_id},
        )

    if not docs:
        st.info("Aucun document archivé pour cette sélection.")
        return

    for doc in docs:
        file_path = BASE_DIR / doc["chemin_stockage"]
        with st.container(border=True):
            col_info, col_dl, col_del = st.columns([5, 1.5, 1])
            col_info.markdown(
                f"**{doc['entreprise']} — {doc['poste']}** | *{doc['type_document']}* (`{doc['version_label']}`)"
            )
            col_info.caption(f"Fichier : `{doc['nom_fichier']}` • Ajouté le {doc['date_ajout']}")

            if file_path.exists():
                col_dl.download_button(
                    label="⬇️ Télécharger",
                    data=file_path.read_bytes(),
                    file_name=doc["nom_fichier"],
                    key=f"dl_doc_{doc['id']}",
                )
            else:
                col_dl.warning("Fichier introuvable")

            if col_del.button("🗑️", key=f"del_doc_{doc['id']}"):
                if file_path.exists():
                    file_path.unlink()
                execute_query("DELETE FROM documents_candidature WHERE id = :id", {"id": doc["id"]})
                st.rerun()
