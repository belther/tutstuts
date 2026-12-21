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


def publish_ig_photo(ig_id: str, user_token: str, image_url: str, caption: str) -> dict:
    r = requests.post(
        f"{GRAPH}/{ig_id}/media",
        data={"image_url": image_url, "caption": caption, "access_token": user_token},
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


def main() -> None:
    parser = argparse.ArgumentParser(description="Publica imagem única no Instagram via Meta Graph API.")
    parser.add_argument("--imagem", required=True, help="Caminho para PNG/JPG local.")
    parser.add_argument("--legenda-arquivo", required=True, help="Arquivo UTF-8 com a legenda.")
    parser.add_argument("--confirmar", action="store_true", help="Obrigatório para realmente publicar.")
    args = parser.parse_args()

    img_path = Path(args.imagem)
    cap_path = Path(args.legenda_arquivo)
    if not img_path.exists():
        raise SystemExit(f"Imagem não encontrada: {img_path}")
    caption = cap_path.read_text(encoding="utf-8").strip()

    if not args.confirmar:
        print("[DRY-RUN] Nada publicado. Passe --confirmar para publicar.")
        print(f"Imagem: {img_path}")
        print(f"Legenda ({len(caption)} chars):\n{caption}")
        return

    env = load_env(ENV_PATH)
    user_token = env["META_ACCESS_TOKEN"]
    page_id = env["META_PAGE_ID"]
    ig_id = env["META_IG_ID"]

    with tempfile.TemporaryDirectory(prefix="tutstuts-ig-") as tmp:
        jpg = ensure_jpeg(img_path, Path(tmp) / f"{img_path.stem}.jpg")
        page_token = get_page_token(page_id, user_token)
        image_url = upload_temp_photo(page_id, page_token, jpg)
        result = publish_ig_photo(ig_id, user_token, image_url, caption)

    print("PUBLICADO COM SUCESSO!")
    print("ID:", result.get("id"))
    print("Permalink:", result.get("permalink"))
    print("Timestamp:", result.get("timestamp"))


if __name__ == "__main__":
    main()
