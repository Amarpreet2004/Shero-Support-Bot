import csv
import io

import streamlit as st

from shero_frontend.auth_session import current_access_token

from shero_frontend.api_client import admin_reingest_faq, admin_upload_faq_csv
from shero_frontend.helpers import record_correlation_id, render_api_error, render_header_title

MAX_CSV_BYTES = 2_000_000


def _preview_csv(csv_text: str) -> tuple[int, list[dict[str, str]]]:
    reader = csv.DictReader(io.StringIO(csv_text))
    preview_rows: list[dict[str, str]] = []
    total_rows = 0
    for row in reader:
        total_rows += 1
        if len(preview_rows) < 5:
            preview_rows.append(dict(row))
    return total_rows, preview_rows


@st.fragment
def render_admin_reingest_view() -> None:
    access_token = current_access_token()
    render_header_title("FAQ Re-ingestion")

    st.subheader("Rebuild from Configured FAQ CSV")
    st.write(
        "Rebuilds the shared Chroma FAQ vector index using the backend's configured `faq.csv`. "
        "This replaces the existing index immediately."
    )
    confirm_reingest = st.checkbox(
        "I confirm I want to replace the current FAQ index.",
        key="confirm_reingest_checkbox",
    )
    if st.button(
        "Rebuild FAQ Index",
        icon=":material/sync:",
        type="primary",
        disabled=not confirm_reingest,
        key="admin_reingest_btn",
    ):
        with st.spinner("Re-ingesting FAQ index..."):
            response = admin_reingest_faq(access_token=access_token)
        record_correlation_id(response)
        if not response.get("ok"):
            render_api_error(response, "FAQ re-ingestion failed")
        else:
            st.success("FAQ index rebuilt successfully.")
            st.session_state["last_faq_ingest_result"] = response

    st.divider()

    st.subheader("Upload New FAQ CSV")
    st.write("Upload a non-empty UTF-8 CSV file under 2 MB to validate, embed, and replace the FAQ index.")
    uploaded_file = st.file_uploader(
        "Choose FAQ CSV file",
        type=["csv"],
        key="admin_faq_csv_uploader",
    )

    if uploaded_file is not None:
        raw_bytes = uploaded_file.getvalue()
        if not raw_bytes:
            st.error("The uploaded CSV file is empty.")
        elif len(raw_bytes) > MAX_CSV_BYTES:
            st.error("The uploaded CSV file exceeds the 2 MB limit.")
        else:
            try:
                csv_text = raw_bytes.decode("utf-8-sig")
            except UnicodeDecodeError:
                st.error("Could not decode the file as UTF-8.")
            else:
                total_rows, preview_rows = _preview_csv(csv_text)
                st.caption(f"Detected **{total_rows}** row(s). Showing up to 5 rows:")
                if preview_rows:
                    st.dataframe(preview_rows, width="stretch", hide_index=True)

                confirm_upload = st.checkbox(
                    "I confirm I want to replace the FAQ index with this uploaded CSV.",
                    key="confirm_upload_faq_checkbox",
                )
                if st.button(
                    "Upload & Replace FAQ Index",
                    icon=":material/upload:",
                    type="primary",
                    disabled=not confirm_upload,
                    key="admin_upload_faq_btn",
                ):
                    with st.spinner("Uploading and indexing CSV..."):
                        response = admin_upload_faq_csv(
                            access_token=access_token,
                            csv_content=csv_text,
                        )
                    record_correlation_id(response)
                    if not response.get("ok"):
                        render_api_error(response, "FAQ CSV upload failed")
                    else:
                        st.success("FAQ index replaced from uploaded CSV.")
                        st.session_state["last_faq_ingest_result"] = response

    last_result = st.session_state.get("last_faq_ingest_result")
    if isinstance(last_result, dict):
        st.divider()
        st.markdown("#### Last Ingestion Result")
        display_result: dict[str, object] = {}
        for key, value in last_result.items():
            if key != "correlation_id":
                display_result[key] = value
        st.json(display_result)
