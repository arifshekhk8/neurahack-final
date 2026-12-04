"""Streamlit entry point for the operator console."""

import streamlit as st

import case_page
import console
import health_page
import map_page
import queue_page
import scenarios_page


st.set_page_config(page_title="Water Loss Command", page_icon="💧", layout="wide")
st.markdown(console.STYLES, unsafe_allow_html=True)

with st.sidebar:
    st.title("Water Loss Command")
    actor = st.text_input("Actor name", placeholder="coordinator: Meherab").strip()
    page = st.radio("Navigation", ["Queue", "Case", "Scenarios & ingest", "Health", "Map"],
                    key="page", label_visibility="collapsed")
    st.button("Refresh", width="stretch")

st.title({"Queue": "Investigation queue", "Case": "Case investigation", "Map": "Investigation map"}.get(page, page))
api = console.Api()
queue = None
try:
    queue = console.load_queue(api)
except console.ApiError as error:
    st.error(str(error))
    if page != "Health":
        st.stop()

if queue:
    console.show_status(queue)
if page == "Queue":
    queue_page.show(queue)
elif api.mock:
    st.info("Start the live API to use this page.")
elif page == "Case":
    case_page.show(api, queue, actor)
elif page == "Scenarios & ingest":
    scenarios_page.show(api, queue)
elif page == "Health":
    health_page.show(api, queue)
elif page == "Map":
    map_page.show(api)
