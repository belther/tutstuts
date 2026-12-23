#!/usr/bin/env python3
"""
Radar diário de perguntas e oportunidades de resposta orgânica para o Tuts Tuts.

Lê segredos exclusivamente de .env (nunca imprime tokens).
Gera um resumo acionável em log/radar-perguntas.md com:
  1. Comentários recebidos nos próprios posts do @tutstuts.agenda (Meta Graph API oficial).
  2. Posts recentes (últimas 48h por padrão) dos grandes clubes de SC com mais comentários
     (Business Discovery API oficial), prontos para revisão rápida no app.
  3. Tópicos recentes no Reddit (r/florianopolis, r/santa_catarina, r/brasil) com pessoas
     perguntando sobre festas eletrônicas, Réveillon ou clubes em SC.

Regra: apenas leitura/coleta. Nunca publica comentários nem envia DMs automaticamente.

Uso:
    python scripts/radar_perguntas.py
    python scripts/radar_perguntas.py --horas 72 --dias-reddit 14
"""

from __future__ import annotations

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
OUT_PATH = ROOT / "log" / "radar-perguntas.md"
GRAPH = "https://graph.facebook.com/v22.0"

CLUB_HANDLES = [
    "greenvalleybr",
    "surreal.park",
    "p12jurere",
    "terrazamusicpark",
    "dhunclub",
    "milkjurere",
    "poshcluboficial",
    "budahtech",
    "troopproject",
    "pista.clube",
    "ejoybrasil",
    "floripabardodeca",
    "islapraiabrava",
]

REDDIT_SEARCHES = [
    ("florianopolis", "eletronica OR techno OR house OR balada OR festa OR reveillon OR jurere OR p12 OR terraza"),
    ("santa_catarina", "eletronica OR techno OR greenvalley OR surreal OR balneario camboriu festa OR reveillon floripa"),
    ("brasil", "(florianopolis OR floripa OR balneario camboriu) (eletronica OR reveillon OR balada OR festa)"),
]

REDDIT_RELEVANCE_RE = re.compile(
    r"\b(eletronic|techno|house|trance|rave|balada|festa|reveillon|virada|club|clube|dj|pista|jurere|p12|terraza|greenvalley|surreal|dhun|conca|milk|posh|troop|role|noite)\b"
)

UA = "TutsTutsAgendaRadar/1.0 (+https://tutstuts.com.br/)"


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.lower()


def load_env() -> dict[str, str]:
    env: dict[str, str] = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def http_get_json(url: str, timeout: int = 25) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def parse_ig_timestamp(ts: str) -> datetime.datetime | None:
    if not ts:
        return None
    try:
        # Ex: 2026-12-22T22:10:00+0000
        if re.search(r"[+-]\d{4}$", ts):
            ts = ts[:-2] + ":" + ts[-2:]
        return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def fetch_own_posts_and_comments(ig_id: str, token: str) -> tuple[list[dict], str | None]:
    fields = (
        "id,caption,permalink,timestamp,like_count,comments_count,"
        "comments.limit(20){id,username,text,timestamp,replies.limit(5){id,username,text,timestamp}}"
    )
    url = f"{GRAPH}/{ig_id}/media?{urllib.parse.urlencode({'fields': fields, 'limit': 10, 'access_token': token})}"
    try:
        data = http_get_json(url)
        return data.get("data", []), None
    except urllib.error.HTTPError as e:
        return [], f"HTTP {e.code} ao ler posts próprios"
    except Exception as e:
        return [], f"Erro ao ler posts próprios: {type(e).__name__}"


