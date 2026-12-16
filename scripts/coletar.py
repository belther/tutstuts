#!/usr/bin/env python3
"""
Coleta repetível das fontes aprovadas do Tuts Tuts (Florianópolis e região).

Lê segredos exclusivamente de .env (nunca imprime tokens).
Gera um resumo em log/ultima-coleta.md para revisão e atualização de data/eventos.yaml.

Uso:
    python scripts/coletar.py
    python scripts/coletar.py --dias 7
"""

import argparse
import datetime
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"
OUT_PATH = ROOT / "log" / "ultima-coleta.md"

IG_HANDLES_SC = [
    "surreal.park",
    "p12jurere",
    "greenvalleybr",
    "terrazamusicpark",
    "dhunclub",
    "concaclub",
    "bcintrance",
    "troopproject",
]

KNOWN_VENUES = {
    "p12", "greenvalley", "surreal park", "terraza", "stage music park",
    "music park", "dhun club", "conca club", "posh club", "milk", "milk club",
    "arena opus", "safari beach", "recanto xanahi", "clássico da mole",
    "fazenda alca", "boulevard", "nidus bar", "arena fafa",
}

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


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


def fetch_instagram(token, ig_id, days_back):
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days_back)
    results = []
    for handle in IG_HANDLES_SC:
        fields = f"business_discovery.username({handle}){{username,name,media.limit(5){{caption,timestamp,permalink}}}}"
        url = f"https://graph.facebook.com/v27.0/{ig_id}?" + urllib.parse.urlencode({
            "fields": fields,
            "access_token": token,
        })
        try:
            bd = http_get_json(url).get("business_discovery", {})
            posts = []
            for m in bd.get("media", {}).get("data", []):
                ts = m.get("timestamp", "")
                try:
                    dt = datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S%z")
                except Exception:
                    dt = None
                if dt is None or dt >= cutoff:
                    cap = re.sub(r"\s+", " ", m.get("caption") or "").strip()
                    posts.append({
                        "date": ts[:10],
                        "permalink": m.get("permalink", ""),
                        "caption": cap[:220],
                    })
            results.append((handle, posts, None))
        except urllib.error.HTTPError as e:
            results.append((handle, [], f"HTTP {e.code}"))
        except Exception as e:
            results.append((handle, [], type(e).__name__))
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
    args = parser.parse_args()

    env = load_env()
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    md = [f"# Última coleta — {now_str}", ""]

    # 1. Instagram Business Discovery
    token = env.get("META_ACCESS_TOKEN")
    ig_id = env.get("META_IG_ID")
    md.append("## 1. Instagram (fontes aprovadas SC)")
    if token and ig_id:
        valid, days_left, exp_str = check_meta_token(token)
        status = f"válido até {exp_str} ({days_left} dias restantes)" if valid else f"INVÁLIDO ({exp_str})"
        md.append(f"- Status do token Meta: **{status}**")
        if valid and days_left is not None and days_left <= 10:
            md.append("- **AVISO**: Renove o token Meta em breve!")
        md.append("")
        if valid:
            ig_res = fetch_instagram(token, ig_id, args.dias)
            total_posts = 0
            for handle, posts, err in ig_res:
                if err:
                    md.append(f"### @{handle} (erro: {err})")
                else:
                    total_posts += len(posts)
                    md.append(f"### @{handle} ({len(posts)} posts nos últimos {args.dias} dias)")
                    for p in posts:
                        md.append(f"- `{p['date']}` · {p['permalink']} — {p['caption']}")
            print(f"[IG] {len(ig_res)} perfis lidos, {total_posts} posts recentes (token {status})")
    else:
        md.append("- `META_ACCESS_TOKEN` ou `META_IG_ID` não configurado em `.env`.")
        print("[IG] Pulado (META_ACCESS_TOKEN / META_IG_ID ausentes)")

    # 2. VibeIndex + Descoberta assistida de novos locais
    md.append("")
    md.append("## 2. VibeIndex (Florianópolis) e descoberta assistida")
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

    # 3. Agenda Eletrônica (conferência cruzada apenas)
    md.append("")
    md.append("## 3. Agenda Eletrônica SC (conferência cruzada apenas)")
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
