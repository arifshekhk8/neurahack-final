"""Ranked queue and crew suggestions supplied by the API."""

from html import escape

import streamlit as st

from ui.console import BAND_COLORS


FACTORS = {
    "temporal": "Temporal",
    "hydraulic": "Hydraulic",
    "reports": "Reports",
    "impact_uplift": "Impact uplift",
}


def _factor_bars(factors):
    return "".join(
        f'<div class="queue-factor"><span>{name}</span>'
        f'<progress max="100" value="{factors.get(key, 0):.2f}" aria-label="{name} points"></progress>'
        f'<span>{factors.get(key, 0):.1f}</span></div>'
        for key, name in FACTORS.items()
    )


def _row(item):
    band = item["confidence_band"]
    review = '<span class="queue-chip queue-review">Required</span>' if item["review_required"] else "—"
    patterns = ", ".join(pattern.replace("_", " ") for pattern in item["patterns"])
    return (
        f"<tr><td>{item['rank']}</td><td><span class='queue-dma'>{escape(item['dma_id'])}</span>"
        f"{escape(item['dma_name'])}</td><td>{item['priority']:.1f}</td>"
        f"<td><span class='queue-chip' style='background:{BAND_COLORS[band]}'>"
        f"{escape(band.title())} · {item['confidence']:.2f}</span></td>"
        f"<td>{review}</td><td>{escape(patterns or '—')}</td>"
        f"<td>{_factor_bars(item['factors'])}</td><td>{escape(item.get('crew_plan') or '—')}</td></tr>"
    )


def _open_case():
    st.session_state.selected_dma = st.session_state.queue_dma
    st.session_state.page = "Case"


def show(queue):
    items = sorted(queue["items"], key=lambda item: item["rank"])
    if items:
        headers = ["Rank", "DMA", "Priority", "Confidence", "Review", "Patterns", "Rank factors", "Suggested crew"]
        columns = "".join(f'<th scope="col">{heading}</th>' for heading in headers)
        rows = "".join(_row(item) for item in items)
        st.markdown(
            f'<div class="queue-table" tabindex="0" aria-label="Ranked DMA investigations">'
            f'<table><thead><tr>{columns}</tr></thead><tbody>{rows}</tbody></table></div>',
            unsafe_allow_html=True,
        )

        labels = {item["dma_id"]: f"#{item['rank']} {item['dma_id']} · {item['dma_name']}" for item in items}
        picker, action = st.columns([3, 1], vertical_alignment="bottom")
        with picker:
            st.selectbox("DMA to investigate", list(labels), format_func=labels.get, key="queue_dma")
        with action:
            st.button("Open case", on_click=_open_case, width="stretch", type="primary")
    else:
        st.info("The queue has no DMAs.")

    with st.container(border=True):
        st.subheader("Crew plan tonight")
        if queue["crew_plan"]:
            for recommendation in queue["crew_plan"]:
                st.text(recommendation)
        else:
            st.write("No crew suggestions for this replay time.")