def fetch_club_recent_posts(ig_id: str, token: str, hours: int) -> tuple[list[dict], list[str]]:
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=hours)
    results: list[dict] = []
    errors: list[str] = []

    for handle in CLUB_HANDLES:
        bd = (
            f"business_discovery.username({handle})"
            "{username,followers_count,media.limit(6){id,caption,permalink,timestamp,like_count,comments_count,media_type}}"
        )
        url = f"{GRAPH}/{ig_id}?{urllib.parse.urlencode({'fields': bd, 'access_token': token})}"
        try:
            data = http_get_json(url)
            profile = data.get("business_discovery") or {}
            media = (profile.get("media") or {}).get("data") or []
            for m in media:
                dt = parse_ig_timestamp(m.get("timestamp", ""))
                if dt and dt >= cutoff:
                    results.append(
                        {
                            "handle": handle,
                            "timestamp": dt,
                            "permalink": m.get("permalink", ""),
                            "comments_count": int(m.get("comments_count") or 0),
                            "like_count": int(m.get("like_count") or 0),
                            "caption": (m.get("caption") or "").strip(),
                            "media_type": m.get("media_type", ""),
                        }
                    )
        except urllib.error.HTTPError as e:
            errors.append(f"@{handle}: HTTP {e.code}")
        except Exception as e:
            errors.append(f"@{handle}: {type(e).__name__}")

    results.sort(key=lambda x: (x["comments_count"], x["timestamp"]), reverse=True)
    return results, errors


def fetch_reddit_questions(days: int) -> tuple[list[dict], list[str]]:
    cutoff_ts = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)).timestamp()
    seen: set[str] = set()
    posts: list[dict] = []
    errors: list[str] = []

    for sub, query in REDDIT_SEARCHES:
        params = urllib.parse.urlencode(
            {
                "q": query,
                "restrict_sr": "1",
                "sort": "new",
                "t": "month",
                "limit": "25",
            }
        )
        url = f"https://www.reddit.com/r/{sub}/search.json?{params}"
        try:
            data = http_get_json(url, timeout=20)
            children = (data.get("data") or {}).get("children") or []
            for child in children:
                p = child.get("data") or {}
                created = float(p.get("created_utc") or 0)
                if created < cutoff_ts:
                    continue
                permalink = p.get("permalink") or ""
                if not permalink or permalink in seen:
                    continue
                title = (p.get("title") or "").strip()
                selftext = (p.get("selftext") or "").strip()
                norm = normalize_text(f"{title} {selftext}")
                if not REDDIT_RELEVANCE_RE.search(norm):
                    continue
                seen.add(permalink)
                posts.append(
                    {
                        "subreddit": sub,
                        "title": title,
                        "selftext": selftext[:240].replace("\n", " "),
                        "url": f"https://www.reddit.com{permalink}",
                        "created_dt": datetime.datetime.fromtimestamp(created, tz=datetime.timezone.utc),
                        "num_comments": int(p.get("num_comments") or 0),
                        "score": int(p.get("score") or 0),
                    }
                )
        except urllib.error.HTTPError as e:
            errors.append(f"r/{sub}: HTTP {e.code}")
        except Exception as e:
            errors.append(f"r/{sub}: {type(e).__name__}")

    posts.sort(key=lambda x: x["created_dt"], reverse=True)
    return posts, errors


def snippet(text: str, limit: int = 160) -> str:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1].rstrip() + "…"


