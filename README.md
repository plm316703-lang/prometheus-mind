![PROMETHEUS](docs/assets/prometheus.svg)

<p align="center">
  <strong>You solved it with AI. Can you solve it again without AI?</strong><br>
  English · <a href="README.ko.md">한국어</a>
</p>

**PROMETHEUS starts with a coding practice tool.** Its longer-term goal is to preserve knowledge and practical skills so that others can learn from earlier attempts, including the ones that failed, and try a new approach.

## The first step · v0.1 in development

Take the [first Python exercise](cases/review-today.json). Yesterday you missed a review. Should it still appear on today's list? Explain your choice, open a hint if you need one, then turn your rule into Python and run it. Try again **1, 3 and 7 days later** without AI. Compare what you did on your own with the help you needed the first time.

The Python engine records which hints you opened, saves your results locally and calculates when to review. The first case uses prepared hints. You can run the tests today. The local API and web interface are still ahead.

## Where this can lead

| Stage | Goal |
| --- | --- |
| In place | A first public coding exercise, local learning records and spaced review |
| Next for v0.1 | Connect the Python engine to a React and TypeScript interface through a local FastAPI server. Try the full learning cycle for a week. |
| Future experiments | Explore AI feedback, research paper search and an installer with an option to run AI locally. |
| Long-term vision | Build a shared library of attempts, evidence and open questions. People choose what to publish so others can repeat an experiment or take it further. |

The project serves the public interest. You own your learning records and they stay on your computer. See the [charter](CHARTER.md) and [the reasoning behind the first step](docs/decisions/0006-web-ui-and-case-based-learning.md) (in Korean).

## Run the tests

With [uv](https://docs.astral.sh/uv/) installed, run the following commands. No API key is required.

```bash
git clone https://github.com/plm316703-lang/prometheus-mind.git
cd prometheus-mind
uv sync
uv run pytest
```

## Run the web screen

The first screen (today's reviews, records and the first case) needs two terminals and [Node.js](https://nodejs.org/) 20.19+ or 22.12+.

```bash
# Terminal 1: local API (127.0.0.1:8000)
PROMETHEUS_DATA_DIR=/tmp/prometheus-demo uv run uvicorn prometheus_mind.api:app --host 127.0.0.1 --port 8000

# Terminal 2: screen (http://localhost:5173)
cd web && npm install && npm run dev
```

The Vite dev server forwards `/api` requests to the API. For demos, point `PROMETHEUS_DATA_DIR` at a separate demo folder, never at `my_data/`.

## Join in

Contribute a learning case, report a bug or improve a translation. The [contribution guide](CONTRIBUTING.md), [v0.1 design](docs/MVP.md) and [decision records](docs/decisions/) are in Korean.

Code is licensed under [Apache 2.0](LICENSE). Documentation and learning materials use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
