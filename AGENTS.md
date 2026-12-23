# Tuts Tuts — Project Instructions (`AGENTS.md`)

Shared instructions for any AI agent (Antigravity, Claude, Codex) working on **Tuts Tuts**.

## 1. What this project is
- **Tuts Tuts** is a Portuguese-only, text-only (no images, no flyers) static electronic music agenda for **Florianópolis and region** (Greater Florianópolis + Camboriú / Balneário Camboriú coast).
- **Stack**: Hugo static site generator + single YAML data file (`data/eventos.yaml`) + **Cloudflare Workers Static Assets** (`https://tutstuts.com.br/`, `cloudflare.config.ts` + `package.json`, deployed via `cf deploy ./public`), with a daily 06:00 BRT rebuild via `.github/workflows/hugo.yml`.
- **Preview vs. Production**:
  - `hugo.toml` has `emBreve = false` and `baseURL = "https://tutstuts.com.br/"` (site is **LIVE** at `https://tutstuts.com.br/` and `https://www.tutstuts.com.br/`; `https://belther.github.io/tutstuts/` remains live in parallel during transition).
  - `hugo server -D` previews locally at `http://localhost:1313/`.

## 2. Hard Rules & Guardrails
- **Facts only, in Tuts Tuts's own words**: never copy promotional descriptions from sources. Never add images or flyers to the site.
- **Approved sources only** (see `fontes.md`): no blind web crawling. New venues spotted on approved aggregators go to the triage section of `fontes.md` for Nabo to approve.
- **Agenda Eletrônica is cross-check only**: never put `agendaeletronica.com.br` in `fontes` or `ingressos` — always link to the organizer, venue, or primary ticket platform.
- **Secrets**: `FIRECRAWL_API_KEY`, `META_ACCESS_TOKEN` (60-day long-lived token, expires 2027-02-13), `META_APP_ID`, `META_APP_SECRET`, `META_PAGE_ID`, and `META_IG_ID` live in `.env` (git-ignored). Read them programmatically; **never print, log, or commit them**.
- **No VPN. No login** to Instagram, Facebook, or any ticket platform (use the official Meta Graph API via `scripts/coletar.py`).
- **Never publish posts or send messages in Nabo's name** without Nabo's explicit approval of the exact draft (drafts live in `log/posts-rascunho.md`, git-ignored).

## 3. Data, Gathering & Build Verification
- All events live in `data/eventos.yaml`. Required fields: `id`, `nome`, `data`, `inicio`, `local`, `lineup`, `fontes`, `verificado_em`, `status`. Optional: `fim`, `bairro`, `cidade`, `endereco`, `estilos`, `preco`, `ingressos`, `notas`.
- DJ & club rankings live in `data/rankings.yaml` (3-year window, newest year first per ranking family, with official source URLs; rendered on `/rankings/` and deduplicated to the most recent year per award on events). Factual non-ranking artist tags (e.g., `Internacional`) live in `data/artistas.yaml`.
- Run `python scripts/coletar.py` to pull the **last 10 posts** of every approved SC Instagram handle (`fontes.md`), VibeIndex new-venue triage, and Agenda Eletrônica cross-check links into `log/ultima-coleta.md`.
- **Zero-Miss Gathering & Flyer Protocol (mandatory before any flyer/Story/deploy)**:
  1. **Check every `[NOVO — REVISAR]` post**: `coletar.py` cross-checks the last 10 posts of every approved profile against `data/eventos.yaml` (`fontes`) and `log/posts-revisados.txt`. Every `[NOVO — REVISAR]` post must be either added/updated in `data/eventos.yaml` (with its IG permalink in `fontes`) or explicitly logged in `log/posts-revisados.txt` if it is non-event content (giveaway, TBT, transfer, etc.). Never skip a post silently.
  2. **Regional grouping (never drop neighboring cities)**: Any "Floripa" flyer or Story MUST use the `grande-floripa` region (`Florianópolis`, `São José`, `Palhoça`, `Biguaçu`, `Governador Celso Ramos` — so venues like **Dhun Club** in São José and **Safari Beach** in GCR are never omitted). Any "BC / Camboriú" flyer or Story MUST use `litoral-norte` (`Camboriú`, `Balneário Camboriú`, `Itajaí`, `Porto Belo` — including **ISLA** and **Warung**).
  3. **Zero hand-typed flyers or Stories**: All event flyers and Stories MUST be generated dynamically from `data/eventos.yaml` via `scripts/gerar_flyer.py` (never hardcode event text), and the script's printed event manifest must be verified before publishing.
- `content/eventos/_content.gotmpl` validates every entry and fails the build on missing fields, invalid dates/times, non-list `estilos`/`lineup`/`fontes`, non-`https://` links, or duplicate IDs.
- Always run both `hugo -e development` and `hugo` to verify zero errors before committing.

## 4. Iteration Workflow (Lightweight Anvil Structure)
- Keep specs/decisions in `SPEC.md` and `BUILD-PLAN.md` (local-only, git-ignored).
- Log gathering sessions in `log/tempo.md` and anonymized reader feedback in `log/leitores.md`.
- Write a short handoff in `.handoffs/` whenever wrapping up a major milestone so any agent can resume cleanly.
- **Completed milestones (2026-12-15)**:
  - **Iteration 1**: Live launch (`emBreve = false`), initial Floripa gathering, `fontes.md`, `AGENTS.md`, template cleanup.
  - **Iteration 2**: Event-level genre tags (`estilos`) + client-side filter chips.
  - **Iteration 3**: Meta Instagram Business Discovery API (60-day token, `@tutstuts.agenda` + Tuts Tuts FB Page), 40 verified events, DJ accolades (`data/artistas.yaml`), and `/temporada/` tab for Réveillon/Summer/Carnival.
  - **Iteration 4**: Repeatable gathering script (`scripts/coletar.py`), reader feedback template (`log/leitores.md`), and social launch post drafts (`log/posts-rascunho.md`).
  - **Iteration 5**: Editorial serif redesign (`Fraunces` + `Inter` + `JetBrains Mono`, color-coded genre pills, subtle radial glow & card hierarchy) and unified full-year filterable calendar (search + period/month + city + genre filters).
  - **Iteration 6 (2026-12-17)**: Cleaner filter bar (City dropdown + `De`/`Até` Period calendar picker + Style pills), trimmed `/sobre/` page, 3-year verifiable DJ & club rankings (`data/rankings.yaml`, newest-year-only deduplication per award, `/rankings/` transparency page with official source links, discontinued `House Mag Top 50 BR` removed), Instagram single-post best practices saved to RNabo Vault, and first `1080×1350` launch flyer drafted.
- **Content & social cadence**:
  - **Website**: Text-only, no flyers, full-year confirmed calendar filterable by date range, city, genre, and search; Brazil-ready framing starting with Florianópolis & SC.
  - **Instagram (`@tutstuts.agenda`) & Facebook Page**: Single-image, one-topic-per-post editorial flyers (`1080×1350` 4:5 PNG, original graphics matching the site's typography/palette — never stolen club flyers) rotated across days by city/period/theme; data updates run **twice a week**.
- **Next up (Iteration 7)**:
  - Publish Iteration 6 website updates to GitHub Pages (`git commit` + `git push`).
  - Build a reusable single-image flyer generator script (`scripts/gerar_flyer.py`) for `1080×1350` posts (launch, city weekend agenda, period/festival spotlight, single-style post).
  - Approve & publish Post 01 (launch) + first city agenda post on `@tutstuts.agenda` & Tuts Tuts Facebook Page.
  - Run the ~10-person reader check (`log/leitores.md`) to validate proof points P2/P3.
