# Run the Streamlit news dashboard.

import sys
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

from animated_tagcloud import display_animated_tagcloud
from wordstream import display_wordstream

# Streamlit adds the dashboard directory to the import path.
project_root = str(Path(__file__).resolve().parents[1])
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from database import get_articles
from dashboard.article_analysis import (
    count_articles_by_source,
    count_articles_over_time,
    count_topic_over_time,
    filter_articles_by_time,
    get_source_name,
    summarize_keyword_activity,
)
from dashboard.charts import (
    display_chart,
    display_keyword_timeline,
    display_source_timeline,
    display_wordcloud,
)
from dashboard.entity_analysis import get_most_common_entities
from dashboard.temporal_analysis import build_wordstream, count_entities_over_time


TIME_RANGES = {
    "All time": None,
    "Last hour": 1,
    "Last 24 hours": 24,
    "Last 7 days": 168,
}


def set_all_sources(sources, selected):
    for source in sources:
        st.session_state[f"source_{source}"] = selected


def main():
    st.set_page_config(
        page_title="News Dashboard",
        layout="wide",
    )

    st.markdown("""
    <style>
    [data-testid="stPopover"] button {
        background-color: #f5f5f5 !important;
    }
    </style>
    """, unsafe_allow_html=True)

    st.title("News Scraping Dashboard")
    st.write("Overview of collected news articles")

    try:
        articles = get_articles()

        col1, col2 = st.columns(2)

        with col1:
            st.markdown("Time range")
            selected_range = st.selectbox(
                "Time range",
                options=list(TIME_RANGES),
                label_visibility="collapsed",
            )

        hours = TIME_RANGES[selected_range]
        now = datetime.now(timezone.utc)
        time_filtered = filter_articles_by_time(articles, hours=hours, now=now)

        available_sources = sorted({
            get_source_name(article["url"])
            for article in articles
            if article.get("url")
        })

        for source in available_sources:
            key = f"source_{source}"

            if key not in st.session_state:
                st.session_state[key] = True

        selected_sources = [
            source
            for source in available_sources
            if st.session_state[f"source_{source}"]
        ]

        with col2:
            st.markdown("Selected sources")

            with st.popover(
                f"{len(selected_sources)} of {len(available_sources)} sources selected",
                use_container_width=True,
            ):

                button_col1, button_col2 = st.columns(2)

                with button_col1:
                    st.button(
                        "Select all",
                        use_container_width=True,
                        on_click=set_all_sources,
                        args=(available_sources, True),
                    )

                with button_col2:
                    st.button(
                        "Clear all",
                        use_container_width=True,
                        on_click=set_all_sources,
                        args=(available_sources, False),
                    )

                for source in available_sources:
                    st.checkbox(
                        source,
                        key=f"source_{source}",
                    )

        filtered_articles = [
            article
            for article in time_filtered
            if get_source_name(article.get("url", ""))
            in selected_sources
        ]
        st.metric("Articles in selected period", len(filtered_articles))

        st.subheader("Articles by news source")

        source_view = st.segmented_control(
            "Visualization",
            options=["Bar chart", "Over time"],
            default="Bar chart",
            key="source_view",
        )

        if source_view == "Over time":
            timeline_data = count_articles_over_time(filtered_articles)

            if timeline_data:
                display_source_timeline(timeline_data)
            else:
                st.info("No articles found for the selected period.")

        else:
            source_counts = count_articles_by_source(
                article["url"] for article in filtered_articles if article.get("url")
            )
            if source_counts:
                display_chart(
                    source_counts,
                    category="Source",
                    value="Articles",
                    horizontal=True,
                )
            else:
                st.info("No articles found for this selection.")


        view = st.segmented_control(
            "How to show mentions",
            options=["Bar chart", "Tag cloud", "Animated tag cloud", "WordStream"],
            default="Bar chart",
            key="entity_view",
        )

        failed_extractions = 0

        def count_extraction_failure():
            nonlocal failed_extractions
            failed_extractions += 1

        if view == "WordStream":
            st.subheader("WordStream")
            stream_data = build_wordstream(
                filtered_articles,
                hours=hours,
                now=now,
                on_extraction_failure=count_extraction_failure,
            )
            if stream_data["names"]:
                display_wordstream(stream_data)
            elif not filtered_articles:
                st.info("No articles to show for your selection.")
            elif hours is None and not stream_data["periods"]:
                st.info("No complete seven-day period to show for your selection.")
            else:
                st.info("No mentions to show for your selection.")

        elif view == "Animated tag cloud":
            animation_data = count_entities_over_time(
                filtered_articles,
                on_extraction_failure=count_extraction_failure,
            )

            if animation_data:
                display_animated_tagcloud(animation_data)
            else:
                st.subheader("Animated tag cloud")
                if filtered_articles:
                    st.info("No publication dates to show for your selection.")
                else:
                    st.info("No articles to show for your selection.")

        else:
            st.subheader("Most mentioned entities and topics")
            st.caption("Mentions of people, organizations, places and predefined topics in article text.")
            entity_counts = get_most_common_entities(
                filtered_articles,
                limit=20,
                on_extraction_failure=count_extraction_failure,
            )

            if entity_counts:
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


        if failed_extractions:
            st.warning(
                "Entity results are incomplete. Entity extraction failed for "
                f"{failed_extractions} of the selected articles."
            )

        st.subheader("Topic evolution over time")

        keyword = st.text_input(
            "Search for a topic or keyword",
            placeholder="e.g. climate change, inflation, Trump",
        )

        if keyword.strip():
            topic_data = count_topic_over_time(
                filtered_articles, keyword
            )

            if topic_data:
                total_mentions, sources_mentioning, percentage = summarize_keyword_activity(
                    topic_data, len(filtered_articles)
                )

                col1, col2, col3 = st.columns(3)

                with col1:
                    st.metric(
                        "Articles mentioning topic",
                        total_mentions,
                    )

                with col2:
                    st.metric(
                        "News sources",
                        sources_mentioning,
                    )

                with col3:
                    st.metric(
                        "Share of articles",
                        f"{percentage:.1f}%",
                    )

                display_keyword_timeline(topic_data)
            else:
                st.info("No articles found mentioning this topic.")

    except Exception as error:
        st.error(f"Could not load dashboard: {error}")

if __name__ == "__main__":
    main()