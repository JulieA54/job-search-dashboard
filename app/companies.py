import pandas as pd
import streamlit as st
from sqlalchemy import Boolean, Column, Integer, String, Text, text
from sqlalchemy.orm import declarative_base, sessionmaker

from app.database import engine

# Utilise la même base SQLAlchemy (SQLite local ou PostgreSQL Neon)
CompanyBase = declarative_base()
SessionLocal = sessionmaker(bind=engine)


class Company(CompanyBase):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    location = Column(String(200), default="")
    sector = Column(String(200), default="")
    website = Column(String(500), default="")
    jobs_url = Column(String(500), default="")
    applied_manual = Column(Boolean, default=False)
    comment = Column(Text, default="")
    contacts = Column(Text, default="")


# Crée la table automatiquement si elle n'existe pas encore
CompanyBase.metadata.create_all(bind=engine)


def _get_applied_company_names() -> set[str]:
    """Récupère les noms d'entreprises déjà présentes dans la table des candidatures (si elle existe)."""
    names: set[str] = set()
    try:
        with engine.connect() as conn:
            # Essaie les noms de tables/colonnes les plus courants sans planter
            for table, col in [
                ("applications", "company"),
                ("applications", "company_name"),
                ("applications", "entreprise"),
                ("candidatures", "entreprise"),
            ]:
                try:
                    rows = conn.execute(text(f"SELECT DISTINCT {col} FROM {table}")).fetchall()
                    for (val,) in rows:
                        if val:
                            names.add(str(val).strip().lower())
                    if names:
                        break
                except Exception:
                    continue
    except Exception:
        pass
    return names


def render_companies_page() -> None:
    st.title("🗺️ Mapping des entreprises")
    st.caption("Prospection des entreprises du domaine, même si tu n'es pas encore sûre d'y postuler.")

    session = SessionLocal()
    try:
        companies = session.query(Company).order_by(Company.name.asc()).all()
        applied_from_apps = _get_applied_company_names()

        def is_applied(c: Company) -> bool:
            return bool(c.applied_manual) or (c.name.strip().lower() in applied_from_apps)

        # --- KPIs ---
        total = len(companies)
        nb_applied = sum(1 for c in companies if is_applied(c))
        nb_to_apply = total - nb_applied

        k1, k2, k3 = st.columns(3)
        k1.metric("Entreprises identifiées", total)
        k2.metric("Déjà postulé", nb_applied)
        k3.metric("À postuler / à étudier", nb_to_apply)

        # --- Formulaire d'ajout ---
        with st.expander("➕ Ajouter une entreprise au mapping"):
            with st.form("add_company_form", clear_on_submit=True):
                c1, c2, c3 = st.columns(3)
                name = c1.text_input("Nom de l'entreprise *")
                location = c2.text_input("Localisation")
                sector = c3.text_input("Domaine d'activité")

                c4, c5 = st.columns(2)
                website = c4.text_input("Lien site web", placeholder="https://...")
                jobs_url = c5.text_input("Lien offres d'emploi", placeholder="https://...")

                contacts = st.text_input("Email(s) personnes de contact")
                comment = st.text_area("Commentaire")
                applied_manual = st.checkbox("Déjà postulé (cocher si pas encore dans l'onglet Candidatures)")

                if st.form_submit_button("Enregistrer l'entreprise"):
                    if not name.strip():
                        st.error("Le nom de l'entreprise est obligatoire.")
                    else:
                        new_comp = Company(
                            name=name.strip(),
                            location=location.strip(),
                            sector=sector.strip(),
                            website=website.strip(),
                            jobs_url=jobs_url.strip(),
                            contacts=contacts.strip(),
                            comment=comment.strip(),
                            applied_manual=applied_manual,
                        )
                        session.add(new_comp)
                        session.commit()
                        st.success(f"« {name.strip()} » ajoutée au mapping.")
                        st.rerun()

        if not companies:
            st.info("Aucune entreprise dans ton mapping pour l'instant.")
            return

        # --- Tableau récapitulatif ---
        rows = [
            {
                "Entreprise": c.name,
                "Localisation": c.location or "",
                "Domaine d'activité": c.sector or "",
                "Déjà postulé": "✅ Oui" if is_applied(c) else "⏳ Non",
            }
            for c in companies
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        # --- Liste déroulante ---
        labels = {
            f"{c.name} | {c.location or '-'} | {c.sector or '-'} | {'✅ Postulé' if is_applied(c) else '⏳ Non postulé'}": c.id
            for c in companies
        }
        selected_label = st.selectbox("Choisir une entreprise", list(labels.keys()))
        selected_id = labels[selected_label]
        comp = next(c for c in companies if c.id == selected_id)

        # --- Fiche détaillée ---
        status_badge = "✅ Déjà postulé" if is_applied(comp) else "⏳ À postuler / en veille"
        st.subheader(f"{comp.name} — {status_badge}")
        st.caption(
            f"**Localisation :** {comp.location or '-'}  •  **Domaine :** {comp.sector or '-'}"
        )

        # Liens cliquables rapides (pratique sur mobile / tablette)
        l1, l2 = st.columns(2)
        if comp.website:
            l1.link_button("🌐 Ouvrir le site web", comp.website, use_container_width=True)
        if comp.jobs_url:
            l2.link_button("💼 Voir les offres d'emploi", comp.jobs_url, use_container_width=True)

        with st.form(f"edit_company_{comp.id}"):
            u1, u2, u3 = st.columns(3)
            u_name = u1.text_input("Nom", value=comp.name or "")
            u_loc = u2.text_input("Localisation", value=comp.location or "")
            u_sector = u3.text_input("Domaine d'activité", value=comp.sector or "")

            u4, u5 = st.columns(2)
            u_web = u4.text_input("Lien site web", value=comp.website or "")
            u_jobs = u5.text_input("Lien offres d'emploi", value=comp.jobs_url or "")

            u_contacts = st.text_input("Email(s) personnes de contact", value=comp.contacts or "")
            u_comment = st.text_area("Commentaire", value=comp.comment or "")
            u_applied = st.checkbox(
                "Marquer comme « Déjà postulé »",
                value=bool(comp.applied_manual),
                help="S'affiche aussi automatiquement en Oui si l'entreprise existe déjà dans tes candidatures.",
            )

            col_save, col_del = st.columns([3, 1])
            if col_save.form_submit_button("💾 Sauvegarder les modifications", use_container_width=True):
                comp.name = u_name.strip()
                comp.location = u_loc.strip()
                comp.sector = u_sector.strip()
                comp.website = u_web.strip()
                comp.jobs_url = u_jobs.strip()
                comp.contacts = u_contacts.strip()
                comp.comment = u_comment.strip()
                comp.applied_manual = u_applied
                session.commit()
                st.success("Fiche mise à jour.")
                st.rerun()

        if st.button("🗑️ Supprimer cette entreprise", key=f"del_company_{comp.id}"):
            session.delete(comp)
            session.commit()
            st.rerun()
    finally:
        session.close()
