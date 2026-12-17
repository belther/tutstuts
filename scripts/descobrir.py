#!/usr/bin/env python3
"""
Algoritmo de descoberta de festas, núcleos, coletivos e festivais eletrônicos em SC.

Como funciona (sem login, sem VPN, usando apenas API oficial Meta + páginas públicas):
  1. Snowball de grafo no Instagram (Meta Business Discovery):
     - Lê bios e últimos posts das fontes sementes (clubes + festas + coletivos SC).
     - Extrai @handles das bios (onde a API preserva o @) e tokens estilo handle
       com ponto/underline das legendas (onde a API remove o @, ex: zeroum.xyz, bioma.cwb).
  2. Varredura de calendários externos (Shotgun Florianópolis e Balneário Camboriú):
     - Lista eventos e organizadores ativos fora da nossa base atual.
  3. Classificação automática via Meta Business Discovery:
     - Verifica cada candidato novo na API, pontua sinais de festa/coletivo/trance/techno/house
       + relevância SC + atividade recente, e grava o relatório em log/descobertas.md.

Uso:
    python scripts/descobrir.py
    python scripts/descobrir.py --max-candidatos 40
"""

import argparse
import datetime
import json
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"
OUT_PATH = ROOT / "log" / "descobertas.md"

# Importa handles já monitorados em scripts/coletar.py para não repetir
from coletar import IG_HANDLES_ELETRONICA, IG_HANDLES_MISTOS, load_env

ALREADY_TRACKED = {h.lower() for h in (IG_HANDLES_ELETRONICA + IG_HANDLES_MISTOS)}

# Sementes extras de festas/coletivos SC descobertas na pesquisa (para expandir o grafo)
EXTRA_SEEDS = [
    "floripaintrance",
    "carnatrance.floripa",
    "psyconection.floripa",
    "ocupadelic",
    "floripajunglists",
    "whats_your_groove",
    "tangramovement",
    "coolmeiacrew",
    "zeroum.xyz",
    "bloominglotusbr",
]

# Perfis conhecidos de marcas/tiqueteiras/mídia que não são festas próprias
IGNORE_HANDLES = {
    "instagram", "facebook", "whatsapp", "spotify", "youtube", "soundcloud",
    "blueticket", "ingresse", "sympla", "shotgun.br", "shotgun.live",
    "pensanoevento", "guicheweb", "outgo.com.br", "uticket.com.br", "peoplepass",
    "heinekenbr", "redbull", "redbullbr", "corona", "campariofficial",
    "jackdanielsbrasil", "aperolspritzofficial", "jbl_brasil", "jbl",
    "focusdfotografia", "linktr.ee", "beacons.ai",
}

