"""Ask page: question box for the QA service (demo identity, synthetic data only)."""
import os

import httpx
import streamlit as st

QA_URL = os.getenv("QA_URL", "http://127.0.0.1:8001")
# The same five demo users as in shared/policy.py.
USERS = {
    "anna": "anna (senior manager, EU)",
    "ben": "ben (line staff, EU)",
    "emil": "emil (line staff, EU)",
    "carl": "carl (senior manager, US)",
    "dana": "dana (line staff, US)",
}
ERRORS = {
    401: "Unknown user.",
    403: "You are not allowed to ask questions.",
    409: "A source document changed while the answer was generated. Please ask again.",
    502: "The language model is not reachable. Nothing was stored.",
    503: "The database is not reachable. No answer is given without checking permissions.",
}

def lifetime(seconds):
    """Cache lifetime in the largest sensible unit."""
    if seconds >= 86400:
        return f"{seconds // 86400} d"
    if seconds >= 3600:
        return f"{seconds // 3600} h"
    if seconds >= 60:
        return f"{seconds // 60} min"
    return f"{seconds} s"


st.set_page_config(page_title="Ask")
st.title("Ask the company documents")
st.caption("Demo identity (not real login). Answers only use documents you may read.")

user = st.selectbox("Who are you?", list(USERS), format_func=lambda key: USERS[key])
question = st.text_area("Your question", placeholder="When does the spring campaign launch?")

if st.button("Ask", type="primary", disabled=not question.strip()):
    with st.spinner("Searching documents and generating the answer..."):
        try:
            response = httpx.post(QA_URL + "/ask", json={"question": question},
                                  headers={"x-demo-user": user}, timeout=300)
        except httpx.HTTPError:
            st.error(f"QA service not reachable at {QA_URL}.")
            st.stop()
    if response.status_code != 200:
        st.error(ERRORS.get(response.status_code, f"Error {response.status_code}."))
        st.stop()

    data = response.json()
    st.subheader("Answer")
    st.write(data["answer"])

    columns = st.columns(4)
    columns[0].metric("Cache", "hit" if data.get("cached") else "miss")
    columns[1].metric("Model tier", data.get("tier") or "-")
    columns[2].metric("Region", data.get("region") or "-")
    ttl = data.get("ttl_seconds")
    label = "from cache" if data.get("cached") else (lifetime(ttl) if ttl else "not cached")
    columns[3].metric("Cached for", label)

    if data.get("cached"):
        co2 = data.get("co2_saved_grams")
        text = "CO2 avoided by the cache" if co2 is not None else "CO2 estimate unavailable (no carbon signal)"
    else:
        co2 = data.get("co2_grams")
        text = "estimated CO2 of this answer" if co2 is not None else "CO2 estimate unavailable (no carbon signal)"
    if co2 is not None:
        text = f"{text}: {co2:.3f} g"
    if data.get("sources"):
        st.caption(text)
    if data.get("sources"):
        st.markdown("**Sources (document IDs)**")
        for source in data["sources"]:
            st.code(source, language=None)
    else:
        st.info("No permitted source was found.")
