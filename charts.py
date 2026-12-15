"""Two matplotlib charts for one search. Each answers one question for a marketing agency.

1. What could you sell them? -> bars: no website, only Instagram/Facebook, no phone, low rating
2. Where are they?          -> horizontal bars per area (long names fit)
"""
import base64
import io

import matplotlib
matplotlib.use("Agg")           # draw to images, no window
from matplotlib.figure import Figure

matplotlib.rcParams.update({
    "figure.facecolor": "#161b22", "axes.facecolor": "#161b22", "savefig.facecolor": "#161b22",
    "axes.edgecolor": "#30363d", "text.color": "#e6edf3", "axes.labelcolor": "#8b949e",
    "xtick.color": "#8b949e", "ytick.color": "#e6edf3", "font.size": 11,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.bottom": False,
})
YELLOW = "#f2c14e"


def to_image(figure):
    """Figure -> text that an <img> tag can show."""
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", dpi=110, bbox_inches="tight")
    return base64.b64encode(buffer.getvalue()).decode()


def bars(counts):
    figure = Figure(figsize=(5, 2.6))
    ax = figure.subplots()
    drawn = ax.barh(counts.index, counts.values, color=YELLOW)
    ax.bar_label(drawn, padding=5)
    ax.set_xlim(0, max(counts.max(), 1) * 1.2)
    ax.set_xticks([])
    return to_image(figure)


def needs(df):
    """How many businesses miss each thing an agency could sell them."""
    counts = {"No website": df["website"].isna().sum(),
              "Only Instagram / Facebook": df["social"].notna().sum(),
              "No phone": df["phone"].isna().sum(),
              "Rating below 4.0": df["rating"].lt(4).sum()}
    import pandas as pd
    return bars(pd.Series(counts).sort_values())


def areas(df, n=8):
    """The areas with the most businesses, or None when no area is known."""
    counts = df["area"].value_counts().head(n).sort_values()
    return bars(counts) if len(counts) else None
