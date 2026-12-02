import os

import requests
import streamlit as st

UPLOAD_URL = os.getenv("UPLOAD_URL", "http://localhost:8000/upload")
DEMO_UPLOAD_TOKEN = os.getenv("DEMO_UPLOAD_TOKEN", "")
MAX_MB = 20

st.set_page_config(page_title="Upload document", page_icon="📄")
st.title("Upload a document")
st.write(
    "Upload a PDF, CSV or Word file (max. 20 MB). "
    "It is processed in the background and can be used for questions after processing."
)

if not DEMO_UPLOAD_TOKEN:
    st.warning("DEMO_UPLOAD_TOKEN is not set. Uploads will be rejected.")

uploaded = st.file_uploader("Choose a PDF, CSV or Word file", type=["pdf", "csv", "docx"])

category = st.text_input("Category", value="general")
scope = st.selectbox("Scope", ["regional", "global"])
roles = st.text_input(
    "Allowed roles (comma-separated)",
    value="",
    help="Example: sales,hr. Leave empty for no roles.",
)

if uploaded is not None:
    size_mb = uploaded.size / (1024 * 1024)
    st.caption(f"{uploaded.name} — {size_mb:.2f} MB")

    if size_mb > MAX_MB:
        st.error(f"File is larger than {MAX_MB} MB.")
    elif st.button("Upload", type="primary"):
        with st.spinner("Uploading..."):
            try:
                response = requests.post(
                    UPLOAD_URL,
                    headers={"X-Demo-Token": DEMO_UPLOAD_TOKEN},
                    files={
                        "file": (
                            uploaded.name,
                            uploaded.getvalue(),
                            uploaded.type or "application/octet-stream",
                        )
                    },
                    data={
                        "category": category,
                        "scope": scope,
                        "allowed_roles": roles,
                    },
                    timeout=60,
                )
            except requests.RequestException as exc:
                st.error(f"Upload service not reachable: {exc}")
            else:
                if response.status_code == 200:
                    st.success("Upload accepted. Processing has started.")
                    st.json(response.json())
                else:
                    try:
                        detail = response.json().get("detail", response.text)
                    except ValueError:
                        detail = response.text
                    st.error(f"Upload failed ({response.status_code}): {detail}")