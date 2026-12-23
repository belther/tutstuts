#!/usr/bin/env python3
"""
Coleta repetível das fontes aprovadas do Tuts Tuts (Florianópolis e região).

Lê segredos exclusivamente de .env (nunca imprime tokens).
Gera um resumo em log/ultima-coleta.md para revisão e atualização de data/eventos.yaml.

Perfis do Instagram são divididos em dois níveis:
  - IG_HANDLES_ELETRONICA: foco principal em música eletrônica (todos os posts recentes).
  - IG_HANDLES_MISTOS: programação mista (filtro automático por gênero eletrônico e DJs conhecidos).

Uso:
    python scripts/coletar.py
    python scripts/coletar.py --dias 7
    python scripts/coletar.py --todos-mistos
"""

import argparse
import datetime
import json
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"
OUT_PATH = ROOT / "log" / "ultima-coleta.md"
EVENTOS_PATH = ROOT / "data" / "eventos.yaml"
REVISADOS_PATH = ROOT / "log" / "posts-revisados.txt"
RANKINGS_PATH = ROOT / "data" / "rankings.yaml"
ARTISTAS_PATH = ROOT / "data" / "artistas.yaml"

# Nível A — Foco principal em música eletrônica (mostrar todos os posts recentes)
IG_HANDLES_ELETRONICA = [
    "surreal.park",
    "greenvalleybr",
    "terrazamusicpark",
    "dhunclub",
    "concaclub",
    "ejoybrasil",
    "floripabardodeca",
    "bcintrance",
    "suntribeprodutora",
    "floripaintrance",
    "troopproject",
    "pista.clube",
    "poshcluboficial",
    "milkjurere",
    "budahtech",
    "safaribeachbrazil",
    "elfortinclub",
    "warungbeachclub",
    "islapraiabrava",
]

# Nível B — Programação mista (monitorar e filtrar automaticamente apenas noites eletrônicas)
IG_HANDLES_MISTOS = [
    "p12jurere",
    "arenaopus",
    "jivagosocialclub",
    "stagemusicparkoficial",
    "barderaiz",
    "galeria.lama",
    "nidus.bar",
    "300jurere",
    "acquajurere",
    "hikebrava",
    "tajbc",
    "undrfloripa",
    "classicodamole",
    "thesearchhouse",
    "viladosaracas",
    "belvederebc",
]

KNOWN_VENUES = {
    "p12", "greenvalley", "surreal park", "terraza", "stage music park",
    "music park", "dhun club", "conca club", "posh club", "milk", "milk club",
    "arena opus", "safari beach", "recanto xanahi", "clássico da mole",
    "fazenda alca", "boulevard", "nidus bar", "nidus", "arena fafa",
    "pista clube", "undr", "el fortin", "warung", "jivago", "deraiz",
    "bar deraiz", "galeria lama", "300 cosmo", "acqua", "hike", "taj",
}

# Palavras-chave positivas (música eletrônica) — aplicadas sobre texto normalizado (sem acento, minúsculas)
ELECTRONIC_PATTERNS = [
    ("house", r"\b(tech\s*house|deep\s*house|afro\s*house|organic\s*house|melodic\s*house|tribal\s*house|progressive\s*house|house\s*music|house)\b"),
    ("techno", r"\b(melodic\s*techno|hard\s*techno|dub\s*techno|acid\s*techno|techno)\b"),
    ("minimal", r"\b(minimal\s*dark|minimal)\b"),
    ("trance", r"\b(psy\s*trance|psytrance|progressive\s*trance|trance)\b"),
    ("dnb/ukg", r"\b(drum\s*(?:and|&|n)\s*bass|dnb|d&b|uk\s*garage|ukg|jungle|breakbeat|breaks)\b"),
    ("disco/electro", r"\b(nu\s*disco|italo\s*disco|electro|eletro|eletronica|electronic\s*music|e-music|edm|acid|indie\s*dance|synth)\b"),
    ("club/dj", r"\b(b2b|all\s*night\s*long|long\s*set|extended\s*set|dj\s*set|boiler|rave|after\s*hours|afterhours|clubber|pistinha|pista\s*eletronica)\b"),
]

