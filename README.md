![PROMETHEUS](docs/assets/prometheus.svg)

<p align="center">
  <strong>You solved it with AI. Can you solve it again without AI?</strong><br>
  English · <a href="README.ko.md">한국어</a>
</p>

**PROMETHEUS starts with a coding practice tool.** Its longer-term goal is to preserve knowledge and practical skills so that others can learn from earlier attempts, including the ones that failed, and try a new approach.

## The first step · v0.1 in development

Take the [first Python exercise](cases/review-today.json). Yesterday you missed a review. Should it still appear on today's list? Explain your choice, open a hint if you need one, then turn your rule into Python and run it. Try again **1, 3 and 7 days later** without AI. Compare what you did on your own with the help you needed the first time.

In the web interface you can now:

- **Learn Python basics in 11 units.** Read, predict, write, teach it back, revise your explanation, then do it alone. Your code runs as real Python inside the browser.
- **Ask an AI tutor on your own computer.** It looks up the lesson text and helps with questions and hints instead of answers. Without a local AI, prepared hints are used.
- **Review and see growth.** Find what is due today, and compare your first try, the help you used and what you did alone.
- **Keep records per account.** Sign up with email verification, download your data or delete your account.

## Where this can lead

| Stage | Goal |
| --- | --- |
| In place | One public coding exercise, 11 Python units, a local AI tutor, spaced review and learning records per account |
| Next for v0.1 | Use it daily for a week, and deploy it so learners can continue on any device. |
| Future experiments | Explore research paper search, more exercises and ways to share the attempts and failures people choose to publish. |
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

## Run with one command

On a Mac or Linux computer with [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org/) 22, run this from the repository folder:

Normal runs store records per account in MySQL. Start Docker, create `.env` (see `.env.example`), then run `docker compose up -d --wait db` and `uv run alembic upgrade head`. The demo does not need this.

```bash
./run.sh          # your own account (MySQL)
./run.sh --demo         # fake demo records (demo_data/, kept between runs)
./run.sh --demo-reset   # reset demo_data/ to the files in demo/, then run
```

The first run installs dependencies. When **✅ 준비 완료** (ready) appears, open **http://localhost:5173**, and press **Ctrl+C** to stop both servers. If port 8000 or 5173 is already in use, the script stops without changing anything; it only ever stops servers it started itself. Demo data stays in the git-ignored `demo_data/`; the demo login is printed in the terminal.

If [LM Studio](https://lmstudio.ai/) is installed, `./run.sh` also starts its local server and the two models used by the AI tutor (`gemma-4-e4b-it-qat` and `text-embedding-qwen3-embedding-0.6b`), and on **Ctrl+C** stops only what it started. It never downloads models. Without LM Studio the app still works with prepared hints. Set `PROMETHEUS_LOCAL_AI_START=0` in `.env` to turn this off.

### Open it from another network

To use the app on your own devices away from home, install [Tailscale](https://tailscale.com/) on this computer and the other device, and sign in to the same account on both. Keep this computer awake and online.

```bash
./run.sh --remote          # add --demo for the demo records
```

When it is ready, run `tailscale serve 5173` in a second terminal and open the `https://...ts.net` address it prints. Only devices allowed in your Tailscale network can connect. Use `--remote` for this: the normal development server can expose files in the repository. Do not use `tailscale funnel`, which makes the app public.

## Open in Codespaces

On the repository page, click **Code** → **Codespaces** → **Create codespace on main**, then run `./run.sh` in the terminal. If the screen does not open by itself, open port 5173 from the **Ports** tab.

## Run the web screen

To start the servers by hand instead of `./run.sh`, use two terminals and [Node.js](https://nodejs.org/) 20.19+ or 22.12+.

```bash
# Terminal 1: local API (127.0.0.1:8000)
uv run uvicorn prometheus_mind.api:app --host 127.0.0.1 --port 8000

# Terminal 2: screen (http://localhost:5173)
cd web && npm install && npm run dev
```

The Vite dev server forwards `/api` requests to the API. For demos, use `./run.sh --demo`.

## Join in

Contribute a learning case, report a bug or improve a translation. The [contribution guide](CONTRIBUTING.md), [v0.1 design](docs/MVP.md) and [decision records](docs/decisions/) are in Korean.

Code is licensed under [Apache 2.0](LICENSE). Documentation and learning materials use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
