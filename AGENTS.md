# Tuts Tuts — Project Instructions (`AGENTS.md`)

Shared instructions for any AI agent (Antigravity, Claude, Codex) working on **Tuts Tuts**.

## 1. What this project is
- **Tuts Tuts** is a Portuguese-only, text-only (no images, no flyers) static electronic music agenda for **Florianópolis and region** (Greater Florianópolis + Camboriú / Balneário Camboriú coast).
- **Stack**: Hugo static site generator + single YAML data file (`data/eventos.yaml`) + GitHub Pages (`https://belther.github.io/tutstuts/`) with a daily 06:00 BRT rebuild via `.github/workflows/hugo.yml`.
- **Preview vs. Production**:
  - `hugo.toml` has `emBreve = true` until Nabo explicitly approves going live.
  - `config/development/params.toml` overrides `emBreve = false`, so `hugo server -D` previews the full agenda locally at `http://localhost:1313/tutstuts/`.

## 2. Hard Rules & Guardrails
- **Facts only, in Tuts Tuts's own words**: never copy promotional descriptions from sources. Never add images or flyers.
- **Approved sources only** (see `fontes.md`): no blind web crawling. New venues spotted on approved aggregators go to the triage section of `fontes.md` for Nabo to approve.
- **Agenda Eletrônica is cross-check only**: never put `agendaeletronica.com.br` in `fontes` or `ingressos` — always link to the organizer, venue, or primary ticket platform.
- **Secrets**: `FIRECRAWL_API_KEY` lives in `.env` (git-ignored). Read it programmatically; **never print, log, or commit it**.
- **No VPN. No login** to Instagram, Facebook, or any ticket platform.
- **Never send messages in Nabo's name** and never create new accounts without Nabo's explicit approval.
- **Going live** (changing `emBreve = false` in `hugo.toml`) requires Nabo's explicit approval.

## 3. Data & Build Verification
- All events live in `data/eventos.yaml`. Required fields: `id`, `nome`, `data`, `inicio`, `local`, `lineup`, `fontes`, `verificado_em`, `status`. Optional: `fim`, `bairro`, `cidade`, `endereco`, `preco`, `ingressos`, `notas`.
- `content/eventos/_content.gotmpl` validates every entry and fails the build on missing fields, invalid dates/times, non-`https://` links, or duplicate IDs.
- Always run both `hugo -e development` and `hugo` to verify zero errors before committing.

## 4. Iteration Workflow (Lightweight Anvil Structure)
- Keep specs/decisions in `SPEC.md` and `BUILD-PLAN.md` (local-only, git-ignored).
- Log gathering sessions in `log/tempo.md`.
- Write a short handoff in `.handoffs/` whenever wrapping up a major milestone so any agent can resume cleanly.
- **Current roadmap**:
  - **Iteration 1**: Launch-ready MVP for Floripa summer (approved sources gathered, `fontes.md` + `AGENTS.md` created, templates cleaned up, ready for launch decision).
  - **Iteration 2**: Event-level genre tags (`estilos`) + client-side filter chips on the home page + venue triage rules.
  - **Iteration 3**: DJ accolades (`data/artistas.yaml` — DJ Mag Top 100, House Mag Top 50 BR, etc.) rendered as clean badges.
  - **Iteration 4**: Repeatable gathering workflow + ~10-person reader feedback check (`log/leitores.md`).