# Palavras-chave negativas (estilos não-eletrônicos ou posts de gastronomia/serviço)
NON_ELECTRONIC_PATTERNS = [
    ("sertanejo", r"\b(sertanejo|modao|dupla|violao)\b"),
    ("pagode/samba", r"\b(pagode|samba|roda\s*de\s*samba|pagodinho)\b"),
    ("funk/trap/rap", r"\b(baile\s*funk|funk|mc\s+[a-z]{3,}|trap|hip\s*hop|rap)\b"),
    ("forro/piseiro", r"\b(forro|piseiro|arrocha|axe|mpb)\b"),
    ("rock/reggae/jazz", r"\b(rock|punk|metal|hardcore|reggae|jazz|blues|bossa\s*nova)\b"),
    ("gastronomia/outros", r"\b(cardapio|almoco|jantar|sushi|nikkei|feijoada|churrasco|karaoke|stand[\s-]*up|happy\s*hour|delivery|ifood)\b"),
]

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def normalize_text(text):
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.lower()


def load_env():
    env = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def load_known_djs():
    """Carrega nomes de DJs de data/rankings.yaml (escopo artista) e data/artistas.yaml sem depender de PyYAML."""
    djs = set()

    if ARTISTAS_PATH.exists():
        for line in ARTISTAS_PATH.read_text(encoding="utf-8").splitlines():
            m = re.match(r'^"([^"]+)"\s*:', line)
            if m:
                name = normalize_text(m.group(1)).strip()
                if len(name) >= 4:
                    djs.add(name)

    if RANKINGS_PATH.exists():
        in_clube_scope = False
        for line in RANKINGS_PATH.read_text(encoding="utf-8").splitlines():
            if re.search(r'escopo:\s*"?clube"?', line):
                in_clube_scope = True
                continue
            if re.search(r'escopo:\s*"?artista"?', line):
                in_clube_scope = False
                continue
            if not in_clube_scope:
                m = re.match(r'^\s+"([^"]+)"\s*:\s*\d+', line)
                if m:
                    name = normalize_text(m.group(1)).strip()
                    if len(name) >= 4:
                        djs.add(name)

    return sorted(djs, key=len, reverse=True)


def analyze_electronic_caption(caption, known_djs):
    """Analisa se a legenda de uma casa mista indica evento de música eletrônica."""
    norm = normalize_text(caption)
    if not norm.strip():
        return False, [], []

    pos_hits = []
    for label, pattern in ELECTRONIC_PATTERNS:
        if re.search(pattern, norm):
            pos_hits.append(label)

    dj_hits = []
    for dj in known_djs:
        if re.search(r"(?<![a-z0-9])" + re.escape(dj) + r"(?![a-z0-9])", norm):
            dj_hits.append(f"DJ:{dj}")
            if len(dj_hits) >= 3:
                break

    neg_hits = []
    for label, pattern in NON_ELECTRONIC_PATTERNS:
        if re.search(pattern, norm):
            neg_hits.append(label)

    all_pos = dj_hits + pos_hits
    # Se encontrou DJ conhecido ou gênero eletrônico explícito, manter (mesmo em casas com gastronomia)
    is_electronic = len(all_pos) > 0
    return is_electronic, all_pos, neg_hits


