import altair as alt
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt

from wordcloud import WordCloud
from database import get_articles
from analysis import (
    count_articles_by_source,
    filter_articles_by_time,
    get_most_common_entities,
    get_source_name,
)


TIME_RANGES = {
    "All time": None,
    "Last hour": 1,
    "Last 24 hours": 24,
    "Last 7 days": 168,
}


def display_chart(data, category, value, horizontal=False):
    """Display a bar chart sorted by descending frequency."""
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



def display_wordcloud(data):
    """Display a clean word cloud of entities and topics."""
    cloud = WordCloud(
        width=1400,
        height=500,
        background_color="white",
        colormap="winter",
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

@st.cache_data(show_spinner="Analyzing articles...")
def get_cached_entities(articles, limit=20):
    return get_most_common_entities(articles, limit=limit)

def main():
    st.set_page_config(
        page_title="News Dashboard",
        layout="wide",
    )

    st.title("News Scraping Dashboard")
    st.write("Overview of collected news articles")

    try:
        articles = get_articles()
        
        with st.expander("Filters", expanded=False):
            col1, col2 = st.columns(2)

            with col1:
                selected_range = st.selectbox(
                    "Time range",
                    options=list(TIME_RANGES),
                )

            time_filtered = filter_articles_by_time(
                articles,
                hours=TIME_RANGES[selected_range],
            )

            available_sources = sorted({
                get_source_name(article["url"])
                for article in time_filtered
                if article.get("url")
            })

            with col2:
                selected_source = st.selectbox(
                    "News source",
                    options=["All sources"] + available_sources,
                )

        if selected_source == "All sources":
            filtered_articles = time_filtered
        else:
            filtered_articles = [
                article
                for article in time_filtered
                if get_source_name(article.get("url", ""))
                == selected_source
            ]

        source_counts = count_articles_by_source(
            [
                article["url"]
                for article in filtered_articles
                if article.get("url")
            ]
        )

        col1, col2 = st.columns(2)

        with col1:
            st.metric(
                "Articles in selected period",
                len(filtered_articles),
            )

        with col2:
            st.metric("News sources", len(source_counts))

        st.subheader("Articles by news source")

        if source_counts:
            display_chart(
                source_counts,
                category="Source",
                value="Articles",
                horizontal=True,
            )
        else:
            st.info("No articles found for this selection.")

        st.subheader("Most mentioned entities and topics")
        st.caption(
            "Mentions of people, organizations, places "
            "and predefined topics in article text."
        )

        entity_counts = get_cached_entities(
            filtered_articles,
            limit=20,
        )

        
        if entity_counts:
            view = st.segmented_control(
                "Visualization",
                options=["Bar chart", "Tag cloud"],
                default="Bar chart",
            )

            if view == "Tag cloud":
                display_wordcloud(entity_counts)
            else:
                display_chart(
                    entity_counts,
                    category="Entity or topic",
                    value="Mentions",
                )
        else:
            st.info("No entities or topics found for this selection.")

    except Exception as error:
        st.error(f"Could not load dashboard: {error}")


if __name__ == "__main__":
    main()