def main() -> None:
    parser = argparse.ArgumentParser(description="Radar diário de perguntas e posts quentes para o Tuts Tuts.")
    parser.add_argument("--horas", type=int, default=48, help="Janela em horas para posts recentes de clubes (padrão: 48).")
    parser.add_argument("--dias-reddit", type=int, default=14, help="Janela em dias para tópicos do Reddit (padrão: 14).")
    args = parser.parse_args()

    now_brt = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-3)))
    env = load_env()
    token = env.get("META_ACCESS_TOKEN", "")
    ig_id = env.get("META_IG_ID", "")

    own_posts: list[dict] = []
    own_err: str | None = None
    club_posts: list[dict] = []
    club_errs: list[str] = []

    if token and ig_id:
        own_posts, own_err = fetch_own_posts_and_comments(ig_id, token)
        club_posts, club_errs = fetch_club_recent_posts(ig_id, token, args.horas)
    else:
        own_err = "META_ACCESS_TOKEN ou META_IG_ID ausente em .env"

    reddit_posts, reddit_errs = fetch_reddit_questions(args.dias_reddit)

    lines: list[str] = [
        f"# Radar de Perguntas — Tuts Tuts ({now_brt.strftime('%Y-%m-%d %H:%M BRT')})",
        "",
        "> Uso: revise os itens abaixo e responda apenas o que for genuinamente útil. Lembrete: no Instagram, responda como `@tutstuts.agenda` sem colar URLs nos comentários (links não são clicáveis lá).",
        "",
        "---",
        "",
        "## 1. Posts e comentários no `@tutstuts.agenda`",
        "",
    ]

    if own_err:
        lines.append(f"- Aviso: {own_err}")
    elif not own_posts:
        lines.append("- Nenhum post encontrado ainda no `@tutstuts.agenda`.")
    else:
        for p in own_posts:
            dt = parse_ig_timestamp(p.get("timestamp", ""))
            dt_str = dt.astimezone(datetime.timezone(datetime.timedelta(hours=-3))).strftime("%d/%m %H:%M") if dt else "?"
            comments = (p.get("comments") or {}).get("data") or []
            lines.append(
                f"- **{dt_str}** | {p.get('like_count', 0)} curtidas, {p.get('comments_count', 0)} comentários | "
                f"[Abrir post]({p.get('permalink', '')}) — _{snippet(p.get('caption', ''), 100)}_"
            )
            for c in comments:
                user = c.get("username", "?")
                text = snippet(c.get("text", ""), 200)
                replies = (c.get("replies") or {}).get("data") or []
                status = "✅ respondido" if any(r.get("username") == "tutstuts.agenda" for r in replies) else "🟡 sem resposta"
                lines.append(f"  - {status} **@{user}**: {text}")

    lines.extend(
        [
            "",
            "---",
            "",
            f"## 2. Posts quentes dos grandes clubes (últimas {args.horas}h — ordenados por nº de comentários)",
            "",
        ]
    )

    if not club_posts:
        lines.append(f"- Nenhum post encontrado nas últimas {args.horas}h.")
    else:
        for cp in club_posts[:15]:
            dt_str = cp["timestamp"].astimezone(datetime.timezone(datetime.timedelta(hours=-3))).strftime("%d/%m %H:%M")
            lines.append(
                f"- **@{cp['handle']}** ({dt_str}) — **{cp['comments_count']} comentários**, {cp['like_count']} curtidas | "
                f"[Abrir no IG]({cp['permalink']})"
            )
            if cp["caption"]:
                lines.append(f"  - _{snippet(cp['caption'], 150)}_")

    if club_errs:
        lines.append("")
        lines.append(f"_Avisos de coleta IG: {', '.join(club_errs)}_")

    lines.extend(
        [
            "",
            "---",
            "",
            f"## 3. Perguntas recentes no Reddit (últimos {args.dias_reddit} dias — links clicáveis!)",
            "",
        ]
    )

    if not reddit_posts:
        lines.append(f"- Nenhum tópico relevante encontrado nos últimos {args.dias_reddit} dias.")
    else:
        for rp in reddit_posts[:15]:
            dt_str = rp["created_dt"].astimezone(datetime.timezone(datetime.timedelta(hours=-3))).strftime("%d/%m")
            lines.append(
                f"- **r/{rp['subreddit']}** ({dt_str}, {rp['num_comments']} comentários) — "
                f"[{rp['title']}]({rp['url']})"
            )
            if rp["selftext"]:
                lines.append(f"  - _{snippet(rp['selftext'], 160)}_")

    if reddit_errs:
        lines.append("")
        lines.append(f"_Avisos Reddit: {', '.join(reddit_errs)}_")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Radar salvo em {OUT_PATH}")
    print(f"Posts próprios: {len(own_posts)} | Posts de clubes ({args.horas}h): {len(club_posts)} | Tópicos Reddit ({args.dias_reddit}d): {len(reddit_posts)}")


if __name__ == "__main__":
    main()