def http_get_json(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def http_get_text(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "pt-BR,pt;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def check_meta_token(token):
    url = "https://graph.facebook.com/v27.0/debug_token?" + urllib.parse.urlencode({
        "input_token": token,
        "access_token": token,
    })
    try:
        data = http_get_json(url).get("data", {})
        exp = data.get("expires_at", 0)
        if exp:
            exp_dt = datetime.datetime.fromtimestamp(exp, tz=datetime.timezone.utc)
            days_left = (exp_dt - datetime.datetime.now(datetime.timezone.utc)).days
            return data.get("is_valid", False), days_left, exp_dt.strftime("%Y-%m-%d")
        return data.get("is_valid", False), None, "sem expiração"
    except Exception as e:
        return False, None, f"erro ({type(e).__name__})"


def load_tracked_urls():
    """Carrega URLs já referenciadas em data/eventos.yaml e log/posts-revisados.txt."""
    in_yaml = set()
    if EVENTOS_PATH.exists():
        for m in re.findall(r"https://[^\s\"']+", EVENTOS_PATH.read_text(encoding="utf-8")):
            in_yaml.add(m.rstrip("/"))
    reviewed = set()
    if REVISADOS_PATH.exists():
        for line in REVISADOS_PATH.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s and not s.startswith("#"):
                reviewed.add(s.split()[0].rstrip("/"))
    return in_yaml, reviewed


def fetch_instagram(token, ig_id, handles, days_back, filter_mixed=False, known_djs=None, limit=10):
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days_back)
    results = []
    known_djs = known_djs or []

    for handle in handles:
        fields = f"business_discovery.username({handle}){{username,name,media.limit({limit}){{caption,timestamp,permalink}}}}"
        url = f"https://graph.facebook.com/v27.0/{ig_id}?" + urllib.parse.urlencode({
            "fields": fields,
            "access_token": token,
        })
        try:
            bd = http_get_json(url).get("business_discovery", {})
            kept_posts = []
            filtered_posts = []
            for m in bd.get("media", {}).get("data", []):
                ts = m.get("timestamp", "")
                try:
                    dt = datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S%z")
                except Exception:
                    dt = None
                if dt is None or dt >= cutoff:
                    cap = re.sub(r"\s+", " ", m.get("caption") or "").strip()
                    post = {
                        "date": ts[:10],
                        "permalink": m.get("permalink", ""),
                        "caption": cap[:220],
                        "matches": [],
                        "neg_hits": [],
                    }
                    if filter_mixed:
                        is_elec, pos_hits, neg_hits = analyze_electronic_caption(cap, known_djs)
                        post["matches"] = pos_hits
                        post["neg_hits"] = neg_hits
                        if is_elec:
                            kept_posts.append(post)
                        else:
                            filtered_posts.append(post)
                    else:
                        kept_posts.append(post)
            results.append((handle, kept_posts, filtered_posts, None))
        except urllib.error.HTTPError as e:
            results.append((handle, [], [], f"HTTP {e.code}"))
        except Exception as e:
            results.append((handle, [], [], type(e).__name__))
    return results


def fetch_vibeindex():
    try:
        html = http_get_text("https://www.vibeindex.com.br/events/florianopolis-sc")
    except Exception as e:
        return [], [], f"{type(e).__name__}: {e}"

    blocks = re.findall(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.S | re.I)
    events = []
    unseen_venues = set()
    for b in blocks:
        try:
            obj = json.loads(b.strip())
        except Exception:
            continue
        if isinstance(obj, dict) and obj.get("@type") == "ItemList":
            for el in obj.get("itemListElement", []):
                item = el.get("item", {})
                name = item.get("name", "")
                if "estacionamento" in name.lower():
                    continue
                loc = (item.get("location", {}).get("name") or "").split(",")[0].strip()
                events.append({
                    "date": (item.get("startDate") or "")[:10],
                    "name": name,
                    "venue": loc,
                    "offer": item.get("offers", {}).get("url", ""),
                })
                if loc and not any(k in loc.lower() for k in KNOWN_VENUES):
                    unseen_venues.add(loc)
    return events, sorted(unseen_venues), None


def fetch_agenda_eletronica():
    try:
        html = http_get_text("https://agendaeletronica.com.br/sc/")
    except Exception as e:
        return [], f"{type(e).__name__}: {e}"
    links = sorted(set(re.findall(r'href="(https?://(?:www\.)?(?:ingresse|blueticket|guicheweb|pensanoevento|sympla)[^"]+)"', html, re.I)))
    return links, None


def main():
    parser = argparse.ArgumentParser(description="Coleta de fontes aprovadas do Tuts Tuts.")
    parser.add_argument("--dias", type=int, default=7, help="Janela de dias para posts recentes do Instagram (padrão: 7).")
    parser.add_argument("--todos-mistos", action="store_true", help="Também listar os posts filtrados (não-eletrônicos) das casas mistas.")
    args = parser.parse_args()

    env = load_env()
    known_djs = load_known_djs()
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    md = [f"# Última coleta — {now_str}", ""]

    # 1. Instagram Business Discovery (dois níveis)
    token = env.get("META_ACCESS_TOKEN")
    ig_id = env.get("META_IG_ID")
    md.append("## 1. Instagram — Clubes e projetos eletrônicos (SC)")
    if token and ig_id:
        valid, days_left, exp_str = check_meta_token(token)
        status = f"válido até {exp_str} ({days_left} dias restantes)" if valid else f"INVÁLIDO ({exp_str})"
        md.append(f"- Status do token Meta: **{status}**")
        md.append(f"- DJs conhecidos carregados para filtro: **{len(known_djs)}**")
        if valid and days_left is not None and days_left <= 10:
            md.append("- **AVISO**: Renove o token Meta em breve!")
        md.append("")

        if valid:
            in_yaml_urls, reviewed_urls = load_tracked_urls()

            def post_status_tag(permalink):
                norm_u = (permalink or "").rstrip("/")
                if norm_u in in_yaml_urls:
                    return "[EM eventos.yaml]"
                if norm_u in reviewed_urls:
                    return "[REVISADO]"
                return "**[NOVO — REVISAR]**"

            # 1A. Foco eletrônico (sempre últimos 10 posts)
            ig_elec = fetch_instagram(token, ig_id, IG_HANDLES_ELETRONICA, args.dias, filter_mixed=False, limit=10)
            total_elec = 0
            total_new = 0
            for handle, posts, _, err in ig_elec:
                if err:
                    md.append(f"### @{handle} (erro: {err})")
                else:
                    total_elec += len(posts)
                    md.append(f"### @{handle} ({len(posts)} posts nos últimos {args.dias} dias)")
                    for p in posts:
                        tag = post_status_tag(p["permalink"])
                        if "NOVO" in tag:
                            total_new += 1
                        md.append(f"- {tag} `{p['date']}` · {p['permalink']} — {p['caption']}")

            # 1B. Casas mistas (com filtro eletrônico automático, últimos 10 posts)
            md.append("")
            md.append("## 2. Instagram — Casas mistas monitoradas (filtro eletrônico automático)")
            ig_mixed = fetch_instagram(token, ig_id, IG_HANDLES_MISTOS, args.dias, filter_mixed=True, known_djs=known_djs, limit=10)
            total_mixed_kept = 0
            total_mixed_skipped = 0
            for handle, kept, skipped, err in ig_mixed:
                if err:
                    md.append(f"### @{handle} (erro: {err})")
                else:
                    total_mixed_kept += len(kept)
                    total_mixed_skipped += len(skipped)
                    md.append(f"### @{handle} ({len(kept)} eletrônicos · {len(skipped)} não-eletrônicos filtrados)")
                    for p in kept:
                        tag = post_status_tag(p["permalink"])
                        if "NOVO" in tag:
                            total_new += 1
                        tags = ", ".join(p["matches"])
                        warn = f" · aviso: {', '.join(p['neg_hits'])}" if p["neg_hits"] else ""
                        md.append(f"- {tag} `{p['date']}` `[match: {tags}{warn}]` · {p['permalink']} — {p['caption']}")
                    if args.todos_mistos and skipped:
                        for p in skipped:
                            reason = f" ({', '.join(p['neg_hits'])})" if p["neg_hits"] else " (sem sinal eletrônico)"
                            md.append(f"  - ~~`{p['date']}`{reason} — {p['caption'][:120]}~~")

            print(
                f"[IG] {len(ig_elec)} eletrônicos ({total_elec} posts) + "
                f"{len(ig_mixed)} mistos ({total_mixed_kept} eletrônicos mantidos, {total_mixed_skipped} filtrados) | "
                f"NOVOS para revisar: {total_new} (token {status})"
            )
    else:
        md.append("- `META_ACCESS_TOKEN` ou `META_IG_ID` não configurado em `.env`.")
        print("[IG] Pulado (META_ACCESS_TOKEN / META_IG_ID ausentes)")

    # 3. VibeIndex + Descoberta assistida de novos locais
    md.append("")
    md.append("## 3. VibeIndex (Florianópolis) e descoberta assistida")
    vi_events, unseen, vi_err = fetch_vibeindex()
    if vi_err:
        md.append(f"- Erro: {vi_err}")
        print(f"[VibeIndex] Erro: {vi_err}")
    else:
        md.append(f"- {len(vi_events)} eventos listados no VibeIndex.")
        if unseen:
            md.append("- **Locais novos para triagem (não listados em `fontes.md`)**:")
            for v in unseen:
                md.append(f"  - {v}")
        print(f"[VibeIndex] {len(vi_events)} eventos, {len(unseen)} locais novos para triagem")

    # 4. Agenda Eletrônica (conferência cruzada apenas)
    md.append("")
    md.append("## 4. Agenda Eletrônica SC (conferência cruzada apenas)")
    ae_links, ae_err = fetch_agenda_eletronica()
    if ae_err:
        md.append(f"- Erro: {ae_err}")
        print(f"[Agenda Eletrônica] Erro: {ae_err}")
    else:
        md.append(f"- {len(ae_links)} links de tiqueteiras encontrados para conferência cruzada:")
        for l in ae_links[:25]:
            md.append(f"  - {l}")
        print(f"[Agenda Eletrônica] {len(ae_links)} links para conferência cruzada")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[OK] Resumo salvo em {OUT_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
