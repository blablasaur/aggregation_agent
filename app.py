import streamlit as st
from agreg.pipeline import run

st.title("Agent agrégation d'histoire")
sujet = st.text_input("Sujet", "Hommes et animaux dans les campagnes françaises de 1815 à 1970")
model = st.selectbox("Modèle", ["small", "gpt"])
mode = st.selectbox("Système", ["agent", "agent_hal", "rag", "baseline"])
if st.button("Rédiger") and sujet.strip():
    with st.status("Rédaction en cours", expanded=True) as status:
        run_dir, copie = run(sujet, model, mode, status.write)
        status.update(label="Terminé", state="complete", expanded=False)
    st.markdown(copie)
    st.download_button("Télécharger la copie", copie, "copie.md")
    with st.expander("Trace d'exécution"):
        st.code((run_dir / "trace.jsonl").read_text(encoding="utf-8"))