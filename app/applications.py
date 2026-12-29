from datetime import date
import pandas as pd
import streamlit as st
from app.database import execute_query, fetch_all

STATUTS = [
    "À préparer",
    "Envoyée",
    "En cours",
    "Entretien",
    "Offre",
    "Refus",
    "Sans suite",
]

TYPES_EVENEMENT = [
    "Envoi de la candidature",
    "Réponse du recruteur",
    "Appel téléphonique",
    "Entretien RH",
    "Entretien manager",
    "Remerciement après entretien",
    "Relance",
    "Décision finale",
    "Note libre",
]

def render_applications() -> None:
    st.title("Candidatures")

# --- AJOUTER UNE CANDIDATURE ---
    with st.expander("➕ Ajouter une candidature"):
        prev_relance = st.checkbox("Prévoir une relance", value=False)
        date_relance = (
            st.date_input(
                "Date de prochaine relance",
                value=date.today(),
                format="DD/MM/YYYY",
            )
            if prev_relance
            else None
        )

        with st.form("form_add_app", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            entreprise = c1.text_input("Entreprise *")
            site_web = c2.text_input("Site internet")
            secteur = c3.text_input("Secteur / Domaine")

            p1, p2, p3 = st.columns(3)
            poste = p1.text_input("Intitulé du poste *")
            lien_offre = p2.text_input("Lien vers l'offre")
            statut = p3.selectbox("Statut", STATUTS, index=1)

            a1, a2, a3, a4 = st.columns(4)
            date_cand = a1.date_input("Date d'envoi", value=date.today(), format="DD/MM/YYYY")
            canal = a2.text_input("Canal (LinkedIn, site carrière, cooptation...)")
            localisation = a3.text_input("Localisation (ville, télétravail, hybride...)")
            salaire = a4.text_input("Rémunération (souhaitée ou proposée)")

            interet = st.slider("Intérêt pour le poste (1 à 5)", 1, 5, 3)

            description_poste = st.text_area("Description du poste")
            ressenti = st.text_area("Ressenti personnel")

            if st.form_submit_button("Enregistrer la candidature"):
                if entreprise.strip() and poste.strip():
                    execute_query(
                        """
                        INSERT INTO candidatures (
                            entreprise, site_web, secteur, poste, description_poste, lien_offre,
                            date_candidature, canal, localisation, statut, salaire, date_relance, interet, ressenti
                        ) VALUES (
                            :entreprise, :site_web, :secteur, :poste, :description_poste, :lien_offre,
                            :date_candidature, :canal, :localisation, :statut, :salaire, :date_relance, :interet, :ressenti
                        )
                        """,
                        {
                            "entreprise": entreprise.strip(),
                            "site_web": site_web.strip(),
                            "secteur": secteur.strip(),
                            "poste": poste.strip(),
                            "description_poste": description_poste.strip(),
                            "lien_offre": lien_offre.strip(),
                            "date_candidature": str(date_cand),
                            "canal": canal.strip(),
                            "localisation": localisation.strip(),
                            "statut": statut,
                            "salaire": salaire.strip(),
                            "date_relance": str(date_relance) if date_relance else None,
                            "interet": interet,
                            "ressenti": ressenti.strip(),
                        },
                    )
                    st.success("Candidature enregistrée !")
                    st.rerun()
                else:
                    st.error("L'entreprise et l'intitulé du poste sont obligatoires.")

    apps = fetch_all("SELECT * FROM candidatures ORDER BY date_candidature DESC, id DESC")
    if not apps:
        st.info("Aucune candidature enregistrée pour le moment. Utilisez le bloc ci-dessus pour en ajouter une.")
        return

    # --- RECHERCHE, FILTRES & TRI ---
    f1, f2, f3, f4 = st.columns(4)
    search = f1.text_input("🔎 Rechercher (entreprise, poste)")
    statuts_dispo = sorted({a["statut"] for a in apps if a["statut"]})
    filtre_statut = f2.multiselect("Statut", options=statuts_dispo)
    secteurs_dispo = sorted({a["secteur"] for a in apps if a["secteur"]})
    filtre_secteur = f3.multiselect("Secteur", options=secteurs_dispo)
    tri = f4.selectbox(
        "Trier par",
        ["Date d'envoi (récent → ancien)", "Entreprise (A → Z)", "Intérêt (élevé → faible)"],
    )

    filtered = apps
    if search.strip():
        q = search.strip().lower()
        filtered = [
            a for a in filtered
            if q in (a["entreprise"] or "").lower() or q in (a["poste"] or "").lower()
        ]
    if filtre_statut:
        filtered = [a for a in filtered if a["statut"] in filtre_statut]
    if filtre_secteur:
        filtered = [a for a in filtered if a["secteur"] in filtre_secteur]

    if tri == "Entreprise (A → Z)":
        filtered = sorted(filtered, key=lambda x: (x["entreprise"] or "").lower())
    elif tri == "Intérêt (élevé → faible)":
        filtered = sorted(filtered, key=lambda x: x["interet"] or 0, reverse=True)

    df_view = pd.DataFrame(filtered)
    if not df_view.empty:
        cols_show = [c for c in ["id", "entreprise", "poste", "secteur", "date_candidature", "canal", "statut", "date_relance", "interet"] if c in df_view.columns]
        st.dataframe(df_view[cols_show], use_container_width=True, hide_index=True)
    else:
        st.warning("Aucune candidature ne correspond aux filtres sélectionnés.")
        return

    # --- FICHE DÉTAILLÉE ---
    st.divider()
    st.subheader("🔍 Fiche détaillée d'une candidature")

    labels = {f"{a['entreprise']} — {a['poste']} ({a['statut']})": a["id"] for a in filtered}
    selected_label = st.selectbox("Choisir une candidature :", list(labels.keys()))
    app_id = labels[selected_label]
    item = next(a for a in apps if a["id"] == app_id)

    tab_infos, tab_histo, tab_contacts = st.tabs(
        ["1. Informations générales", "2. Historique chronologique", "3. Contacts"]
    )

    with tab_infos:
        with st.form(f"form_edit_app_{app_id}"):
            c1, c2, c3 = st.columns(3)
            u_entreprise = c1.text_input("Entreprise", value=item["entreprise"] or "")
            u_site_web = c2.text_input("Site internet", value=item["site_web"] or "")
            u_secteur = c3.text_input("Secteur", value=item["secteur"] or "")

            p1, p2, p3 = st.columns(3)
            u_poste = p1.text_input("Poste", value=item["poste"] or "")
            u_lien_offre = p2.text_input("Lien vers l'offre", value=item["lien_offre"] or "")
            u_statut = st.selectbox(
                "Statut",
                STATUTS,
                index=STATUTS.index(item["statut"]) if item["statut"] in STATUTS else 1,
                key=f"statut_{app_id}",
            ) if False else p3.selectbox(
                "Statut",
                STATUTS,
                index=STATUTS.index(item["statut"]) if item["statut"] in STATUTS else 1,
            )

            a1, a2, a3, a4 = st.columns(4)
            u_date_cand = a1.text_input("Date d'envoi", value=item["date_candidature"] or "")
            u_canal = a2.text_input("Canal", value=item["canal"] or "")
            u_salaire = a3.text_input("Rémunération", value=item["salaire"] or "")
            u_relance = a4.text_input("Prochaine relance", value=item["date_relance"] or "")

            u_interet = st.slider("Intérêt (1-5)", 1, 5, int(item["interet"] or 3))
            u_desc = st.text_area("Description du poste", value=item["description_poste"] or "")
            u_ressenti = st.text_area("Ressenti personnel", value=item["ressenti"] or "")

            if st.form_submit_button("💾 Sauvegarder les modifications"):
                execute_query(
                    """
                    UPDATE candidatures SET
                        entreprise=:entreprise, site_web=:site_web, secteur=:secteur,
                        poste=:poste, lien_offre=:lien_offre, statut=:statut,
                        date_candidature=:date_candidature, canal=:canal, salaire=:salaire,
                        date_relance=:date_relance, interet=:interet,
                        description_poste=:description_poste, ressenti=:ressenti
                    WHERE id=:id
                    """,
                    {
                        "id": app_id,
                        "entreprise": u_entreprise.strip(),
                        "site_web": u_site_web.strip(),
                        "secteur": u_secteur.strip(),
                        "poste": u_poste.strip(),
                        "lien_offre": u_lien_offre.strip(),
                        "statut": u_statut,
                        "date_candidature": u_date_cand.strip(),
                        "canal": u_canal.strip(),
                        "salaire": u_salaire.strip(),
                        "date_relance": u_relance.strip(),
                        "interet": u_interet,
                        "description_poste": u_desc.strip(),
                        "ressenti": u_ressenti.strip(),
                    },
                )
                st.success("Modifications enregistrées !")
                st.rerun()

        if st.button("🗑️ Supprimer cette candidature", key=f"del_app_{app_id}"):
            execute_query("DELETE FROM candidatures WHERE id = :id", {"id": app_id})
            st.rerun()

    with tab_histo:
        events = fetch_all(
            "SELECT * FROM historique_candidature WHERE candidature_id = :id ORDER BY date_evenement DESC, id DESC",
            {"id": app_id},
        )
        for ev in events:
            with st.container(border=True):
                st.markdown(f"**{ev['type_evenement']}** — *{ev['date_evenement']}*")
                if ev["commentaire"]:
                    st.write(ev["commentaire"])

        with st.form(f"form_add_event_{app_id}", clear_on_submit=True):
            st.markdown("**Ajouter un événement ou une note datée**")
            e1, e2 = st.columns(2)
            type_ev = e1.selectbox("Type d'événement", TYPES_EVENEMENT)
            date_ev = e2.date_input("Date de l'événement", value=date.today())
            comm_ev = st.text_area("Notes / Détails")
            if st.form_submit_button("➕ Ajouter à l'historique"):
                execute_query(
                    """
                    INSERT INTO historique_candidature (candidature_id, date_evenement, type_evenement, commentaire)
                    VALUES (:candidature_id, :date_evenement, :type_evenement, :commentaire)
                    """,
                    {
                        "candidature_id": app_id,
                        "date_evenement": str(date_ev),
                        "type_evenement": type_ev,
                        "commentaire": comm_ev.strip(),
                    },
                )
                st.success("Événement ajouté !")
                st.rerun()

    with tab_contacts:
        contacts = fetch_all(
            "SELECT * FROM contacts_candidature WHERE candidature_id = :id ORDER BY id DESC",
            {"id": app_id},
        )
        for ct in contacts:
            with st.container(border=True):
                st.markdown(f"**{ct['nom_prenom']}** — *{ct['fonction'] or 'Contact'}*")
                if ct["coordonnees"]:
                    st.caption(ct["coordonnees"])
                if ct["notes"]:
                    st.write(ct["notes"])

        with st.form(f"form_add_contact_{app_id}", clear_on_submit=True):
            st.markdown("**Ajouter un contact lié à cette candidature**")
            ct1, ct2, ct3 = st.columns(3)
            c_nom = ct1.text_input("Nom et prénom *")
            c_fonc = ct2.text_input("Fonction")
            c_coord = ct3.text_input("Email / Téléphone / LinkedIn")
            c_notes = st.text_area("Notes sur les échanges")
            if st.form_submit_button("➕ Ajouter le contact"):
                if c_nom.strip():
                    execute_query(
                        """
                        INSERT INTO contacts_candidature (candidature_id, nom_prenom, fonction, coordonnees, notes)
                        VALUES (:candidature_id, :nom_prenom, :fonction, :coordonnees, :notes)
                        """,
                        {
                            "candidature_id": app_id,
                            "nom_prenom": c_nom.strip(),
                            "fonction": c_fonc.strip(),
                            "coordonnees": c_coord.strip(),
                            "notes": c_notes.strip(),
                        },
                    )
                    st.success("Contact ajouté !")
                    st.rerun()
                else:
                    st.error("Le nom du contact est obligatoire.")
