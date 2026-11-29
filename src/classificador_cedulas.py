from pathlib import Path

import cv2
import numpy as np


PASTA = (
    Path(__file__).resolve().parents[1]
    / "referencias" / "cedulas"
)

orb = cv2.ORB_create(nfeatures=1200)

matcher = cv2.BFMatcher(cv2.NORM_HAMMING)

REFERENCIAS = []


def preparar(imagem):            # converte em cinza para e melhora o contraste 

    altura, largura = imagem.shape[:2]

    escala = 480 / max(altura, largura)

    imagem = cv2.resize(
        imagem,
        (
            max(1, int(largura * escala)),
            max(1, int(altura * escala))
        )
    )

    cinza = cv2.cvtColor(
        imagem, cv2.COLOR_BGR2GRAY
    )

    clahe = cv2.createCLAHE(
        clipLimit=2.0,
        tileGridSize=(8, 8)
    )

    return clahe.apply(cinza)

def carregar_referencias():   # vai carregar as imagens de ref 

    REFERENCIAS.clear()

    for pasta in PASTA.iterdir():

        if not pasta.is_dir():
            continue

        if not pasta.name.isdigit():
            continue

        valor = int(pasta.name)

        for arquivo in pasta.iterdir():

            imagem = cv2.imread(str(arquivo))

            if imagem is None:
                continue

            cinza = preparar(imagem)

            pontos, descritores = orb.detectAndCompute(             # extrai pontos caracteristicos e descritores da imagem de referencia
                cinza, None
            )

            if descritores is not None:

                REFERENCIAS.append(
                    (valor, pontos, descritores)
                )

    print(f"Referencias carregadas: {len(REFERENCIAS)}")


def classificar_cedula(imagem): 

    cinza = preparar(imagem)

    pontos, descritores = orb.detectAndCompute(
        cinza, None
    )

    if descritores is None:
        return None

    resultados = {}

    for valor, pontos_ref, desc_ref in REFERENCIAS:

        if len(descritores) < 2:
            continue

        matches = matcher.knnMatch(                            # compara os pontos da img de ref e da img da web can
            desc_ref, descritores, k=2
        )

        bons = []

        for par in matches:

            if len(par) != 2:
                continue

            m, n = par

            if m.distance < 0.75 * n.distance:
                bons.append(m)

        if len(bons) < 10:
            continue

        origem = np.float32([
            pontos_ref[m.queryIdx].pt for m in bons
        ])

        destino = np.float32([
            pontos[m.trainIdx].pt for m in bons
        ])

        matriz, mascara = cv2.findHomography(                    # verifica a geometria das img
            origem, destino, cv2.RANSAC, 5.0
        )

        if matriz is None or mascara is None:
            continue

        acertos = int(mascara.sum())

        if acertos / len(bons) < 0.4:
            continue

        resultados[valor] = max(
            resultados.get(valor, 0), acertos
        )

    ranking = sorted(
        resultados.items(),
        key=lambda item: item[1],
        reverse=True
    )

    if not ranking or ranking[0][1] < 10:
        return None

    if len(ranking) > 1:
        if ranking[0][1] < 1.25 * ranking[1][1]:
            return None

    return ranking[0][0]
