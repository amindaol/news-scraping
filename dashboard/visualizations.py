
import json
import streamlit.components.v1 as components


def display_animated_tagcloud(data):
    """Animated Ocean tag cloud with fixed word positions."""
    if not data:
        return

    data_json = json.dumps(data).replace("<", "\\u003c")

    html = """
    <style>
        body {
            margin: 0;
            font-family: Arial, sans-serif;
        }
        #cloud {
            width: 100%;
            height: 420px;
            display: block;
        }
        #controls {
            display: flex;
            align-items: center;
            gap: 14px;
            padding: 8px 12px;
        }
        #play {
            padding: 8px 16px;
            border: 1px solid #ddd;
            border-radius: 8px;
            background: white;
            cursor: pointer;
        }
        #timeline {
            flex: 1;
            accent-color: #276B82;
        }
        #date {
            min-width: 95px;
            color: #666;
            font-size: 14px;
        }
        #status {
            color: #666;
            font-size: 13px;
            text-align: center;
        }
    </style>

    <svg id="cloud" viewBox="0 0 900 420"></svg>

    <div id="controls">
        <button id="play">▶ Play</button>
        <input id="timeline" type="range" min="0" value="0">
        <span id="date"></span>
    </div>
    <div id="status">Loading word cloud...</div>

    <script src="https://cdn.jsdelivr.net/npm/d3@7/dist/d3.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/d3-cloud@1/build/d3.layout.cloud.js"></script>

    <script>
    const data = __DATA__;
    const status = document.getElementById("status");
    const timeline = document.getElementById("timeline");
    const dateLabel = document.getElementById("date");
    const playButton = document.getElementById("play");

    if (typeof d3 === "undefined" ||
        !d3.layout || !d3.layout.cloud) {
        status.textContent = "Could not load D3 libraries.";
    } else {
        const width = 900;
        const height = 420;

        const ocean = [
            "#17324D", "#245A73", "#287F8C",
            "#389E9D", "#67B7B0"
        ];

        const svg = d3.select("#cloud");
        const group = svg.append("g")
            .attr("transform", `translate(${width/2},${height/2})`);

        const cloudGroup = group.append("g");
        // Use total frequency to choose recurring words.
        const totals = new Map();
        const maximums = new Map();

        data.forEach(day => {
            day.words.forEach(word => {
                totals.set(
                    word.text,
                    (totals.get(word.text) || 0) + word.value
                );
                maximums.set(
                    word.text,
                    Math.max(maximums.get(word.text) || 0, word.value)
                );
            });
        });

        const selectedWords = [...totals.entries()]
            .sort((a, b) => b[1] - a[1])
            .slice(0, 60)
            .map(([text]) => ({
                text,
                value: maximums.get(text)
            }));

        const wordOrder = new Map(
            [...totals.entries()]
                .sort((a, b) => b[1] - a[1])
                .map(([text], index) => [text, index])
        );

        const maxValue = d3.max(
            selectedWords, d => d.value
        ) || 1;

        const fontSize = d3.scaleSqrt()
            .domain([0, maxValue])
            .range([0, 75]);

        timeline.max = Math.max(0, data.length - 1);

        let current = 0;
        let timer = null;
        let labels = null;
        let cameraLocked = false;

        function render(index) {
    if (!data[index]) return;

    current = index;
    timeline.value = index;
    dateLabel.textContent = data[index].date;

    const words = data[index].words
        .slice()
        .sort((a, b) => b.value - a.value)
        .slice(0, 25);

    const dailyRanks = new Map(
        words.map((word, i) => [word.text, i])
    );

    words.sort((a, b) =>
        (wordOrder.get(a.text) ?? Infinity) -
        (wordOrder.get(b.text) ?? Infinity)
    );

    if (!words.length) return;

    const sizeScale = d3.scaleLinear()
    .domain([0, 24])
    .range([75, 22]);

    let seed = 12345;

    function seededRandom() {
        seed = (seed * 16807) % 2147483647;
        return (seed - 1) / 2147483646;
    }

    d3.layout.cloud()
        .size([width - 40, height - 30])
        .words(words.map((word, i) => ({
            text: word.text,
            value: word.value,
            size: sizeScale(dailyRanks.get(word.text))
        })))
        .padding(5)
        .random(seededRandom)
        .rotate(() => 0)
        .font("Arial")
        .fontSize(d => d.size)
        .on("end", positionedWords => {
            if (!positionedWords.length) return;

            const left = d3.min(positionedWords, d => d.x - d.width / 2);
            const right = d3.max(positionedWords, d => d.x + d.width / 2);
            const top = d3.min(positionedWords, d => d.y - d.height / 2);
            const bottom = d3.max(positionedWords, d => d.y + d.height / 2);

            const cloudWidth = right - left;
            const cloudHeight = bottom - top;

            const scale = Math.min(
                1.8,
                760 / Math.max(cloudWidth, 1),
                330 / Math.max(cloudHeight, 1)
            );

            const centerX = (left + right) / 2;
            const centerY = (top + bottom) / 2;

            if (!cameraLocked) {
                cloudGroup.attr(
                    "transform",
                    `scale(${scale}) translate(${-centerX},${-centerY})`
                );
                cameraLocked = true;
            }
            const updated = cloudGroup.selectAll("text")
                .data(positionedWords, d => d.text);

            updated.exit()
                .transition()
                .duration(500)
                .style("opacity", 0)
                .remove();

            const entering = updated.enter()
                .append("text")
                .attr("text-anchor", "middle")
                .attr("font-family", "Arial, sans-serif")
                .attr("font-weight", "500")
                .attr("fill", (d, i) => ocean[i % ocean.length])
                .style("opacity", 0)
                .text(d => d.text);

            entering.merge(updated)
                .interrupt()
                .transition()
                .duration(2600)
                .ease(d3.easeSinInOut)
                .attr("transform", d =>
                    `translate(${d.x},${d.y})`
                )
                .style("font-size", d => `${d.size}px`)
                .style("opacity", 1);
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

            if (current >= data.length - 1) {
                render(0);
            }

            playButton.textContent = "⏸ Pause";

            timer = setInterval(() => {
                if (current >= data.length - 1) {
                    pause();
                    return;
                }
                render(current + 1);
            }, 3300);
        });

        timeline.addEventListener("input", event => {
            pause();
            render(Number(event.target.value));
        });

        if (!data.length) {
            status.textContent = "No words available.";
        } else {
            status.textContent = "";
            render(0);
        }
    }
    </script>
    """

    html = html.replace("__DATA__", data_json)
    components.html(html, height=490)
