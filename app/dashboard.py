from datetime import date
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from app.applications import render_applications
from app.calendar import render_calendar_and_followups, render_global_history
from app.database import fetch_all, init_db
from app.documents import render_documents
from app.companies import render_companies_page


BASE_DIR = Path(__file__).resolve().parent.parent
CSS_PATH = BASE_DIR / "assets" / "styles.css"


def load_css() -> None:
    if CSS_PATH.exists():
        css = CSS_PATH.read_text(encoding="utf-8")
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def render_dashboard() -> None:
    st.title("📊 Vue d'ensemble")

    apps = fetch_all("SELECT * FROM candidatures")
    today_str = date.today().isoformat()

    total = len(apps)
    en_cours = sum(1 for a in apps if a.get("statut") == "En cours")
    entretiens = sum(1 for a in apps if a.get("statut") == "Entretien")
    offres = sum(1 for a in apps if a.get("statut") == "Offre")
    refus = sum(1 for a in apps if a.get("statut") == "Refus")
    sans_reponse = sum(1 for a in apps if a.get("statut") in ("Envoyée", "À préparer"))
    relances = sum(
        1 for a in apps
        if a.get("date_relance")
        and a["date_relance"] <= today_str
        and a.get("statut") not in ("Offre", "Refus")
    )

    row1 = st.columns(4)
    row1[0].metric("Total candidatures", total)
    row1[1].metric("En cours", en_cours)
    row1[2].metric("Entretiens programmés", entretiens)
    row1[3].metric("Offres reçues", offres)

    row2 = st.columns(3)
    row2[0].metric("Refus reçus", refus)
    row2[1].metric("Sans réponse", sans_reponse)
    row2[2].metric("Relances à effectuer", relances)

    st.divider()
    st.subheader("Statistiques & tendances")

    if total == 0:
        st.info("Ajoutez des candidatures dans **Mes candidatures** pour voir apparaître vos graphiques.")
        return

    df = pd.DataFrame(apps)

    c1, c2 = st.columns(2)

    # 1. Évolution des candidatures dans le temps
    with c1:
        st.markdown("#### Évolution des candidatures dans le temps")
        df_dates = df[df["date_candidature"].fillna("") != ""].copy()
        if not df_dates.empty:
            df_dates["date_parsed"] = pd.to_datetime(df_dates["date_candidature"], errors="coerce")
            df_dates = df_dates.dropna(subset=["date_parsed"])
            if not df_dates.empty:
                df_dates["periode"] = df_dates["date_parsed"].dt.to_period("M").astype(str)
                evo = df_dates.groupby("periode", as_index=False).size().rename(columns={"size": "Candidatures"})
                fig_evo = px.bar(evo, x="periode", y="Candidatures", labels={"periode": "Mois"})
                st.plotly_chart(fig_evo, use_container_width=True)
            else:
                st.info("Dates non reconnues au format AAAA-MM-JJ.")
        else:
            st.info("Aucune date d'envoi renseignée.")

    # 2. Répartition par statut
    with c2:
        st.markdown("#### Répartition par statut")
        df_statut = df.groupby("statut", as_index=False).size().rename(columns={"size": "Nombre"})
        fig_statut = px.pie(df_statut, names="statut", values="Nombre", hole=0.4)
        st.plotly_chart(fig_statut, use_container_width=True)

    c3, c4 = st.columns(2)

    # 3. Canaux utilisés
    with c3:
        st.markdown("#### Canaux utilisés")
        df_canal = df.copy()
        df_canal["canal_clean"] = df_canal["canal"].fillna("").str.strip().replace("", "Non précisé")
        canaux = df_canal.groupby("canal_clean", as_index=False).size().rename(columns={"size": "Candidatures", "canal_clean": "Canal"})
        fig_canal = px.bar(canaux, x="Canal", y="Candidatures")
        st.plotly_chart(fig_canal, use_container_width=True)

    # 4. Taux de passage aux entretiens
    with c4:
        st.markdown("#### Taux de passage aux entretiens")
        events_ent = fetch_all(
            """
            SELECT DISTINCT candidature_id
            FROM historique_candidature
            WHERE type_evenement IN ('Entretien RH', 'Entretien manager', 'Appel téléphonique')
            """
        )
        ids_avec_entretien = {r["candidature_id"] for r in events_ent}
        nb_entretien_global = sum(
            1 for a in apps if a.get("statut") in ("Entretien", "Offre") or a["id"] in ids_avec_entretien
        )
        taux = (nb_entretien_global / total) * 100 if total > 0 else 0.0
        st.metric("Taux d'accès aux entretiens", f"{taux:.1f} %", delta=f"{nb_entretien_global} / {total} candidatures")
        st.caption(
            "Calculé à partir des candidatures au statut Entretien/Offre ou ayant un entretien/appel enregistré dans l'historique."
        )


def main() -> None:
    init_db()
    st.set_page_config(
        page_title="Suivi de Recherche d'Emploi",
        page_icon="💼",
        layout="wide",
    )
    load_css()

    # with st.sidebar:
    #     st.markdown("## 💼 Recherche d'emploi")
    #     st.divider()

    #     pages = [
    #         "Tableau de bord",
    #         "Mes candidatures",
    #         "Entretiens & Relances",
    #         "Mapping entreprises",
    #         "Historique",
    #         "Documents",
    #     ]
    #     selected_page = st.radio("Navigation", options=pages)

    # if selected_page == "Tableau de bord":
    #     render_dashboard()
    # elif selected_page == "Mes candidatures":
    #     render_applications()
    # elif selected_page == "Entretiens & Relances":
    #     render_calendar_and_followups()
    # elif selected_page == "Mapping entreprises":
    #     render_companies_page()
    # elif selected_page == "Historique":
    #     render_global_history()
    # elif selected_page == "Documents":
    #     render_documents()
    # else:
    #     st.title(selected_page)
    #     st.info("Ce module sera connecté dans les prochaines étapes.")

    st.title("💼 Recherche d'emploi")

    tab_dashboard, tab_apps, tab_interviews, tab_history, tab_docs, tab_companies = st.tabs([
        "Tableau de bord",
        "Mes candidatures",
        "Entretiens & Relances",
        "Mapping entreprises",
        "Historique",
        "Documents",
    ])
    with tab_dashboard:
        render_dashboard()
    with tab_apps:
        render_applications()
    with tab_interviews:
        render_calendar_and_followups()
    with tab_companies:
        render_companies_page()
    with tab_history:
        render_global_history()
    with tab_docs:
        render_documents()





if __name__ == "__main__":
    main()
