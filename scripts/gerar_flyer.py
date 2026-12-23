#!/usr/bin/env python3
"""Gera flyers editoriais 1080x1350 (4:5) para o Instagram e Facebook do Tuts Tuts.

Uso:
  python scripts/gerar_flyer.py --modo lancamento --saida log/flyers/post-01-lancamento.png
  python scripts/gerar_flyer.py --modo agenda --cidade "Florianópolis" --de 2026-12-19 --ate 2026-12-28 --saida log/flyers/post-02-floripa.png
  python scripts/gerar_flyer.py --modo agenda --cidade "Camboriú,Balneário Camboriú" --de 2026-12-26 --ate 2026-12-31 --eyebrow "LITORAL SC · VERÃO" --titulo "Camboriú & BC" --saida log/flyers/post-03-camboriu.png
"""

from __future__ import annotations

import argparse
import html
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
EVENTOS_PATH = ROOT / "data" / "eventos.yaml"
RANKINGS_PATH = ROOT / "data" / "rankings.yaml"

MESES_PT = {
    1: "JAN", 2: "FEV", 3: "MAR", 4: "ABR", 5: "MAI", 6: "JUN",
    7: "JUL", 8: "AGO", 9: "SET", 10: "OUT", 11: "NOV", 12: "DEZ",
}
DIAS_SEM_PT = {
    0: "SEG", 1: "TER", 2: "QUA", 3: "QUI", 4: "SEX", 5: "SÁB", 6: "DOM",
}

REGIOES = {
    "grande-floripa": ["Florianópolis", "São José", "Palhoça", "Biguaçu", "Governador Celso Ramos"],
    "litoral-norte": ["Camboriú", "Balneário Camboriú", "Itajaí", "Porto Belo"],
    "sc": [],
}

ESTILO_COR = {
    "techno": ("#f472b6", "rgba(244, 114, 182, 0.35)", "rgba(244, 114, 182, 0.10)"),
    "melodic": ("#c084fc", "rgba(192, 132, 252, 0.35)", "rgba(192, 132, 252, 0.10)"),
    "progressive": ("#818cf8", "rgba(129, 140, 248, 0.35)", "rgba(129, 140, 248, 0.10)"),
    "house": ("#fbbf24", "rgba(251, 191, 36, 0.35)", "rgba(251, 191, 36, 0.10)"),
    "deep house": ("#fbbf24", "rgba(251, 191, 36, 0.35)", "rgba(251, 191, 36, 0.10)"),
    "tech house": ("#fb923c", "rgba(251, 146, 60, 0.35)", "rgba(251, 146, 60, 0.10)"),
    "psytrance": ("#2dd4bf", "rgba(45, 212, 191, 0.35)", "rgba(45, 212, 191, 0.10)"),
    "tribal": ("#fb7185", "rgba(251, 113, 133, 0.35)", "rgba(251, 113, 133, 0.10)"),
}


def find_browser() -> Path:
    candidates = [
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    ]
    for p in candidates:
        if p.exists():
            return p
    for name in ("chrome", "google-chrome", "chromium", "msedge"):
        found = shutil.which(name)
        if found:
            return Path(found)
    raise RuntimeError("Nenhum navegador Chromium (Chrome/Edge) encontrado para renderizar o PNG.")


def load_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def best_badge_for_event(ev: dict[str, Any], rankings: list[dict[str, Any]]) -> tuple[str, str] | None:
    """Retorna o principal selo de ranking (ano mais recente) encontrado no line-up ou clube."""
    lineup_keys = []
    for item in ev.get("lineup", []):
        for part in str(item).lower().split(" b2b "):
            lineup_keys.append(part.strip())
    club_key = str(ev.get("local", "")).strip().lower()

    for r in rankings:
        escopo = r.get("escopo")
        keys = lineup_keys if escopo == "artista" else [club_key]
        for ed in r.get("edicoes", []):
            entradas = ed.get("entradas") or {}
            for k in keys:
                if k in entradas:
                    pos = entradas[k]
                    rotulo = f"{r['rotulo']} {ed['ano']}"
                    if isinstance(pos, int) and pos > 0 and escopo == "clube":
                        rotulo = f"{r['rotulo']} · #{pos}"
                    return (rotulo, r.get("tipo", "ouro"))
    return None


def fmt_data_curta(iso: str) -> str:
    dt = datetime.strptime(iso, "%Y-%m-%d")
    return f"{DIAS_SEM_PT[dt.weekday()]} {dt.day:02d}/{dt.month:02d}"


