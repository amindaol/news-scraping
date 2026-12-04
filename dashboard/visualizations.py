import json

import streamlit.components.v1 as components


def display_animated_tagcloud(data):
    """Show the most-mentioned words and changes between seven-day periods."""
    if not data:
        return

    data_json = json.dumps(data).replace("<", "\\u003c")
    html = """
    <style>
        :root {
            font-family: system-ui, sans-serif;
            color: #172331;
            --more: #167043;
            --less: #ab323e;
            --same: #53606d;
        }
        body { margin: 0; padding: 2px 4px 6px; }
        h1, h2, p { margin: 0; }
        h1 { font-size: clamp(24px, 4vw, 32px); }
        h2 { font-size: 15px; }
        p { line-height: 1.45; }
        .intro, .empty, .detail, .chart-help { color: #53606d; }
        .intro { margin-top: 4px; font-size: 14px; }
        .period { margin-top: 8px; font-size: 19px; font-weight: 650; }
        .legend {
            display: flex;
            flex-wrap: wrap;
            gap: 2px 12px;
            margin: 4px 0 0;
            padding: 0;
            list-style: none;
            font-size: 13px;
        }
        .legend li { display: flex; gap: 6px; align-items: baseline; }
        .more { color: var(--more); }
        .less { color: var(--less); }
        .same { color: var(--same); }
        .uncompared { color: #172331; }
        .panels {
            display: grid;
            grid-template-columns: minmax(0, 1fr) minmax(0, 4fr) minmax(0, 1fr);
            gap: 10px;
            align-items: start;
        }
        .panel { min-width: 0; }
        .panel p { margin: 2px 0 4px; font-size: 13px; }
        .comparison-list {
            margin: 6px 0 0;
            padding: 0;
            list-style: none;
            max-height: 260px;
            overflow: auto;
        }
        .comparison-list:empty { display: none; }
        .comparison-list li { padding: 1px 0; }
        .word-detail { display: none; margin: 0 3px 4px; font-size: 13px; overflow-wrap: anywhere; }
        .comparison-list li:hover .word-detail,
        .comparison-list li:focus-within .word-detail { display: block; }
        .comparison-list button {
            display: block;
            padding: 4px 3px;
            border: 0;
            background: none;
            font: inherit;
            font-size: 14px;
            font-weight: 600;
            text-align: left;
            overflow-wrap: anywhere;
            cursor: pointer;
        }
        #cloud { display: block; width: 100%; aspect-ratio: 900 / 440; }
        #cloud text { fill: currentColor; cursor: pointer; }
        #cloud text:focus-visible { text-decoration: underline; }
        :focus-visible { outline: 2px solid #245a73; outline-offset: 2px; }
        .panel .detail { margin: 2px 0 0; overflow-wrap: anywhere; }
        .detail:empty { display: none; }
        .chart-help { margin-top: 8px; font-size: 13px; }
        .chart-help summary { cursor: pointer; }
        .chart-help p { margin-top: 4px; }
        .chart-help:not([open]) > p { display: none; }
        #controls {
            display: flex;
            align-items: center;
            gap: 12px;
            margin: 0 0 4px;
            font-size: 14px;
        }
        #play {
            padding: 7px 12px;
            border: 1px solid #c9d3dc;
            border-radius: 8px;
            background: white;
            color: inherit;
            font: inherit;
            cursor: pointer;
        }
        #timeline { flex: 1; min-width: 0; accent-color: #276b82; }
        #status { margin-top: 4px; font-size: 14px; }
        #status:empty { display: none; }
        #cloud[hidden] { display: none; }
        @media (max-width: 780px) {
            .panels { grid-template-columns: repeat(2, minmax(0, 1fr)); }
            .centre { grid-column: 1 / -1; grid-row: 1; }
            .comparison-list { max-height: 190px; }
        }
        @media (max-width: 440px) {
            .panels { grid-template-columns: minmax(0, 1fr); gap: 8px; }
            .centre { grid-column: 1; }
        }
    </style>

    <header>
        <h1>What's making headlines?</h1>
        <p class="intro">People, places, organisations and topics most mentioned in your selected news sources.</p>
        <p class="period" id="period"></p>
    </header>

    <div id="controls">
        <button id="play" type="button">▶ Play</button>
        <label for="timeline">Choose a period</label>
        <input id="timeline" type="range" min="0" value="0" aria-describedby="timeline-help">
    </div>

    <div class="panels">
        <section class="panel" aria-labelledby="dropped-heading">
            <h2 id="dropped-heading">Left top 25</h2>
            <p class="empty" id="dropped-empty"></p>
            <ul class="comparison-list" id="dropped"></ul>
        </section>

        <section class="panel centre" aria-label="Top 25 mentions">
            <p class="empty" id="cloud-empty" hidden></p>
            <svg id="cloud" viewBox="0 0 900 440" aria-label="Animated word cloud"></svg>
            <p class="detail" id="detail" aria-live="polite"></p>
            <p class="intro">Bigger words had more mentions.</p>
            <ul class="legend" aria-label="Changes in attention">
                <li><b class="more" aria-hidden="true">↑</b> Getting more attention</li>
                <li><b class="less" aria-hidden="true">↓</b> Getting less attention</li>
                <li><b class="same" aria-hidden="true">●</b> Stable attention</li>
            </ul>
        </section>

        <section class="panel" aria-labelledby="entered-heading">
            <h2 id="entered-heading">New in top 25</h2>
            <p class="empty" id="entered-empty"></p>
            <ul class="comparison-list" id="entered"></ul>
        </section>
    </div>

    <details class="chart-help">
        <summary>How to read this chart</summary>
        <p id="timeline-help">Each view covers seven days. Each step shifts the period by one day. The date and source filters set which articles are included.</p>
        <p id="comparison"></p>
        <p>Colours compare mentions per 100 articles. Changes of 5% or less are stable. Hover over or focus a word to see its counts and rates.</p>
        <p>The side lists compare the top 25 with the previous period. Words that left the list may still be in the news.</p>
    </details>

    <p id="status" role="status">Loading the word cloud…</p>

    <script src="https://cdn.jsdelivr.net/npm/d3@7/dist/d3.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/d3-cloud@1/build/d3.layout.cloud.js"></script>
    <script>
    const frames = __DATA__;
    const status = document.getElementById("status");
    const timeline = document.getElementById("timeline");
    const playButton = document.getElementById("play");
    const dateFormat = new Intl.DateTimeFormat("en-GB", {dateStyle: "long", timeZone: "UTC"});
    const countFormat = new Intl.NumberFormat("en-GB");
    const detail = document.getElementById("detail");
    const rateFormat = new Intl.NumberFormat("en-GB", {maximumFractionDigits: 2});

    function rangeLabel(frame) {
        const start = new Date(frame.start_date + "T00:00:00Z");
        const end = new Date(frame.date + "T00:00:00Z");
        return dateFormat.formatRange(start, end);
    }

    function changeClass(word) {
        return word.attention || "uncompared";
    }

    function mentionsAndRate(mentions, articles) {
        const label = mentions === 1 ? "mention" : "mentions";
        const count = countFormat.format(mentions) + " " + label;
        if (!articles) return count + " · no articles to calculate a rate";
        const rate = rateFormat.format(100 * mentions / articles);
        const approximation = (10000 * mentions) % articles === 0 ? "" : "about ";
        return count + " in " + countFormat.format(articles) +
            (articles === 1 ? " article" : " articles") + " (" + approximation + rate + " per 100)";
    }

    function describe(word, frame, previous) {
        const now = mentionsAndRate(word.value, frame.article_count);
        if (!previous) return word.text + ": " + now + " · no earlier period to compare";
        const before = mentionsAndRate(word.previous_value, previous.article_count);
        const comparison = word.attention === null ? " No rate comparison." : "";
        return word.text + " — Now: " + now + ". Before: " + before + "." + comparison;
    }

    function wordButton(word, description) {
        const element = document.createElement("button");
        element.type = "button";
        element.className = changeClass(word);
        element.textContent = word.text;
        element.setAttribute("aria-label", description);
        element.addEventListener("pointerenter", () => { detail.textContent = description; });
        element.addEventListener("focus", () => { detail.textContent = description; });
        element.addEventListener("click", () => { detail.textContent = description; });
        element.addEventListener("pointerleave", () => {
            if (document.activeElement !== element) detail.textContent = "";
        });
        element.addEventListener("blur", () => { detail.textContent = ""; });
        return element;
    }

    function updateList(id, words, emptyMessage, describeWord) {
        const list = document.getElementById(id);
        list.replaceChildren(...words.map(word => {
            const item = document.createElement("li");
            const info = document.createElement("span");
            info.className = "word-detail";
            info.setAttribute("aria-hidden", "true");
            const description = describeWord(word);
            info.textContent = description;
            item.append(wordButton(word, description), info);
            return item;
        }));
        document.getElementById(id + "-empty").textContent = words.length ? "" : emptyMessage;
    }

    if (typeof d3 === "undefined" || !d3.select || !d3.layout || !d3.layout.cloud) {
        status.textContent = "The word cloud could not load. Please try again.";
        playButton.disabled = timeline.disabled = true;
    } else {
        const svg = d3.select("#cloud");
        const cloud = svg.append("g");
        const narrow = window.matchMedia("(max-width: 560px)");
        const largestCount = d3.max(frames, frame => d3.max(frame.words, word => word.value));
        const fontSize = d3.scaleSqrt().domain([0, largestCount || 1]).range([25, 57]);
        const labelMeasure = document.createElement("canvas").getContext("2d");
        const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        let current = 0;
        let timer = null;
        let layout = null;

        function cloudLabel(text, size, maxWidth) {
            labelMeasure.font = `500 ${size}px Arial`;
            if (labelMeasure.measureText(text).width <= maxWidth) return text;
            const characters = Array.from(text);
            while (labelMeasure.measureText(characters.join("") + "…").width > maxWidth) {
                characters.pop();
            }
            return characters.join("").trimEnd() + "…";
        }

        function fitInRows(words, width, height) {
            // A dense period still gets a place for every word at the shared font sizes.
            const columns = Math.ceil(Math.sqrt(words.length));
            const rows = Math.ceil(words.length / columns);
            const cellWidth = (width - 16) / columns;
            const cellHeight = (height - 20) / rows;
            return words.map((word, index) => {
                const size = Math.round(fontSize(word.value));
                const column = index % columns;
                const row = Math.floor(index / columns);
                const rowLength = Math.min(columns, words.length - row * columns);
                return {
                    ...word,
                    size,
                    label: cloudLabel(word.text, size, cellWidth - 8),
                    x: (column - (rowLength - 1) / 2) * cellWidth,
                    y: (row - (rows - 1) / 2) * cellHeight + size / 3,
                };
            });
        }

        function render(index) {
            const frame = frames[index];
            if (!frame) return;

            if (layout) layout.stop();
            current = index;
            timeline.value = index;
            const range = rangeLabel(frame);
            const previous = frames[index - 1];
            timeline.setAttribute("aria-valuetext", range);
            document.getElementById("period").textContent = range;
            document.getElementById("comparison").textContent = previous
                ? "Compared with " + rangeLabel(previous)
                : "No earlier period to compare.";
            const emptyList = previous ? "None" : "—";
            const describeWord = word => describe(word, frame, previous);
            updateList("dropped", frame.dropped, emptyList, describeWord);
            updateList("entered", frame.words.filter(word => word.entered), emptyList, describeWord);
            detail.textContent = "";
            const empty = document.getElementById("cloud-empty");
            empty.hidden = frame.words.length > 0;
            empty.textContent = frame.article_count
                ? "There are articles in this period, but no mentions to show."
                : "No articles in this period.";
            svg.attr("hidden", frame.words.length ? null : "");

            const width = narrow.matches ? 640 : 960;
            const height = narrow.matches ? 620 : 460;
            svg.attr("viewBox", `0 0 ${width} ${height}`).style("aspect-ratio", `${width} / ${height}`);
            cloud.attr("transform", `translate(${width / 2},${height / 2})`);

            let seed = 12345;
            function seededRandom() {
                seed = (seed * 16807) % 2147483647;
                return (seed - 1) / 2147483646;
            }

            layout = d3.layout.cloud()
                .size([width - 16, height - 24])
                .words(frame.words.map(word => {
                    const size = Math.round(fontSize(word.value));
                    return {...word, fullText: word.text, size, label: cloudLabel(word.text, size, width / 2)};
                }))
                .text(word => word.label)
                .font("Arial")
                .fontWeight(500)
                .fontSize(word => word.size)
                .padding(3)
                .random(seededRandom)
                .rotate(() => 0)
                .on("end", positioned => {
                    positioned.forEach(word => { word.text = word.fullText; });
                    if (positioned.length < frame.words.length) {
                        positioned = fitInRows(frame.words, width, height);
                    }
                    const labels = cloud.selectAll("text").data(positioned, word => word.text);
                    labels.exit().interrupt().attr("tabindex", -1).attr("aria-hidden", "true")
                        .transition().duration(reducedMotion ? 0 : 500).style("opacity", 0).remove();

                    const entered = labels.enter().append("text")
                        .attr("text-anchor", "middle")
                        .attr("font-family", "Arial, sans-serif")
                        .attr("font-weight", 500)
                        .style("opacity", 0);

                    const visible = entered.merge(labels).interrupt()
                        .attr("tabindex", 0)
                        .attr("aria-hidden", null)
                        .attr("class", changeClass)
                        .attr("aria-label", describeWord)
                        .text(word => word.label)
                        .on("pointerenter focus click", (_, word) => { detail.textContent = describeWord(word); })
                        .on("pointerleave blur", event => {
                            if (event.type === "blur" || document.activeElement !== event.currentTarget) {
                                detail.textContent = "";
                            }
                        });

                    visible.transition().duration(reducedMotion ? 0 : 2600).ease(d3.easeSinInOut)
                        .attr("transform", word => `translate(${word.x},${word.y})`)
                        .style("font-size", word => `${word.size}px`)
                        .style("opacity", 1);
                    visible.filter(function() { return this === document.activeElement; })
                        .each(word => { detail.textContent = describeWord(word); });
                })
                .start();
        }

        function pause() {
            if (timer !== null) {
                clearInterval(timer);
                timer = null;
            }
            playButton.textContent = "▶ Play";
        }

        playButton.addEventListener("click", () => {
            if (timer !== null) {
                pause();
                return;
            }
            if (current >= frames.length - 1) render(0);
            playButton.textContent = "⏸ Pause";
            timer = setInterval(() => {
                if (current >= frames.length - 1) pause();
                else render(current + 1);
            }, 3300);
        });

        timeline.addEventListener("input", event => {
            pause();
            render(Number(event.target.value));
        });
        narrow.addEventListener("change", () => render(current));

        timeline.max = frames.length - 1;
        playButton.disabled = timeline.disabled = frames.length < 2;
        status.textContent = "";
        render(0);
    }
    </script>
    """
    components.html(html.replace("__DATA__", data_json), height=680, scrolling=True)
