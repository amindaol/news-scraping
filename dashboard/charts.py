# Render the dashboard's charts and static word cloud.

import altair as alt
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from matplotlib.colors import ListedColormap
from wordcloud import WordCloud


def display_chart(data, category, value, horizontal=False):
    df = pd.DataFrame(
        data.items(),
        columns=[category, value],
    ).sort_values(value, ascending=False)

    order = df[category].tolist()

    if horizontal:
        chart = alt.Chart(df).mark_bar().encode(
            x=alt.X(f"{value}:Q", title=value),
            y=alt.Y(f"{category}:N", sort=order, title=category),
            tooltip=[category, value],
        )
    else:
        chart = alt.Chart(df).mark_bar().encode(
            x=alt.X(f"{category}:N", sort=order, title=category),
            y=alt.Y(f"{value}:Q", title=value),
            tooltip=[category, value],
        )

    st.altair_chart(chart, use_container_width=True)


def _timeline_frame(rows):
    frame = pd.DataFrame(rows)
    frame["Date"] = pd.to_datetime(frame["Date"])
    return frame


def display_source_timeline(rows):
    chart = alt.Chart(_timeline_frame(rows)).mark_line(point=True).encode(
        x=alt.X("Date:T", title="Publication date"),
        y=alt.Y("Articles:Q", title="Number of articles"),
        color=alt.Color("Source:N", title="News source"),
        tooltip=["Date:T", "Source:N", "Articles:Q"],
    )
    st.altair_chart(chart, use_container_width=True)


def display_keyword_timeline(rows):
    chart = alt.Chart(_timeline_frame(rows)).mark_line(point=True).encode(
        x=alt.X(
            "yearmonthdate(Date):T",
            title="Publication date",
            axis=alt.Axis(format="%d %b", tickCount="day"),
        ),
        y=alt.Y("Articles:Q", title="Number of articles"),
        color=alt.Color("Source:N", title="News source"),
        tooltip=["Date:T", "Source:N", "Articles:Q"],
    )
    st.altair_chart(chart, use_container_width=True)


def display_wordcloud(data):
    ocean = ListedColormap([
        "#17324D",
        "#276B82",
        "#56A3A6",
        "#A3D5CE",
    ])
    cloud = WordCloud(
        width=1400,
        height=500,
        background_color="white",
        colormap=ocean,
        prefer_horizontal=1.0,
        relative_scaling=0.25,
        max_font_size=85,
        min_font_size=18,
        margin=12,
        random_state=42,
        collocations=False,
    ).generate_from_frequencies(data)

    fig, ax = plt.subplots(figsize=(14, 5))
    ax.imshow(cloud, interpolation="bilinear")
    ax.axis("off")

    st.pyplot(fig, use_container_width=True)
    plt.close(fig)