def fmt_periodo(de: str | None, ate: str | None) -> str:
    if de and ate:
        d1 = datetime.strptime(de, "%Y-%m-%d")
        d2 = datetime.strptime(ate, "%Y-%m-%d")
        if d1.month == d2.month:
            return f"{d1.day:02d}–{d2.day:02d} {MESES_PT[d1.month]}"
        return f"{d1.day:02d} {MESES_PT[d1.month]} – {d2.day:02d} {MESES_PT[d2.month]}"
    if de:
        d1 = datetime.strptime(de, "%Y-%m-%d")
        return f"A PARTIR DE {d1.day:02d}/{d1.month:02d}"
    return "TEMPORADA"


BASE_CSS = """
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: 1080px; height: 1350px; overflow: hidden;
    background: #0d0d11; color: #f5f0e6;
    font-family: "Inter", system-ui, sans-serif;
  }
  .canvas {
    position: relative; width: 1080px; height: 1350px;
    padding: 88px 84px 86px;
    display: flex; flex-direction: column; justify-content: space-between;
    background:
      radial-gradient(720px 480px at 14% 6%, rgba(255, 106, 61, 0.22), transparent 62%),
      radial-gradient(660px 520px at 90% 18%, rgba(192, 132, 252, 0.18), transparent 60%),
      radial-gradient(640px 440px at 50% 96%, rgba(125, 211, 252, 0.11), transparent 64%),
      #0d0d11;
  }
  .canvas::before {
    content: ""; position: absolute; inset: 0;
    background-image:
      linear-gradient(rgba(255,255,255,0.024) 1px, transparent 1px),
      linear-gradient(90deg, rgba(255,255,255,0.024) 1px, transparent 1px);
    background-size: 60px 60px;
    mask-image: radial-gradient(circle at 50% 45%, black 35%, transparent 90%);
    pointer-events: none;
  }
  .top { position: relative; display: flex; align-items: center; justify-content: space-between; }
  .brand {
    font-family: "Fraunces", Georgia, serif; font-weight: 700; font-size: 50px;
    letter-spacing: -0.025em; line-height: 1; font-variation-settings: "opsz" 72;
  }
  .brand .slash {
    font-family: "JetBrains Mono", monospace; font-size: 35px; color: #ff6a3d;
    margin-left: 9px; letter-spacing: -0.1em;
  }
  .eyebrow {
    font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 18px;
    letter-spacing: 0.11em; text-transform: uppercase; color: #c084fc;
    background: rgba(192, 132, 252, 0.12); border: 1px solid rgba(192, 132, 252, 0.35);
    padding: 11px 20px; border-radius: 999px;
  }
  .footer {
    position: relative; display: flex; align-items: center; justify-content: space-between;
    padding-top: 24px; border-top: 1px solid #2b2b38;
  }
  .foot-left { font-family: "JetBrains Mono", monospace; font-size: 18px; color: #7dd3fc; letter-spacing: 0.03em; }
  .cta {
    font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 19px;
    text-transform: uppercase; letter-spacing: 0.08em; color: #0d0d11;
    background: #ff6a3d; padding: 15px 26px; border-radius: 999px;
  }
"""