PARTY_SIGNALS = re.compile(
    r"\b(festa|party|coletivo|nucleo|festival|pvt|rave|open\s*air|crew|label|selo|produtora|"
    r"trance|psytrance|psy|techno|house|minimal|dnb|drum\s*and\s*bass|ukg|bass|eletronica|"
    r"ingressos|tickets|edicao|gathering|movement|club|pista|day\s*party|sunset)\b"
)
SC_SIGNALS = re.compile(
    r"\b(floripa|florianopolis|santa\s*catarina|\bsc\b|camboriu|\bbc\b|itajai|praia\s*brava|"
    r"joinville|blumenau|lagoa|jurere|praia\s*mole|campeche|ilha|porto\s*belo|lages|imbituba|"
    r"garopaba|rodeio|chapeco|sul)\b"
)
SKIP_SIGNALS = re.compile(
    r"\b(fotograf|photo|filmmaker|videomaker|bookings|booking:|mgmt|management|dj\s*/\s*producer|produtor\s*musical)\b"
)
TICKET_DOMAINS = (
    "shotgun.live", "sympla", "ingresse", "blueticket", "outgo",
    "pensanoevento", "guicheweb", "uticket", "zig.tickets", "linktr.ee", "beacons.ai", "linkme.bio",
)
URL_TLDS = (".com", ".com.br", ".br", ".net", ".org", ".live", ".ai", ".io", ".me", ".ee", ".bio", ".art", ".gov")

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def norm(text):
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def http_get(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "pt-BR,pt;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def bd_fetch(tok, ig, handle, media_limit=2):
    fields = f"business_discovery.username({handle}){{username,name,biography,website,followers_count,media_count,media.limit({media_limit}){{caption,timestamp}}}}"
    url = f"https://graph.facebook.com/v27.0/{ig}?" + urllib.parse.urlencode({"fields": fields, "access_token": tok})
    return json.loads(http_get(url)).get("business_discovery", {})


def extract_handles_from_bio(bio):
    found = set()
    for h in re.findall(r"@([a-zA-Z0-9._]{3,30})", bio or ""):
        hl = h.lower().strip(".")
        if hl and not hl.endswith(URL_TLDS):
            found.add(hl)
    return found


def extract_handles_from_caption(caption):
    """A API Meta remove o '@' das legendas; capturamos tokens com '.' ou '_' que parecem handles."""
    found = set()
    # Remove URLs primeiro
    clean = re.sub(r"https?://\S+", " ", caption or "")
    for tok in re.findall(r"\b([a-zA-Z][a-zA-Z0-9._]{3,28})\b", clean):
        tl = tok.lower().strip(".")
        if "." not in tl and "_" not in tl:
            continue
        if any(tl.endswith(tld) for tld in URL_TLDS):
            continue
        if re.match(r"^\d+\.\d+$", tl):
            continue
        if ".." in tl or tl.startswith("_"):
            continue
        found.add(tl)
    return found


def classify_profile(bd):
    bio = norm(bd.get("biography", ""))
    name = norm(bd.get("name", ""))
    web = norm(bd.get("website", ""))
    blob = f"{name} {bio} {web}"

    party_hits = sorted(set(PARTY_SIGNALS.findall(blob)))
    sc_hits = sorted(set(SC_SIGNALS.findall(blob)))
    has_ticket = any(d in web for d in TICKET_DOMAINS)
    skip_hits = sorted(set(SKIP_SIGNALS.findall(bio)))

    # Pontuação: prioriza festas/coletivos com sinal de SC e link de ingresso
    score = len(party_hits) * 2 + len(sc_hits) * 3 + (2 if has_ticket else 0)
    if skip_hits and not any(k in blob for k in ("coletivo", "festa", "festival", "nucleo", "party", "club")):
        score -= 5

    return {
        "score": score,
        "party_signals": party_hits[:6],
        "sc_signals": sc_hits[:5],
        "has_ticket": has_ticket,
        "skip_signals": skip_hits[:3],
    }


def fetch_shotgun_city(slug):
    """Extrai eventos/organizadores listados nas páginas públicas da Shotgun (JSON-LD ou __NEXT_DATA__)."""
    url = f"https://shotgun.live/pt-br/cities/{slug}"
    try:
        html = http_get(url, timeout=20)
    except Exception as e:
        return [], f"{type(e).__name__}: {e}"

    events = []
    # Tenta JSON-LD primeiro
    for block in re.findall(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.S | re.I):
        try:
            obj = json.loads(block.strip())
        except Exception:
            continue
        items = obj if isinstance(obj, list) else [obj]
        for it in items:
            if isinstance(it, dict) and it.get("@type") == "Event":
                events.append({
                    "name": it.get("name", ""),
                    "date": (it.get("startDate") or "")[:10],
                    "venue": (it.get("location", {}) or {}).get("name", ""),
                    "organizer": (it.get("organizer", {}) or {}).get("name", ""),
                    "url": it.get("url", ""),
                })
    # Fallback: slugs de eventos no HTML
    if not events:
        slugs = sorted(set(re.findall(r'href="(?:/pt-br|/en)?/events/([a-z0-9-]+)"', html)))
        for s in slugs[:30]:
            events.append({"name": s.replace("-", " ").title(), "date": "", "venue": "", "organizer": "", "url": f"https://shotgun.live/pt-br/events/{s}"})
    return events, None


def main():
    parser = argparse.ArgumentParser(description="Descobrir novas festas, núcleos e coletivos eletrônicos em SC.")
    parser.add_argument("--max-candidatos", type=int, default=35, help="Máximo de perfis novos a consultar na API Meta (padrão: 35).")
    args = parser.parse_args()

    env = load_env()
    tok, ig = env.get("META_ACCESS_TOKEN"), env.get("META_IG_ID")
    if not tok or not ig:
        print("ERRO: META_ACCESS_TOKEN ou META_IG_ID ausente em .env")
        return

    seeds = list(dict.fromkeys(IG_HANDLES_ELETRONICA + ["barderaiz", "galeria.lama", "nidus.bar"] + EXTRA_SEEDS))
    mention_counts = Counter()
    mention_sources = {}

    print(f"[1/3] Varrendo bios e últimos posts de {len(seeds)} perfis semente...")
    for seed in seeds:
        try:
            bd = bd_fetch(tok, ig, seed, media_limit=10)
            bio_handles = extract_handles_from_bio(bd.get("biography", ""))
            cap_handles = set()
            for m in bd.get("media", {}).get("data", []):
                cap_handles.update(extract_handles_from_caption(m.get("caption", "")))
            for h in (bio_handles | cap_handles):
                if h in ALREADY_TRACKED or h in IGNORE_HANDLES or h == seed:
                    continue
                # Peso extra para handles citados diretamente na bio
                weight = 3 if h in bio_handles else 1
                mention_counts[h] += weight
                mention_sources.setdefault(h, set()).add(seed)
        except Exception:
            continue

    top_candidates = [h for h, _ in mention_counts.most_common(args.max_candidatos)]
    print(f"[2/3] Verificando {len(top_candidates)} perfis candidatos via API Meta...")

    discovered = []
    for h in top_candidates:
        try:
            bd = bd_fetch(tok, ig, h, media_limit=1)
            media = bd.get("media", {}).get("data", [])
            lp = media[0].get("timestamp", "")[:10] if media else ""
            cls = classify_profile(bd)
            discovered.append({
                "handle": bd.get("username", h),
                "name": bd.get("name", ""),
                "followers": bd.get("followers_count", 0),
                "last_post": lp,
                "website": bd.get("website", ""),
                "biography": (bd.get("biography") or "").replace("\n", " | "),
                "sources": sorted(mention_sources[h]),
                **cls,
            })
        except Exception:
            continue

    discovered.sort(key=lambda x: (x["score"], x["last_post"], x["followers"]), reverse=True)

    print("[3/3] Consultando Shotgun (Florianópolis e Balneário Camboriú)...")
    sg_fln, sg_fln_err = fetch_shotgun_city("florianopolis")
    sg_bc, sg_bc_err = fetch_shotgun_city("balneario-camboriu")

    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    md = [
        f"# Descoberta de Festas, Núcleos e Coletivos SC — {now_str}",
        "",
        f"- Perfis semente varridos: **{len(seeds)}**",
        f"- Novos perfis verificados na API Meta: **{len(discovered)}**",
        "",
        "## 1. Candidatos fortes (festas, coletivos, núcleos e labels descobertos via grafo do Instagram)",
        "",
    ]

    strong = [d for d in discovered if d["score"] >= 2]
    other = [d for d in discovered if d["score"] < 2]

    if strong:
        md.append("| Perfil | Nome | Seg. | Último post | Score | Sinais | Descoberto via | Site |")
        md.append("|---|---|---:|---|---:|---|---|---|")
        for d in strong:
            sigs = ", ".join(d["sc_signals"] + d["party_signals"])
            srcs = ", ".join(f"`@{s}`" for s in d["sources"][:3])
            web = d["website"] or "—"
            md.append(f"| `@{d['handle']}` | {d['name']} | {d['followers']} | `{d['last_post']}` | {d['score']} | {sigs} | {srcs} | {web} |")
            if d["biography"]:
                md.append(f"| | _{d['biography'][:160]}_ | | | | | | |")
    else:
        md.append("- Nenhum candidato forte encontrado nesta rodada.")

    if other:
        md.append("")
        md.append(f"## 2. Outros perfis citados (provavelmente DJs, fotógrafos ou fora de SC — {len(other)} perfis)")
        for d in other[:15]:
            md.append(f"- `@{d['handle']}` ({d['name']}, {d['followers']} seg, último post `{d['last_post']}`) — {d['biography'][:100]}")

    md.append("")
    md.append("## 3. Shotgun — Florianópolis e Balneário Camboriú")
    for label, evs, err in [("Florianópolis", sg_fln, sg_fln_err), ("Balneário Camboriú", sg_bc, sg_bc_err)]:
        md.append(f"### Shotgun {label}")
        if err:
            md.append(f"- Erro: {err}")
        elif not evs:
            md.append("- Nenhum evento público extraído.")
        else:
            for e in evs[:20]:
                org = f" · org: **{e['organizer']}**" if e["organizer"] else ""
                ven = f" · local: {e['venue']}" if e["venue"] else ""
                dt = f"`{e['date']}` " if e["date"] else ""
                md.append(f"- {dt}**{e['name']}**{ven}{org} — {e['url']}")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[OK] {len(strong)} candidatos fortes + {len(sg_fln)+len(sg_bc)} eventos Shotgun salvos em {OUT_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
