from datetime import date
import pandas as pd
import streamlit as st
from app.database import execute_query, fetch_all

TYPES_EVENEMENT = [
    "Envoi de la candidature",
    "Réponse du recruteur",
    "Appel téléphonique",
    "Entretien RH",
    "Entretien manager",
    "Remerciement après entretien",
    "Relance",
    "Préparation entretien",
    "Décision finale",
    "Note libre",
]


def render_calendar_and_followups() -> None:
    st.title("📅 Entretiens & Relances")
    st.caption(
        "Suivez vos relances en retard ou à venir, planifiez vos entretiens et gardez vos notes de préparation."
    )

    apps = fetch_all(
        "SELECT id, entreprise, poste, statut, date_candidature, date_relance FROM candidatures ORDER BY id DESC"
    )
    events = fetch_all(
        """
        SELECT h.*, c.entreprise, c.poste, c.statut
        FROM historique_candidature h
        JOIN candidatures c ON c.id = h.candidature_id
        ORDER BY h.date_evenement ASC, h.id DESC
        """
    )

    today_str = date.today().isoformat()

    # --- RELANCES EN RETARD & À VENIR ---
    relances_actives = [
        a for a in apps
        if a.get("date_relance") and a.get("statut") not in ("Offre", "Refus")
    ]
    en_retard = [a for a in relances_actives if a["date_relance"] < today_str]
    a_venir = [a for a in relances_actives if a["date_relance"] >= today_str]

    c1, c2, c3 = st.columns(3)
    c1.metric("Relances en retard", len(en_retard))
    c2.metric("Relances à venir", len(a_venir))
    c3.metric("Événements enregistrés", len(events))

    st.divider()

    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("⚠️ Relances en retard")
        if not en_retard:
            st.success("Aucune relance en retard.")
        else:
            for item in sorted(en_retard, key=lambda x: x["date_relance"]):
                with st.container(border=True):
                    st.markdown(f"**{item['entreprise']} — {item['poste']}**")
                    st.caption(f"Prévue le : `{item['date_relance']}` • Statut : `{item['statut']}`")

        st.subheader("🗓️ Relances à venir")
        if not a_venir:
            st.info("Aucune relance planifiée prochainement.")
        else:
            for item in sorted(a_venir, key=lambda x: x["date_relance"]):
                with st.container(border=True):
                    st.markdown(f"**{item['entreprise']} — {item['poste']}**")
                    st.caption(f"Prévue le : `{item['date_relance']}` • Statut : `{item['statut']}`")

    with col_right:
        st.subheader("➕ Programmer une relance ou un entretien")
        if not apps:
            st.info("Ajoutez d'abord une candidature dans **Mes candidatures**.")
        else:
            app_labels = {
                f"#{a['id']} — {a['entreprise']} ({a['poste']})": a["id"] for a in apps
            }
            with st.form("form_plan_event", clear_on_submit=True):
                sel_label = st.selectbox("Candidature *", list(app_labels.keys()))
                type_ev = st.selectbox(
                    "Type d'événement",
                    [
                        "Entretien RH",
                        "Entretien manager",
                        "Appel téléphonique",
                        "Préparation entretien",
                        "Relance",
                    ],
                )
                date_ev = st.date_input("Date de l'événement / relance", value=date.today())
                maj_relance = st.checkbox(
                    "Mettre aussi à jour la « Date de prochaine relance » sur la candidature",
                    value=True,
                )
                notes_prep = st.text_area("Notes de préparation / contexte")

                if st.form_submit_button("Enregistrer"):
                    app_id = app_labels[sel_label]
                    date_iso = date_ev.isoformat()

                    execute_query(
                        """
                        INSERT INTO historique_candidature (candidature_id, date_evenement, type_evenement, commentaire)
                        VALUES (:candidature_id, :date_evenement, :type_evenement, :commentaire)
                        """,
                        {
                            "candidature_id": app_id,
                            "date_evenement": date_iso,
                            "type_evenement": type_ev,
                            "commentaire": notes_prep.strip(),
                        },
                    )

                    if maj_relance:
                        execute_query(
                            "UPDATE candidatures SET date_relance = :date_relance WHERE id = :id",
                            {"date_relance": date_iso, "id": app_id},
                        )

                    st.success("Événement enregistré !")
                    st.rerun()

    # --- VUE CALENDRIER / CHRONOLOGIE ---
    st.divider()
    st.subheader("📆 Vue calendrier des événements et relances")

    calendar_rows = []
    for a in relances_actives:
        calendar_rows.append(
            {
                "Date": a["date_relance"],
                "Catégorie": "Relance programmée",
                "Entreprise": a["entreprise"],
                "Poste": a["poste"],
                "Détails": f"Statut : {a['statut']}",
            }
        )
    for ev in events:
        calendar_rows.append(
            {
                "Date": ev["date_evenement"],
                "Catégorie": ev["type_evenement"],
                "Entreprise": ev["entreprise"],
                "Poste": ev["poste"],
                "Détails": ev["commentaire"] or "",
            }
        )

    if calendar_rows:
        df_cal = pd.DataFrame(calendar_rows).sort_values("Date", ascending=True)
        st.dataframe(df_cal, use_container_width=True, hide_index=True)
    else:
        st.info("Aucun événement ou relance à afficher pour le moment.")


def render_global_history() -> None:
    st.title("🕒 Historique global")
    st.caption(
        "Toutes les notes datées, échanges, entretiens et relances conservés sur vos candidatures."
    )

    events = fetch_all(
        """
        SELECT h.*, c.entreprise, c.poste, c.statut
        FROM historique_candidature h
        JOIN candidatures c ON c.id = h.candidature_id
        ORDER BY h.date_evenement DESC, h.id DESC
        """
    )

    if not events:
        st.info("Aucun événement dans l'historique pour le moment.")
        return

    entreprises = sorted({e["entreprise"] for e in events})
    types_dispo = sorted({e["type_evenement"] for e in events})

    f1, f2 = st.columns(2)
    filtre_ent = f1.multiselect("Filtrer par entreprise", entreprises)
    filtre_type = f2.multiselect("Filtrer par type d'événement", types_dispo)

    filtered = events
    if filtre_ent:
        filtered = [e for e in filtered if e["entreprise"] in filtre_ent]
    if filtre_type:
        filtered = [e for e in filtered if e["type_evenement"] in filtre_type]

    for ev in filtered:
        with st.container(border=True):
            col_main, col_del = st.columns([6, 1])
            col_main.markdown(
                f"**{ev['date_evenement']}** — **{ev['type_evenement']}** | *{ev['entreprise']} — {ev['poste']}*"
            )
            if ev.get("commentaire"):
                col_main.write(ev["commentaire"])
            if col_del.button("🗑️", key=f"del_hist_{ev['id']}"):
                execute_query("DELETE FROM historique_candidature WHERE id = :id", {"id": ev["id"]})
                st.rerun()
