"""Demo app skeleton for the presentation. Run:  .venv/bin/streamlit run app/streamlit_app.py

Out of the box it loads any scikit-learn model saved by the toolkit (artifacts/*/model.joblib) and
predicts on typed text or an uploaded CSV, with an optional "Ask Claude" explanation.
Replace the TITLE / PITCH and the predict() function with the day's problem.
"""
from __future__ import annotations

import sys
from pathlib import Path

import joblib
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

TITLE = "Token Effort: NeuraHack 2026 Final"
PITCH = "One sentence: who it helps, what it does, why it is better."

st.set_page_config(page_title=TITLE, layout="wide")
st.title(TITLE)
st.caption(PITCH)

models = sorted(ROOT.glob("artifacts/*/model.joblib"))
choice = st.sidebar.selectbox("Model", models, format_func=lambda p: p.parent.name) if models else None
use_claude = st.sidebar.checkbox("Explain with Claude (costs API credit)", value=False)


@st.cache_resource
def load(path: Path):
    obj = joblib.load(path)
    return obj["model"] if isinstance(obj, dict) else obj


def predict(texts: list[str]) -> pd.DataFrame:
    if choice is None:
        return pd.DataFrame({"input": texts, "prediction": ["(no model in artifacts/ yet)"] * len(texts)})
    model = load(choice)
    out = pd.DataFrame({"input": texts, "prediction": model.predict(texts)})
    if hasattr(model, "predict_proba"):
        out["confidence"] = model.predict_proba(texts).max(1).round(3)
    return out


tab1, tab2 = st.tabs(["Try one", "Score a file"])
with tab1:
    text = st.text_area("Input", height=150, placeholder="Paste an example here")
    if st.button("Predict", type="primary") and text.strip():
        res = predict([text])
        st.dataframe(res, use_container_width=True)
        if use_claude:
            from toolkit.llm import ask
            with st.spinner("Asking Claude..."):
                st.markdown(ask(f"In 3 short bullet points, explain why this input could be classified as "
                                f"'{res.iloc[0]['prediction']}':\n\n{text}", effort="low", max_tokens=2000))
with tab2:
    up = st.file_uploader("CSV with a text column", type="csv")
    if up is not None:
        df = pd.read_csv(up)
        col = st.selectbox("Text column", df.columns)
        if st.button("Score file"):
            res = predict(df[col].astype(str).tolist())
            st.dataframe(res, use_container_width=True)
            st.bar_chart(res["prediction"].value_counts())
            st.download_button("Download predictions", res.to_csv(index=False), "predictions.csv")
