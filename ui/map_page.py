"""Map DMA priorities, boundaries, critical sites and geolocated reports."""

import pydeck as pdk
import streamlit as st

from console import ApiError, BAND_COLORS, clock


def _rgba(hex_color):
    return [int(hex_color[start:start + 2], 16) for start in (1, 3, 5)]


def _points(layer_id, data, **style):
    return pdk.Layer("ScatterplotLayer", data, id=layer_id, get_position="[lon, lat]", pickable=True, **style)


def show(api):
    try:
        data = api.get("/api/map")
    except ApiError as error:
        st.error(str(error))
        return

    if not data["dmas"]:
        st.info("Map data is unavailable during read-only mode." if data.get("read_only") else "No DMAs are mapped.")
        return

    dmas = [dict(dma, radius=5 + dma["priority"] * 0.18, color=[*_rgba(BAND_COLORS[dma["band"]]), 205],
                 tooltip=f"{dma['name']} · {dma['dma_id']}\nRank {dma['rank'] or '—'} · Priority {dma['priority']:.1f}\n"
                         f"Confidence: {dma['band']}" + (" · Review required" if dma["review_required"] else ""))
            for dma in data["dmas"]]
    boundaries = {dma["name"]: dma for dma in dmas if dma.get("polygon")}
    focus = st.selectbox("Map focus", ["All DMAs", *boundaries])
    if focus in boundaries:
        dma = boundaries[focus]
        view = pdk.ViewState(latitude=dma["lat"], longitude=dma["lon"], zoom=14.5)
    else:
        view = pdk.ViewState(latitude=sum(row["lat"] for row in dmas) / len(dmas),
                             longitude=sum(row["lon"] for row in dmas) / len(dmas), zoom=10.3)

    sites = [dict(site, tooltip=f"{site['name']}\nCritical site · {site['site_type']}") for site in data["sites"]
             if site.get("lat") is not None and site.get("lon") is not None]
    reports = [dict(report, tooltip=f"Report {report['report_id']} · {report['channel']}\n{clock(report['ts'])}")
               for report in data["reports"] if report.get("lat") is not None and report.get("lon") is not None]
    layers = [
        _points("dma-centroids", dmas, get_radius="radius", radius_units=pdk.types.String("pixels"), get_fill_color="color",
                get_line_color=[255, 255, 255], line_width_min_pixels=1, stroked=True),
        pdk.Layer("PolygonLayer", list(boundaries.values()), id="dma-boundaries",
                  get_polygon="polygon", get_fill_color=[82, 110, 160, 30], get_line_color=[126, 164, 212],
                  line_width_min_pixels=2, pickable=True),
        _points("critical-sites", sites, get_radius=35, radius_min_pixels=5, get_fill_color=[132, 71, 178]),
        _points("citizen-reports", reports, get_radius=18, radius_min_pixels=3, get_fill_color=[222, 104, 35]),
    ]
    st.caption("DMA size indicates priority. Confidence colours are green (high), amber (medium) and slate (low). "
               "Purple marks critical sites. Orange marks geolocated reports.")
    st.pydeck_chart(pdk.Deck(layers=layers, initial_view_state=view, map_provider=None, tooltip={"text": "{tooltip}"}),
                    width="stretch")
