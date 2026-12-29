from concurrent.futures import ThreadPoolExecutor

import streamlit as st


@st.cache_resource
def get_chat_executor() -> ThreadPoolExecutor:
    return ThreadPoolExecutor(max_workers=4)
