# Donut-Hole

An AI-powered sidecar for Pi-hole that classifies the domains passing through your network, lets you review them, and exports a custom blocklist back to Pi-hole. **It does not replace Pi-hole** — it works alongside it.

| Without Donut-Hole | With Donut-Hole |
|---|---|
| ![Basic Pi-hole setup](docs/basic-pihole-setup.png) | ![Network with Donut-Hole](docs/network-after-dh.png) |

**How it works:** Pi-hole handles your DNS blocking as usual. Donut-Hole pulls the domains Pi-hole has seen, classifies them using an LLM, and gives you a UI to review, approve, or block them. Decisions are exported as a hosts-format blocklist you add to Pi-hole. Over time it learns from your decisions using vector embeddings.

![Architecture](docs/schema.png)

---

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/) and Docker Compose
- A running Pi-hole instance
- An LLM API key **or** a local LLM (see [LLM Setup](#llm-setup))
- _(Optional but recommended)_ [Ollama](https://ollama.com) for similarity learning

---

## Setup

### 1. Clone and configure

```bash
git clone https://github.com/santhoshjanan/donut-hole.git
cd donut-hole
cp .env.example .env
```

Open `.env` and fill in at minimum:

| Variable | What to set |
|---|---|
| `POSTGRES_PASSWORD` | Any strong password |
| `JWT_SECRET` | Run `openssl rand -hex 32` |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | Your login for the UI |
| `PIHOLE_URL` | e.g. `http://192.168.0.10:80` |
| `PIHOLE_PASSWORD` | Your Pi-hole web password |
| `CORS_ORIGINS` | Add `http://<your-server-ip>:5174` |

### 2. Update docker-compose.yml

The `backend` service has hardcoded DNS entries pointing to example IPs. Update them to match your network:

```yaml
dns:
  - <your-pihole-ip>
  - <your-server-ip>
```

### 3. Set up your LLM

See [LLM Setup](#llm-setup) below, then set `LLM_PROVIDER_CHAIN` and the relevant API key in `.env`.

### 4. Start the app

```bash
docker compose up -d
```

The UI will be available at `http://<your-server-ip>:5174`.

### 5. Connect Pi-hole

Once Donut-Hole is running, add this URL as a blocklist in Pi-hole's **Adlists** (Group Management → Adlists):

```
http://<your-server-ip>:5174/gravity
```

Then run **Update Gravity** in Pi-hole. From now on, whenever you approve a block in Donut-Hole's UI, it will appear in your Pi-hole blocklist after the next gravity update.

---

## LLM Setup

Donut-Hole tries providers in order using the `LLM_PROVIDER_CHAIN` in your `.env`. The recommended starting point is **OpenAI** (gpt-4o-mini — cheap and fast):

```env
LLM_PROVIDER_CHAIN=openai
OPENAI_API_KEY=sk-proj-...
```

If you prefer a free option, [OpenCode Zen](https://opencode.ai) and [OpenRouter](https://openrouter.ai) both have free tiers:

```env
LLM_PROVIDER_CHAIN=opencode_zen,openrouter
OPENCODE_ZEN_API_KEY=sk-...
```

For local models, Ollama and LM Studio are supported — set `OLLAMA_BASE_URL` or `LMSTUDIO_BASE_URL` to point at your instance.

---

## Ollama — Similarity Learning (Optional)

The vector similarity feature (learning from your past decisions) requires Ollama running the `all-minilm:33m` embedding model. Without it the app works fine, but won't improve its suggestions over time.

**Option A — Run Ollama as an app**

[Download Ollama](https://ollama.com/download), install it, then pull the model:

```bash
ollama pull all-minilm:33m
```

**Option B — Run Ollama in Docker**

```bash
docker run -d --name ollama -p 11434:11434 ollama/ollama
docker exec ollama ollama pull all-minilm:33m
```

Either way, set the URL in `.env`:

```env
EMBEDDING_PROVIDER=ollama
EMBEDDING_MODEL=all-minilm:33m
EMBEDDING_DIMENSIONS=384
OLLAMA_BASE_URL=http://<ollama-host-ip>:11434
```

> If Ollama is running on the same machine as Docker, use `http://host.docker.internal:11434` on Windows/Mac or your host's LAN IP on Linux.

---

## For Devs

**Stack:** Python 3.11 + FastAPI backend, SvelteKit 5 frontend, PostgreSQL 16 + pgvector.

### Requirements

- Python 3.11
- Node.js 20+
- Docker (for PostgreSQL)

### Run locally

```bash
# Start the database
docker compose up postgres -d

# Backend
cd backend
pip install -e ".[dev]"
cp ../.env.example ../.env  # edit as needed
uvicorn app.main:app --reload --port 8343

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
```

- Frontend: http://localhost:5173
- Backend API: http://localhost:8343
- API docs: http://localhost:8343/docs

### Tests

```bash
# Backend
cd backend && pytest tests/

# Frontend
cd frontend && npm test

# E2E
cd frontend && npx playwright test
```

### Linting

```bash
# Backend
cd backend && ruff check . && black . && mypy .

# Frontend
cd frontend && npm run lint
```

### Project structure

```
donut-hole/
├── frontend/     # SvelteKit 5
├── backend/      # FastAPI + SQLAlchemy
├── postgres/     # DB init scripts
└── exports/      # Generated blocklists (gitignored)
```

---

## License

MIT — see [LICENSE](LICENSE).
