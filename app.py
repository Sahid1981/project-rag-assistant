"""Mobile-friendly web UI for ask.py.

Run locally:  streamlit run app.py
"""
import streamlit as st

from ai import pro
from ask import generate_answer, references, search

st.set_page_config(page_title="Kysy", page_icon="📚")
st.title("📚 Kysy kokoelmasta")

names = sorted(getattr(c, "name", c) for c in pro.list_collections())
if not names:
    st.warning("Ei kokoelmia. Lisää ensin dokumentteja add.py:llä.")
    st.stop()

name = st.selectbox("Kokoelma", names)

with st.form("ask"):
    question = st.text_area("Kysymys", height=100)
    submitted = st.form_submit_button("Kysy", use_container_width=True)

if submitted and question.strip():
    with st.spinner("Haetaan..."):
        matches = search(name, question.strip())

    if not matches:
        st.info("Lähteistä ei löytynyt riittävän läheisiä kohtia.")
        st.stop()

    with st.spinner("Vastataan..."):
        st.markdown(generate_answer(question.strip(), matches))

    st.subheader("Lähteet")
    for entry in references(matches):
        st.markdown(f"- {entry}")

    with st.expander("Löydetyt kohdat"):
        for m in matches:
            st.caption(f"{m['distance']:.3f} · ({m['citation']}, {m['page']})")
            st.text(m["text"][:500])
