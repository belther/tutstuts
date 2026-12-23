#!/usr/bin/env python3
"""Publica um post de imagem única (1080x1350) no Instagram (@tutstuts.agenda) via Meta Graph API.

Por segurança, só publica quando --confirmar é passado explicitamente.
Nunca imprime nem registra tokens ou segredos.

Uso:
  python scripts/publicar_instagram.py --imagem log/flyers/post-01-lancamento.png --legenda-arquivo legenda.txt --confirmar
"""

from __future__ import annotations

import argparse
import tempfile
import time
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"
GRAPH = "https://graph.facebook.com/v22.0"


def load_env(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def ensure_jpeg(src: Path, dst: Path) -> Path:
    with Image.open(src) as im:
        rgb = im.convert("RGB")
        rgb.save(dst, format="JPEG", quality=95, subsampling=0)
    return dst


def get_page_token(page_id: str, user_token: str) -> str:
    r = requests.get(
        f"{GRAPH}/{page_id}",
        params={"fields": "access_token", "access_token": user_token},
        timeout=30,
    )
    r.raise_for_status()
    tok = r.json().get("access_token")
    if not tok:
        raise RuntimeError("Não foi possível obter o Page Access Token para upload temporário.")
    return tok


def upload_temp_photo(page_id: str, page_token: str, jpg_path: Path) -> str:
    with jpg_path.open("rb") as fh:
        r = requests.post(
            f"{GRAPH}/{page_id}/photos",
            data={"published": "false", "temporary": "true", "access_token": page_token},
            files={"source": (jpg_path.name, fh, "image/jpeg")},
            timeout=60,
        )
    r.raise_for_status()
    photo_id = r.json()["id"]
    r2 = requests.get(
        f"{GRAPH}/{photo_id}",
        params={"fields": "images", "access_token": page_token},
        timeout=30,
    )
    r2.raise_for_status()
    images = r2.json().get("images") or []
    if not images:
        raise RuntimeError("Meta não retornou URL da imagem temporária.")
    # Maior resolução primeiro
    images.sort(key=lambda x: x.get("width", 0) * x.get("height", 0), reverse=True)
    return images[0]["source"]


def publish_ig_photo(ig_id: str, user_token: str, image_url: str, caption: str, is_story: bool = False) -> dict:
    payload = {"image_url": image_url, "access_token": user_token}
    if is_story:
        payload["media_type"] = "STORIES"
    else:
        payload["caption"] = caption
    r = requests.post(
        f"{GRAPH}/{ig_id}/media",
        data=payload,
        timeout=60,
    )
    r.raise_for_status()
    creation_id = r.json()["id"]

    for _ in range(20):
        st = requests.get(
            f"{GRAPH}/{creation_id}",
            params={"fields": "status_code,status", "access_token": user_token},
            timeout=30,
        )
        st.raise_for_status()
        code = st.json().get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Container falhou: {st.json()}")
        time.sleep(2)

    pub = requests.post(
        f"{GRAPH}/{ig_id}/media_publish",
        data={"creation_id": creation_id, "access_token": user_token},
        timeout=60,
    )
    pub.raise_for_status()
    media_id = pub.json()["id"]

    info = requests.get(
        f"{GRAPH}/{media_id}",
        params={"fields": "id,permalink,timestamp", "access_token": user_token},
        timeout=30,
    )
    info.raise_for_status()
    return info.json()


def publish_fb_photo(page_id: str, page_token: str, jpg_path: Path, caption: str) -> dict:
    with jpg_path.open("rb") as fh:
        r = requests.post(
            f"{GRAPH}/{page_id}/photos",
            data={"caption": caption, "published": "true", "access_token": page_token},
            files={"source": (jpg_path.name, fh, "image/jpeg")},
            timeout=60,
        )
    r.raise_for_status()
    return r.json()


def main() -> None:
    parser = argparse.ArgumentParser(description="Publica imagem no Instagram (Feed/Story) e/ou Facebook Page via Meta Graph API.")
    parser.add_argument("--imagem", required=True, help="Caminho para PNG/JPG local.")
    parser.add_argument("--legenda-arquivo", help="Arquivo UTF-8 com a legenda (obrigatório para feed; opcional para --story).")
    parser.add_argument("--canal", choices=["instagram", "facebook", "ambos"], default="instagram", help="Onde publicar (padrão: instagram).")
    parser.add_argument("--story", action="store_true", help="Publica como Story no Instagram (1080x1920).")
    parser.add_argument("--confirmar", action="store_true", help="Obrigatório para realmente publicar.")
    args = parser.parse_args()

    img_path = Path(args.imagem)
    if not img_path.exists():
        raise SystemExit(f"Imagem não encontrada: {img_path}")
    if args.story and args.canal != "instagram":
        raise SystemExit("--story só é suportado com --canal instagram.")
    if not args.story and not args.legenda_arquivo:
        raise SystemExit("--legenda-arquivo é obrigatório para posts de feed.")
    caption = Path(args.legenda_arquivo).read_text(encoding="utf-8").strip() if args.legenda_arquivo else ""

    if not args.confirmar:
        print(f"[DRY-RUN] Nada publicado. Canal: {args.canal} | Story: {args.story}. Passe --confirmar para publicar.")
        print(f"Imagem: {img_path}")
        if caption:
            print(f"Legenda ({len(caption)} chars):\n{caption}")
        return

    env = load_env(ENV_PATH)
    user_token = env["META_ACCESS_TOKEN"]
    page_id = env["META_PAGE_ID"]
    ig_id = env["META_IG_ID"]

    with tempfile.TemporaryDirectory(prefix="tutstuts-meta-") as tmp:
        jpg = ensure_jpeg(img_path, Path(tmp) / f"{img_path.stem}.jpg")
        page_token = get_page_token(page_id, user_token)

        if args.canal in ("instagram", "ambos"):
            image_url = upload_temp_photo(page_id, page_token, jpg)
            result = publish_ig_photo(ig_id, user_token, image_url, caption, is_story=args.story)
            tipo = "IG STORY" if args.story else "INSTAGRAM"
            print(f"PUBLICADO ({tipo}) COM SUCESSO!")
            print("ID:", result.get("id"))
            print("Permalink:", result.get("permalink"))
            print("Timestamp:", result.get("timestamp"))

        if args.canal in ("facebook", "ambos"):
            fb_res = publish_fb_photo(page_id, page_token, jpg, caption)
            print("PUBLICADO (FACEBOOK PAGE) COM SUCESSO!")
            print("Photo ID:", fb_res.get("id"))
            print("Post ID:", fb_res.get("post_id"))


if __name__ == "__main__":
    main()
