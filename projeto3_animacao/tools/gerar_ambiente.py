"""Gera textures/ambiente.png: um cubemap procedural no layout em cruz
(4x3) que o TexCube do código-base espera.

Cada pixel de cada face vira uma direção 3D; a cor é uma função dessa
direção: céu em degradê, um "sol" e um chão xadrez distante. Assim não
dependemos de baixar nenhuma imagem.

Uso (na pasta tools):  py gerar_ambiente.py
"""
from pathlib import Path

import numpy as np
from PIL import Image

N = 256  # resolução de cada face

OUT = Path(__file__).resolve().parent.parent / "textures" / "ambiente.png"


def face_dirs(face):
    """Direções (N, N, 3) de uma face, na convenção usual de cubemap
    (s cresce para a direita, t cresce para baixo)."""
    s = (np.arange(N) + 0.5) / N * 2.0 - 1.0
    u, v = np.meshgrid(s, s)  # u: coluna, v: linha
    one = np.ones_like(u)
    if face == "px":
        d = np.stack([one, -v, -u], -1)
    elif face == "nx":
        d = np.stack([-one, -v, u], -1)
    elif face == "py":
        d = np.stack([u, one, v], -1)
    elif face == "ny":
        d = np.stack([u, -one, -v], -1)
    elif face == "pz":
        d = np.stack([u, -v, one], -1)
    else:  # "nz"
        d = np.stack([-u, -v, -one], -1)
    return d / np.linalg.norm(d, axis=-1, keepdims=True)


def color(d):
    """Cor do ambiente na direção d (array (..., 3), normalizado)."""
    y = d[..., 1:2]

    # céu: azul claro no horizonte, azul forte no zênite
    horizonte = np.array([0.85, 0.90, 0.98])
    zenite = np.array([0.20, 0.40, 0.80])
    t = np.clip(y, 0.0, 1.0) ** 0.6
    ceu = (1 - t) * horizonte + t * zenite

    # sol: um brilho em torno de uma direção fixa
    sol_dir = np.array([0.4, 0.55, -0.73])
    sol_dir = sol_dir / np.linalg.norm(sol_dir)
    c = np.clip((d * sol_dir).sum(-1, keepdims=True), 0.0, 1.0)
    ceu = ceu + np.array([1.0, 0.85, 0.6]) * (c ** 200 * 1.5 + c ** 8 * 0.25)

    # chão: xadrez projetado num plano abaixo do observador
    yy = np.minimum(y, -1e-3)
    px = d[..., 0:1] / -yy * 3.0
    pz = d[..., 2:3] / -yy * 3.0
    xadrez = (np.floor(px) + np.floor(pz)) % 2
    chao = np.where(xadrez > 0.5, 0.55, 0.30) * np.array([1.0, 0.95, 0.85])
    # o xadrez some no horizonte (evita serrilhado na textura)
    nevoa = np.clip(-y * 4.0, 0.0, 1.0)
    chao = nevoa * chao + (1 - nevoa) * horizonte * 0.8

    out = np.where(y >= 0.0, ceu, chao)
    return np.clip(out, 0.0, 1.0)


def main():
    # posição de cada face na cruz 4x3 (coluna, linha), seguindo
    # texcube.py: right=+X, left=-X, top=+Y, bottom=-Y, front=+Z, back=-Z
    layout = {"px": (2, 1), "nx": (0, 1), "py": (1, 0),
              "ny": (1, 2), "pz": (1, 1), "nz": (3, 1)}
    img = np.zeros((3 * N, 4 * N, 3), dtype=np.uint8)
    for face, (col, row) in layout.items():
        rgb = color(face_dirs(face))
        img[row * N:(row + 1) * N, col * N:(col + 1) * N] = (rgb * 255).astype(np.uint8)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(OUT)
    print("gerado:", OUT)


if __name__ == "__main__":
    main()