def build_lancamento_html() -> str:
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,600;0,9..144,700;1,9..144,600&family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>
{BASE_CSS}
  .hero {{ position: relative; }}
  h1 {{
    font-family: "Fraunces", Georgia, serif; font-weight: 700; font-size: 86px;
    line-height: 1.04; letter-spacing: -0.03em; font-variation-settings: "opsz" 144;
  }}
  h1 em {{ font-style: italic; color: #ff6a3d; }}
  .sub {{ margin-top: 24px; font-size: 28px; line-height: 1.42; color: #b8b3c2; max-width: 820px; }}
  .pillars {{ display: grid; gap: 18px; margin-top: 36px; }}
  .pillar {{
    display: flex; align-items: center; gap: 24px;
    background: rgba(22, 22, 29, 0.92); border: 1px solid #2b2b38;
    border-radius: 18px; padding: 24px 28px;
  }}
  .num {{
    font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 23px;
    color: #ff6a3d; background: rgba(255, 106, 61, 0.13); border: 1px solid rgba(255, 106, 61, 0.35);
    width: 56px; height: 56px; border-radius: 14px; display: flex; align-items: center; justify-content: center; flex-shrink: 0;
  }}
  .pillar-text strong {{ display: block; font-size: 26px; font-weight: 600; margin-bottom: 4px; }}
  .pillar-text span {{ font-size: 21px; color: #a9a4b3; }}
  .genres {{ display: flex; flex-wrap: wrap; gap: 12px; margin-top: 28px; }}
  .tag {{
    font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 16px;
    text-transform: uppercase; letter-spacing: 0.08em; padding: 10px 17px; border-radius: 8px; border: 1px solid;
  }}
</style></head><body>
  <div class="canvas">
    <div class="top">
      <div class="brand">Tuts Tuts<span class="slash">///</span></div>
      <div class="eyebrow">No ar · 2026</div>
    </div>
    <div class="hero">
      <h1>A agenda eletrônica <em>sem ruído</em>.</h1>
      <p class="sub">Festas, clubes e festivais confirmados em um calendário direto ao ponto — sem depender do algoritmo.</p>
      <div class="pillars">
        <div class="pillar"><div class="num">01</div><div class="pillar-text"><strong>Só o que importa</strong><span>Data, horário, local, line-up e estilo — tudo verificado.</span></div></div>
        <div class="pillar"><div class="num">02</div><div class="pillar-text"><strong>Filtre do seu jeito</strong><span>Busque por DJ, cidade, período no calendário ou estilo.</span></div></div>
        <div class="pillar"><div class="num">03</div><div class="pillar-text"><strong>Direto pra fonte oficial</strong><span>Link do organizador ou bilheteria em cada evento.</span></div></div>
      </div>
      <div class="genres">
        <span class="tag" style="color:#fbbf24;border-color:rgba(251,191,36,.35);background:rgba(251,191,36,.09)">House</span>
        <span class="tag" style="color:#fb923c;border-color:rgba(251,146,60,.35);background:rgba(251,146,60,.09)">Tech House</span>
        <span class="tag" style="color:#f472b6;border-color:rgba(244,114,182,.35);background:rgba(244,114,182,.09)">Techno</span>
        <span class="tag" style="color:#c084fc;border-color:rgba(192,132,252,.35);background:rgba(192,132,252,.09)">Melodic</span>
        <span class="tag" style="color:#818cf8;border-color:rgba(129,140,248,.35);background:rgba(129,140,248,.09)">Progressive</span>
        <span class="tag" style="color:#2dd4bf;border-color:rgba(45,212,191,.35);background:rgba(45,212,191,.09)">Psytrance</span>
      </div>
    </div>
    <div class="footer">
      <div class="foot-left">Começando por Floripa &amp; Litoral SC</div>
      <div class="cta">Link na bio →</div>
    </div>
  </div>
</body></html>"""


def build_agenda_html(
    eventos: list[dict[str, Any]],
    total_matching: int,
    rankings: list[dict[str, Any]],
    eyebrow: str,
    titulo: str,
    subtitulo: str,
) -> str:
    cards_html = []
    for ev in eventos:
        data_txt = fmt_data_curta(ev["data"])
        hora = ev.get("inicio", "")
        nome = html.escape(ev["nome"])
        local = html.escape(ev["local"])
        bairro = ev.get("bairro")
        local_full = f"{local} · {html.escape(bairro)}" if bairro else local
        lineup = [str(x) for x in ev.get("lineup", [])]
        lineup_str = html.escape(", ".join(lineup[:3]) + (f" +{len(lineup)-3}" if len(lineup) > 3 else ""))

        pills = []
        badge = best_badge_for_event(ev, rankings)
        if badge:
            b_txt, b_tipo = badge
            b_col = "#ffd166" if b_tipo == "ouro" else "#6ee7b7"
            b_bg = "rgba(255,209,102,0.12)" if b_tipo == "ouro" else "rgba(110,231,183,0.12)"
            pills.append(
                f'<span class="pill" style="color:{b_col};border-color:{b_col};background:{b_bg}">{html.escape(b_txt)}</span>'
            )
        for st in (ev.get("estilos") or [])[:2]:
            col, brd, bg = ESTILO_COR.get(st.lower(), ("#a9a4b3", "#2b2b38", "rgba(255,255,255,0.04)"))
            pills.append(
                f'<span class="pill" style="color:{col};border-color:{brd};background:{bg}">{html.escape(st)}</span>'
            )

        cards_html.append(f"""
        <div class="ev">
          <div class="ev-when">
            <span class="ev-date">{data_txt}</span>
            <span class="ev-time">{html.escape(hora)}</span>
          </div>
          <div class="ev-body">
            <div class="ev-title">{nome}</div>
            <div class="ev-meta">{local_full}</div>
            <div class="ev-lineup">{lineup_str}</div>
            <div class="ev-pills">{"".join(pills)}</div>
          </div>
        </div>""")

    extra = total_matching - len(eventos)
    foot_left = (
        f"+ {extra} outros eventos confirmados no site"
        if extra > 0
        else "Horários completos e links oficiais no site"
    )

    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,600;0,9..144,700;1,9..144,600&family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>
{BASE_CSS}
  .head {{ position: relative; margin-top: 14px; }}
  h1 {{
    font-family: "Fraunces", Georgia, serif; font-weight: 700; font-size: 68px;
    line-height: 1.04; letter-spacing: -0.025em; font-variation-settings: "opsz" 120;
  }}
  .sub {{ margin-top: 10px; font-size: 24px; color: #b8b3c2; }}
  .list {{ position: relative; display: flex; flex-direction: column; gap: 14px; margin: 22px 0 auto; }}
  .ev {{
    display: grid; grid-template-columns: 162px 1fr; gap: 22px; align-items: start;
    background: rgba(22, 22, 29, 0.92); border: 1px solid #2b2b38;
    border-radius: 16px; padding: 18px 24px;
  }}
  .ev-when {{ display: flex; flex-direction: column; gap: 4px; padding-top: 3px; }}
  .ev-date {{ font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 20px; color: #ff6a3d; }}
  .ev-time {{ font-family: "JetBrains Mono", monospace; font-weight: 500; font-size: 17px; color: #a9a4b3; }}
  .ev-body {{ min-width: 0; display: flex; flex-direction: column; gap: 5px; }}
  .ev-title {{
    font-family: "Fraunces", Georgia, serif; font-weight: 700; font-size: 26px; line-height: 1.18;
    color: #f5f0e6; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }}
  .ev-meta {{ font-size: 19px; color: #a9a4b3; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .ev-lineup {{ font-size: 18px; color: #dcd6ca; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .ev-pills {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 4px; }}
  .pill {{
    font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 13px;
    text-transform: uppercase; letter-spacing: 0.06em; padding: 4px 10px; border-radius: 6px; border: 1px solid;
  }}
</style></head><body>
  <div class="canvas">
    <div class="top">
      <div class="brand">Tuts Tuts<span class="slash">///</span></div>
      <div class="eyebrow">{html.escape(eyebrow)}</div>
    </div>
    <div class="head">
      <h1>{html.escape(titulo)}</h1>
      <p class="sub">{html.escape(subtitulo)}</p>
    </div>
    <div class="list">
      {"".join(cards_html)}
    </div>
    <div class="footer">
      <div class="foot-left">{html.escape(foot_left)}</div>
      <div class="cta">Link na bio →</div>
    </div>
  </div>
</body></html>"""


def build_capa_fb_html() -> str:
    pills = [
        ("HOUSE", *ESTILO_COR["house"]),
        ("TECH HOUSE", *ESTILO_COR["tech house"]),
        ("TECHNO", *ESTILO_COR["techno"]),
        ("MELODIC", *ESTILO_COR["melodic"]),
        ("PROGRESSIVE", *ESTILO_COR["progressive"]),
        ("PSYTRANCE", *ESTILO_COR["psytrance"]),
        ("TRIBAL", *ESTILO_COR["tribal"]),
    ]
    pills_html = "".join(
        f'<span class="pill" style="color:{fg};border-color:{bd};background:{bg};">{lbl}</span>'
        for lbl, fg, bd, bg in pills
    )
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8" />
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1640px; height: 624px; overflow: hidden;
    background: #0d0d11; color: #f5f0e6;
    font-family: "Inter", system-ui, sans-serif;
  }}
  .cover {{
    position: relative; width: 1640px; height: 624px;
    padding: 56px 210px;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    text-align: center; gap: 26px;
    background:
      radial-gradient(680px 420px at 18% 12%, rgba(255, 106, 61, 0.24), transparent 62%),
      radial-gradient(660px 420px at 84% 18%, rgba(192, 132, 252, 0.20), transparent 62%),
      radial-gradient(640px 360px at 50% 98%, rgba(125, 211, 252, 0.12), transparent 65%),
      #0d0d11;
  }}
  .cover::before {{
    content: ""; position: absolute; inset: 0;
    background-image:
      linear-gradient(rgba(255,255,255,0.028) 1px, transparent 1px),
      linear-gradient(90deg, rgba(255,255,255,0.028) 1px, transparent 1px);
    background-size: 52px 52px;
    mask-image: radial-gradient(circle at 50% 50%, black 40%, transparent 92%);
    pointer-events: none;
  }}
  .eyebrow {{
    position: relative;
    font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 16px;
    letter-spacing: 0.14em; text-transform: uppercase; color: #c084fc;
    background: rgba(192, 132, 252, 0.12); border: 1px solid rgba(192, 132, 252, 0.35);
    padding: 9px 22px; border-radius: 999px;
  }}
  .brand {{
    position: relative;
    font-family: "Fraunces", Georgia, serif; font-weight: 700; font-size: 108px;
    letter-spacing: -0.03em; line-height: 0.96; font-variation-settings: "opsz" 144;
    color: #f5f0e6;
  }}
  .brand .slash {{
    font-family: "JetBrains Mono", monospace; font-size: 74px; color: #ff6a3d;
    margin-left: 14px; letter-spacing: -0.1em;
  }}
  .sub {{
    position: relative;
    font-size: 25px; font-weight: 400; color: #d6d0c4; letter-spacing: -0.01em;
    max-width: 1180px; line-height: 1.35;
  }}
  .pills {{
    position: relative; display: flex; flex-wrap: wrap; justify-content: center; gap: 10px;
    margin-top: 2px;
  }}
  .pill {{
    font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 14px;
    letter-spacing: 0.08em; padding: 7px 15px; border-radius: 999px; border: 1px solid;
  }}
  .url-bar {{
    position: relative; margin-top: 6px;
    display: inline-flex; align-items: center; gap: 14px;
    font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 20px;
    letter-spacing: 0.06em; color: #0d0d11; background: #ff6a3d;
    padding: 12px 28px; border-radius: 999px;
  }}
</style>
</head>
<body>
  <div class="cover">
    <div class="eyebrow">FLORIANÓPOLIS · BALNEÁRIO CAMBORIÚ · SC</div>
    <div class="brand">Tuts Tuts<span class="slash">//</span></div>
    <div class="sub">Agenda independente de música eletrônica — só fatos confirmados, sem algoritmo.</div>
    <div class="pills">{pills_html}</div>
    <div class="url-bar">tutstuts.com.br</div>
  </div>
</body>
</html>"""


def _short_event_label(ev: dict[str, Any]) -> str:
    local = str(ev.get("local") or "").strip()
    nome = str(ev.get("nome") or "").strip()
    lineup = [str(x).strip() for x in (ev.get("lineup") or []) if "confirmar" not in str(x).lower() and "ver na fonte" not in str(x).lower() and "residentes" not in str(x).lower()]
    if "Bar do Deca" in local:
        return f"Bar do Deca ({ev.get('inicio', '')[:2]}h)"
    if "EJOY" in nome:
        head = f" ({lineup[0]})" if lineup else ""
        return f"{'Pré-Réveillon EJOY' if 'Pré' in nome else 'Réveillon EJOY'}{head}"
    if "TROOP" in nome:
        head = f" ({lineup[0]})" if lineup else ""
        return f"TROOP{head}"
    if "Dhun Tour" in nome:
        head = f" ({lineup[0]})" if lineup else ""
        return f"Dhun Tour{head}"
    if "Budah Tech" in nome:
        head = f" ({lineup[0]})" if lineup else ""
        return f"Budah Tech{head}"
    if "Safari Beach" in nome:
        head = f" ({lineup[0]})" if lineup else ""
        return f"Safari Beach{head}"
    if "DNA Art Car" in nome:
        head = f" ({lineup[0]})" if lineup else ""
        return f"DNA Art Car{head}"
    short_local = local.replace(" Music Park", "").replace(" (Speedway Music Park)", "").replace(" Restaurante & Club", "").replace(" Club", "")
    if lineup:
        return f"{short_local} ({lineup[0]})"
    return short_local or nome


def build_story_destaque_html(tema: str, eventos_all: list[dict[str, Any]], de: str | None = None, ate: str | None = None) -> tuple[str, list[dict[str, Any]]]:
    matched: list[dict[str, Any]] = []
    if tema == "como-funciona":
        cfg = {
            "eyebrow": "TUTS TUTS · COMO FUNCIONA",
            "titulo": "Sem algoritmo.<br>Só o rolê.",
            "sub": "Agenda independente de música eletrônica em Florianópolis, Balneário Camboriú e região.",
            "cards": [
                ("01 · FATOS CONFIRMADOS", "Data, horário, local, lineup e estilo — direto das fontes oficiais, sem enrolação."),
                ("02 · FILTROS NO CALENDÁRIO", "Filtra por cidade, escolhe o período (De/Até) ou vai direto no seu estilo eletrônico."),
                ("03 · LINK DIRETO", "Cada evento leva direto para o organizador ou tiqueteira oficial."),
            ],
        }
    elif tema == "floripa":
        d_ini, d_fim = de or "2026-12-26", ate or "2026-12-31"
        matched = filter_events(eventos_all, REGIOES["grande-floripa"], d_ini, d_fim, None)
        by_day: dict[str, list[str]] = {}
        for ev in matched:
            k = fmt_data_curta(ev["data"])
            by_day.setdefault(k, []).append(_short_event_label(ev))
        cards = [(k, " · ".join(v)) for k, v in by_day.items()]
        cfg = {
            "eyebrow": f"GRANDE FLORIPA · {fmt_periodo(d_ini, d_fim)}",
            "titulo": "Agenda da Semana<br>em Floripa & Região",
            "sub": f"{len(matched)} festas eletrônicas confirmadas na Ilha, São José e Governador Celso Ramos.",
            "cards": cards,
        }
    elif tema == "camboriu":
        d_ini, d_fim = de or "2026-12-26", ate or "2026-12-31"
        matched = filter_events(eventos_all, REGIOES["litoral-norte"], d_ini, d_fim, None)
        by_day = {}
        for ev in matched:
            k = fmt_data_curta(ev["data"])
            by_day.setdefault(k, []).append(_short_event_label(ev))
        cards = [(k, " · ".join(v)) for k, v in by_day.items()]
        cfg = {
            "eyebrow": f"LITORAL NORTE SC · {fmt_periodo(d_ini, d_fim)}",
            "titulo": "Camboriú, BC<br>& Praia Brava",
            "sub": f"{len(matched)} eventos eletrônicos confirmados em Camboriú, BC e Itajaí.",
            "cards": cards,
        }
    else:  # reveillon
        d_ini, d_fim = de or "2026-12-31", ate or "2026-12-31"
        matched = filter_events(eventos_all, None, d_ini, d_fim, None)
        by_city: dict[str, list[str]] = {}
        for ev in matched:
            cid = str(ev.get("cidade") or "Florianópolis").upper()
            by_city.setdefault(cid, []).append(_short_event_label(ev))
        cards = [(k, " · ".join(v)) for k, v in by_city.items()]
        cfg = {
            "eyebrow": "VIRADA 2026 → 2027 · SC",
            "titulo": "Onde passar<br>o 31/12 em SC",
            "sub": f"{len(matched)} festas eletrônicas confirmadas no dia 31/12 em Santa Catarina.",
            "cards": cards,
        }
    compact = len(cfg["cards"]) >= 5
    card_pad = "20px 28px" if compact else "28px 34px"
    card_gap = "14px" if compact else "22px"
    txt_size = "23px" if compact else "26px"
    cards_html = "".join(
        f'<div class="scard"><div class="stag">{html.escape(k)}</div><div class="stxt">{html.escape(v)}</div></div>'
        for k, v in cfg["cards"]
    )
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8" />
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px; height: 1920px; overflow: hidden;
    background: #0d0d11; color: #f5f0e6;
    font-family: "Inter", system-ui, sans-serif;
  }}
  .story {{
    position: relative; width: 1080px; height: 1920px;
    padding: 215px 80px 235px;
    display: flex; flex-direction: column; justify-content: space-between;
    background:
      radial-gradient(760px 560px at 14% 8%, rgba(255, 106, 61, 0.24), transparent 62%),
      radial-gradient(680px 560px at 90% 22%, rgba(192, 132, 252, 0.20), transparent 60%),
      radial-gradient(660px 480px at 50% 92%, rgba(125, 211, 252, 0.12), transparent 65%),
      #0d0d11;
  }}
  .story::before {{
    content: ""; position: absolute; inset: 0;
    background-image:
      linear-gradient(rgba(255,255,255,0.025) 1px, transparent 1px),
      linear-gradient(90deg, rgba(255,255,255,0.025) 1px, transparent 1px);
    background-size: 60px 60px;
    mask-image: radial-gradient(circle at 50% 48%, black 38%, transparent 92%);
    pointer-events: none;
  }}
  .top {{ position: relative; display: flex; flex-direction: column; gap: 20px; }}
  .brand-row {{ display: flex; align-items: center; justify-content: space-between; }}
  .brand {{
    font-family: "Fraunces", Georgia, serif; font-weight: 700; font-size: 44px;
    letter-spacing: -0.025em; line-height: 1; font-variation-settings: "opsz" 72;
  }}
  .brand .slash {{
    font-family: "JetBrains Mono", monospace; font-size: 30px; color: #ff6a3d;
    margin-left: 8px; letter-spacing: -0.1em;
  }}
  .eyebrow {{
    font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 17px;
    letter-spacing: 0.11em; text-transform: uppercase; color: #c084fc;
    background: rgba(192, 132, 252, 0.12); border: 1px solid rgba(192, 132, 252, 0.35);
    padding: 10px 18px; border-radius: 999px; align-self: flex-start;
  }}
  h1 {{
    font-family: "Fraunces", Georgia, serif; font-weight: 700; font-size: 76px;
    line-height: 1.02; letter-spacing: -0.03em; font-variation-settings: "opsz" 144;
    color: #f5f0e6;
  }}
  .sub {{ font-size: 26px; line-height: 1.35; color: #c8c2b6; max-width: 890px; }}
  .cards {{ position: relative; display: flex; flex-direction: column; gap: {card_gap}; }}
  .scard {{
    background: rgba(24, 24, 34, 0.86); border: 1px solid #2e2e3d;
    border-radius: 20px; padding: {card_pad};
    display: flex; flex-direction: column; gap: 7px;
  }}
  .stag {{
    font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 17px;
    letter-spacing: 0.1em; color: #ff6a3d;
  }}
  .stxt {{ font-size: {txt_size}; line-height: 1.32; color: #f5f0e6; font-weight: 500; }}
  .foot {{
    position: relative; display: flex; align-items: center; justify-content: space-between;
    padding-top: 24px; border-top: 1px solid #2b2b38;
  }}
  .foot-url {{
    font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 25px;
    color: #7dd3fc; letter-spacing: 0.03em;
  }}
  .foot-cta {{
    font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 19px;
    letter-spacing: 0.08em; color: #0d0d11; background: #ff6a3d;
    padding: 15px 26px; border-radius: 999px;
  }}
</style>
</head>
<body>
  <div class="story">
    <div class="top">
      <div class="brand-row">
        <div class="brand">Tuts Tuts<span class="slash">//</span></div>
      </div>
      <div class="eyebrow">{cfg['eyebrow']}</div>
      <h1>{cfg['titulo']}</h1>
      <div class="sub">{cfg['sub']}</div>
    </div>
    <div class="cards">{cards_html}</div>
    <div class="foot">
      <div class="foot-url">tutstuts.com.br</div>
      <div class="foot-cta">LINK NA BIO ↗</div>
    </div>
  </div>
</body>
</html>""", matched


def render_html_to_png(html_content: str, out_png: Path, width: int = 1080, height: int = 1350) -> None:
    browser = find_browser()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="tutstuts-flyer-") as tmp:
        tmp_path = Path(tmp)
        html_file = tmp_path / "flyer.html"
        prof_dir = tmp_path / "profile"
        html_file.write_text(html_content, encoding="utf-8")
        cmd = [
            str(browser),
            "--headless=new",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={prof_dir}",
            "--disable-gpu",
            "--hide-scrollbars",
            f"--window-size={width},{height}",
            "--force-device-scale-factor=1",
            "--virtual-time-budget=5000",
            f"--screenshot={out_png.resolve()}",
            html_file.resolve().as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0 or not out_png.exists():
            raise RuntimeError(f"Falha ao renderizar PNG ({res.returncode}): {res.stderr}")


def filter_events(
    eventos: list[dict[str, Any]],
    cidades: list[str] | None,
    de: str | None,
    ate: str | None,
    estilo: str | None,
) -> list[dict[str, Any]]:
    out = []
    cidades_norm = {c.strip().lower() for c in cidades} if cidades else None
    estilo_norm = estilo.strip().lower() if estilo else None
    for ev in eventos:
        if ev.get("status") == "cancelado":
            continue
        d = ev.get("data", "")
        if de and d < de:
            continue
        if ate and d > ate:
            continue
        cid = str(ev.get("cidade") or "Florianópolis").strip().lower()
        if cidades_norm and cid not in cidades_norm:
            continue
        if estilo_norm:
            ests = [str(x).lower() for x in (ev.get("estilos") or [])]
            if estilo_norm not in ests:
                continue
        out.append(ev)
    out.sort(key=lambda e: (e.get("data", ""), e.get("inicio", "")))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Gerador de flyers 1080x1350 do Tuts Tuts.")
    parser.add_argument("--modo", choices=["lancamento", "agenda", "capa-fb", "story-destaque"], required=True)
    parser.add_argument("--tema", choices=["como-funciona", "floripa", "camboriu", "reveillon"], help="Tema para --modo story-destaque.")
    parser.add_argument("--regiao", choices=list(REGIOES.keys()), help="Região canônica (grande-floripa, litoral-norte, sc).")
    parser.add_argument("--cidade", help="Uma ou mais cidades separadas por vírgula (ignorado se --regiao for passado).")
    parser.add_argument("--de", help="Data inicial YYYY-MM-DD.")
    parser.add_argument("--ate", help="Data final YYYY-MM-DD.")
    parser.add_argument("--estilo", help="Filtrar por estilo (ex.: techno, house).")
    parser.add_argument("--limite", type=int, default=5, help="Máximo de eventos no flyer (padrão: 5, máx recomendado: 6).")
    parser.add_argument("--eyebrow", help="Texto do selo no canto superior direito.")
    parser.add_argument("--titulo", help="Título principal do flyer.")
    parser.add_argument("--subtitulo", help="Subtítulo abaixo do título.")
    parser.add_argument("--saida", required=True, help="Caminho do arquivo PNG de saída.")
    args = parser.parse_args()

    out_png = Path(args.saida)
    if args.modo == "lancamento":
        html_doc = build_lancamento_html()
        render_html_to_png(html_doc, out_png)
        print(f"OK: {out_png} (1080x1350, lancamento)")
        return
    if args.modo == "capa-fb":
        html_doc = build_capa_fb_html()
        render_html_to_png(html_doc, out_png, width=1640, height=624)
        print(f"OK: {out_png} (1640x624, capa-fb)")
        return
    if args.modo == "story-destaque":
        if not args.tema:
            raise SystemExit("Informe --tema para --modo story-destaque.")
        eventos_all = load_yaml(EVENTOS_PATH) or []
        html_doc, matched_story = build_story_destaque_html(args.tema, eventos_all, args.de, args.ate)
        render_html_to_png(html_doc, out_png, width=1080, height=1920)
        print(f"OK: {out_png} (1080x1920, story-destaque:{args.tema}, {len(matched_story)} eventos de eventos.yaml)")
        for ev in matched_story:
            print(f"  [MANIFESTO] {ev.get('data')} {ev.get('inicio')} | {ev.get('cidade')} | {ev.get('local')} — {ev.get('nome')}")
        return

    eventos_all = load_yaml(EVENTOS_PATH) or []
    rankings = (load_yaml(RANKINGS_PATH) or {}).get("listas", [])
    if args.regiao:
        cidades = REGIOES[args.regiao] or None
    else:
        cidades = [c.strip() for c in args.cidade.split(",")] if args.cidade else None
    matched = filter_events(eventos_all, cidades, args.de, args.ate, args.estilo)
    if not matched:
        raise SystemExit("Nenhum evento encontrado para os filtros informados.")

    # Prioriza eventos com selo de ranking mantendo ordem cronológica nos escolhidos
    limite = max(1, min(args.limite, 6))
    if len(matched) > limite:
        scored = sorted(
            matched,
            key=lambda e: (0 if best_badge_for_event(e, rankings) else 1, e.get("data", ""), e.get("inicio", "")),
        )
        selected = sorted(scored[:limite], key=lambda e: (e.get("data", ""), e.get("inicio", "")))
    else:
        selected = matched

    periodo_txt = fmt_periodo(args.de, args.ate)
    eyebrow = args.eyebrow or f"AGENDA · {periodo_txt}"
    titulo = args.titulo or (cidades[0] if cidades and len(cidades) == 1 else "Agenda Eletrônica")
    if args.subtitulo:
        subtitulo = args.subtitulo
    elif args.estilo:
        subtitulo = f"Destaques de {args.estilo} confirmados ({periodo_txt.lower()})."
    else:
        subtitulo = f"Destaques confirmados ({periodo_txt.lower()}) — horários e links no site."

    html_doc = build_agenda_html(selected, len(matched), rankings, eyebrow, titulo, subtitulo)
    render_html_to_png(html_doc, out_png)
    print(f"OK: {out_png} (1080x1350, {len(selected)}/{len(matched)} eventos)")


if __name__ == "__main__":
    main()
