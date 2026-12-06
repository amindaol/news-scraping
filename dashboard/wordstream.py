import json

import streamlit.components.v1 as components


def display_wordstream(data):
    """Render an interactive streamgraph with labels inside prominent bands."""
    data_json = json.dumps(data).replace("<", "\\u003c")
    html = """
    <meta charset="utf-8">
    <style>
        body { margin: 0; padding: 2px 6px 6px; color: #233346; font: 14px system-ui, sans-serif; }
        p { margin: 0; }
        .intro { color: #536375; }
        #stream { display: block; width: 100%; touch-action: pan-y; }
        .axis { color: #536375; font-size: 11px; }
        .axis line, .axis path { stroke: #cbd6df; }
        .band { stroke: white; stroke-width: 0.6px; }
        .band-label { fill: white; font-weight: 650; pointer-events: none; }
        .cursor { stroke: #243648; stroke-width: 1.2px; stroke-dasharray: 4 3; pointer-events: none; }
        #period { font-weight: 650; }
        #mention { overflow-wrap: anywhere; color: #35485c; }
        #readout { display: flex; flex-wrap: wrap; gap: 2px 12px; min-height: 2.8em; margin: 0 0 4px; }
        #topics { display: flex; gap: 3px 12px; flex-wrap: wrap; }
        #topics button {
            display: inline-flex; gap: 6px; align-items: baseline; min-width: 0; max-width: 100%;
            padding: 2px 0; border: 0; background: transparent; color: inherit; font: inherit;
            text-align: left; cursor: pointer;
        }
        #topics button > span:last-child {
            overflow: hidden; white-space: nowrap; text-overflow: ellipsis;
        }
        #topics button[aria-pressed="true"] { font-weight: 700; }
        .swatch { width: .65em; height: .65em; border-radius: 2px; flex: none; }
        :focus-visible { outline: 2px solid #255b82; outline-offset: -2px; }
        .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
        @media (max-width: 520px) {
            #readout { display: block; }
            #topics { gap: 3px 10px; }
            #topics button { font-size: 13px; }
        }
    </style>
    <p class="intro" id="intro"></p>
    <p id="keys" class="sr-only">Use the left and right arrow keys to change dates, and up or down to switch words.</p>
    <svg id="stream" role="group" tabindex="0" aria-label="WordStream timeline" aria-describedby="keys"></svg>
    <div id="readout" aria-live="polite">
        <time id="period"></time>
        <span id="mention">Loading the chart…</span>
    </div>
    <div id="topics" role="group" aria-label="Choose a word"></div>

    <script src="https://cdn.jsdelivr.net/npm/d3@7/dist/d3.min.js"></script>
    <script>
    const data = __DATA__;
    const mention = document.getElementById("mention");

    if (typeof d3 === "undefined" || !d3.stack || !d3.area) {
        mention.textContent = "The chart could not load. Please try again.";
    } else {
        const {names, periods, interval} = data;
        const dates = periods.map(period => new Date(period.date));
        const dateFormat = new Intl.DateTimeFormat("en-GB", {dateStyle: "long", timeZone: "UTC"});
        const timeFormat = new Intl.DateTimeFormat("en-GB", {
            dateStyle: "medium", timeStyle: "medium", timeZone: "UTC",
        });
        const intervalLabel = {
            rolling: "Seven-day rolling totals", daily: "Daily totals (UTC)",
            hourly: "Hourly totals (UTC)", ten_minutes: "10-minute totals (UTC)",
        };
        document.getElementById("intro").textContent =
            intervalLabel[interval] + " · thicker bands mean more mentions.";
        const countFormat = new Intl.NumberFormat("en-GB");
        const colors = ["#245e85", "#8d4774", "#376b57", "#885026",
                        "#5d508e", "#326877", "#944a43", "#526743"];
        const svg = d3.select("#stream");
        const measure = document.createElement("canvas").getContext("2d");
        const legend = d3.select("#topics").selectAll("button")
            .data(names).join("button").attr("type", "button").attr("title", name => name);
        legend.append("span").attr("class", "swatch").attr("aria-hidden", "true")
            .style("background", (_, index) => colors[index]);
        legend.append("span").text(name => name);

        let selectedPeriod = periods.length - 1;
        let selectedWord = periods[selectedPeriod].counts.indexOf(d3.max(periods[selectedPeriod].counts));
        let width;
        let updateChart;

        function select(index, word) {
            const period = periods[index];
            const largest = d3.max(period.counts);
            if (word === null && largest > 0) word = period.counts.indexOf(largest);
            selectedPeriod = index;
            selectedWord = word;
            const date = dates[index];
            const dateLabel = document.getElementById("period");
            dateLabel.dateTime = period.date;
            if (interval === "rolling") {
                dateLabel.textContent = dateFormat.formatRange(new Date(period.start_date), date);
            } else {
                const end = new Date(period.end_date);
                const fullDay = interval === "daily" && end - date === 24 * 60 * 60 * 1000;
                dateLabel.textContent = fullDay ? dateFormat.format(date) : timeFormat.formatRange(date, end) + " UTC";
            }
            if (!period.article_count) {
                mention.textContent = "No articles in this period.";
            } else if (word === null) {
                mention.textContent = "No mentions for the words shown.";
            } else {
                const count = period.counts[word];
                mention.textContent = names[word] + " · " + countFormat.format(count) +
                    (count === 1 ? " mention" : " mentions");
            }
            legend.attr("aria-pressed", (_, index) => index === selectedWord);
            if (updateChart) updateChart();
        }

        legend.on("click", (_, name) => select(selectedPeriod, names.indexOf(name)));
        svg.on("keydown", event => {
            if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
                const step = event.key === "ArrowLeft" ? -1 : 1;
                const index = Math.max(0, Math.min(periods.length - 1, selectedPeriod + step));
                select(index, selectedWord);
            } else if (event.key === "ArrowUp" || event.key === "ArrowDown") {
                const step = event.key === "ArrowUp" ? -1 : 1;
                const word = selectedWord === null ? 0 : (selectedWord + step + names.length) % names.length;
                select(selectedPeriod, word);
            } else {
                return;
            }
            event.preventDefault();
        });

        function draw() {
            const nextWidth = Math.round(svg.node().getBoundingClientRect().width);
            if (!nextWidth || width === nextWidth) return;
            width = nextWidth;
            const height = width < 520 ? 300 : 360;
            const left = 10;
            const right = width - 10;
            const top = 12;
            const bottom = height - 31;
            svg.attr("viewBox", `0 0 ${width} ${height}`).attr("height", height);
            svg.selectAll("*").remove();

            const samples = periods.map((period, index) => ({...period, time: dates[index]}));
            const single = samples.length === 1;

            const x = d3.scaleUtc().domain(d3.extent(samples, sample => sample.time)).range([left, right]);
            const layers = d3.stack().keys(d3.range(names.length))
                .value((period, word) => period.counts[word])
                .order(d3.stackOrderInsideOut).offset(d3.stackOffsetSilhouette)(samples);
            const y = d3.scaleLinear()
                .domain([d3.min(layers, layer => d3.min(layer, point => point[0])),
                         d3.max(layers, layer => d3.max(layer, point => point[1]))])
                .range([bottom, top]);
            const area = d3.area().curve(d3.curveBumpX)
                .x(point => x(point.data.time)).y0(point => y(point[0])).y1(point => y(point[1]));
            function singleBand(layer) {
                const center = x(dates[0]);
                const [base, upper] = layer[0];
                return `M${center - 18},${y(upper)}h36V${y(base)}h-36Z`;
            }
            const bands = svg.append("g").selectAll("path").data(layers).join("path")
                .attr("class", "band").attr("fill", layer => colors[layer.key]).attr("d", single ? singleBand : area);

            const positions = samples.map(sample => x(sample.time));
            const anchors = positions.flatMap((position, index) => {
                if (!index) return [position];
                const previous = positions[index - 1];
                return [.25, .5, .75, 1].map(fraction => previous + fraction * (position - previous));
            });

            function boundsAt(layer, position) {
                const index = Math.max(0, Math.min(layer.length - 2, d3.bisectRight(positions, position) - 1));
                const fraction = (position - positions[index]) / (positions[index + 1] - positions[index]);
                let low = 0;
                let high = 1;
                // Invert the horizontal cubic used by curveBumpX.
                for (let step = 0; step < 12; step++) {
                    const t = (low + high) / 2;
                    if (t * (1.5 + t * (t - 1.5)) < fraction) low = t;
                    else high = t;
                }
                const t = (low + high) / 2;
                const weight = t * t * (3 - 2 * t);
                const [base, upper] = layer[index];
                const [nextBase, nextUpper] = layer[index + 1];
                return [y(upper + (nextUpper - upper) * weight), y(base + (nextBase - base) * weight)];
            }

            function labelFor(layer) {
                const candidates = anchors.map(position => {
                    const [upper, lower] = boundsAt(layer, position);
                    return {position, thickness: lower - upper};
                }).sort((a, b) => b.thickness - a.thickness);
                for (const {position, thickness} of candidates) {
                    if (thickness < 19) break;
                    const size = Math.min(19, Math.max(11, Math.floor(thickness / 3)));
                    const maxWidth = Math.min(180, (right - left) * .46);
                    measure.font = `650 ${size}px system-ui`;
                    const name = names[layer.key];
                    let text = name;
                    if (measure.measureText(text).width > maxWidth) {
                        const letters = Array.from(text);
                        while (measure.measureText(letters.join("") + "…").width > maxWidth) letters.pop();
                        text = letters.join("").trimEnd() + "…";
                    }
                    const half = measure.measureText(text).width / 2 + 5;
                    const center = Math.max(left + half, Math.min(right - half, position));
                    const start = center - half;
                    const end = center + half;
                    const bounds = [boundsAt(layer, start), boundsAt(layer, end)];
                    for (let index = d3.bisectRight(positions, start); positions[index] < end; index++) {
                        bounds.push([y(layer[index][1]), y(layer[index][0])]);
                    }
                    const upper = d3.max(bounds, point => point[0]);
                    const lower = d3.min(bounds, point => point[1]);
                    if (lower - upper >= size + 8) return {text, x: center, y: (upper + lower) / 2, size};
                }
                return null;
            }

            svg.append("g").attr("aria-hidden", "true").selectAll("text")
                .data(single ? [] : layers.map(labelFor).filter(Boolean)).join("text")
                .attr("class", "band-label").attr("x", label => label.x).attr("y", label => label.y)
                .attr("font-size", label => label.size).attr("dy", ".35em")
                .attr("text-anchor", "middle").text(label => label.text);

            const tickCount = Math.min(dates.length, Math.max(2, Math.floor(width / 105)));
            const ticks = Array.from({length: tickCount}, (_, index) =>
                dates[Math.round(index * (dates.length - 1) / Math.max(1, tickCount - 1))]);
            const intraday = interval === "hourly" || interval === "ten_minutes";
            const spansDays = dates[0].toISOString().slice(0, 10) !== dates.at(-1).toISOString().slice(0, 10);
            const spansYears = dates[0].getUTCFullYear() !== dates.at(-1).getUTCFullYear();
            const tickFormat = intraday ? (spansDays ? "%-d %b %H:%M" : "%H:%M")
                : (spansYears ? "%-d %b %Y" : "%-d %b");
            const axis = d3.axisBottom(x).tickValues(ticks).tickSizeOuter(0)
                .tickFormat(d3.utcFormat(tickFormat));
            svg.append("g").attr("class", "axis").attr("transform", `translate(0,${bottom})`).call(axis)
                .selectAll(".tick text").attr("text-anchor", day =>
                    x(day) < left + 18 ? "start" : x(day) > right - 18 ? "end" : "middle");

            const cursor = svg.append("line").attr("class", "cursor").attr("y1", top).attr("y2", bottom);
            updateChart = () => {
                const position = x(dates[selectedPeriod]);
                cursor.attr("x1", position).attr("x2", position);
                bands.attr("opacity", layer => selectedWord === null || layer.key === selectedWord ? 1 : .72);
            };
            updateChart();

            svg.append("rect").attr("class", "plot-target").attr("fill", "transparent")
                .attr("x", left).attr("y", top).attr("width", right - left).attr("height", bottom - top)
                .on("pointermove pointerdown", event => {
                    const [horizontal, vertical] = d3.pointer(event, svg.node());
                    const index = d3.bisectCenter(dates, x.invert(horizontal));
                    const heightValue = y.invert(vertical);
                    const band = layers.find(layer => {
                        const [base, upper] = layer[index];
                        return upper > base && heightValue >= base && heightValue <= upper;
                    });
                    const counts = periods[index].counts;
                    const strongest = d3.max(counts);
                    const word = band?.key ?? (strongest > 0 ? counts.indexOf(strongest) : null);
                    if (index !== selectedPeriod || word !== selectedWord) select(index, word);
                });
        }

        select(selectedPeriod, selectedWord);
        draw();
        new ResizeObserver(draw).observe(svg.node());
    }
    </script>
    """
    components.html(html.replace("__DATA__", data_json), height=510, scrolling=True)
