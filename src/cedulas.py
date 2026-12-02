import cv2
import numpy as np
import time

from collections import Counter
from .processamento import segmentar
from .classificador_cedulas import classificar_cedula

historico = []

INTERVALO_ORB = 0.4
TEMPO_RETENCAO = 3.0

def detectar_cedulas(imagem):

    altura, largura = imagem.shape[:2]
    area_minima = largura * altura * 0.015

    cedulas = []

    for contorno in segmentar(imagem):       # filtro 
        area = cv2.contourArea(contorno)
        if area < area_minima:
            continue

        hull = cv2.convexHull(contorno)  

        retangulo = cv2.minAreaRect(hull)

        w, h = retangulo[1]

        if min(w, h) == 0:
            continue

        proporcao = max(w, h) / min(w, h)

        if not 1.5 <= proporcao <= 3.0:
            continue

        
        retangularidade = area / (w * h)       # Retangularidade

        if retangularidade < 0.60:
            continue

        
        pontos = cv2.boxPoints(retangulo)
        pontos = pontos.astype(np.int32)

        cedulas.append(pontos)

    return cedulas


def anotar_cedulas(imagem):

    global historico

    saida = imagem.copy()
    agora = time.monotonic()

    novos = []
    usados = set()

    for pontos in detectar_cedulas(imagem):

        x, y, w, h = cv2.boundingRect(pontos)

        cx = x + w / 2
        cy = y + h / 2

        registro = None
        menor_distancia = 65

        # Procurar a mesma cedula no quadro anterior
        for i, item in enumerate(historico):

            if i in usados:
                continue

            distancia = np.hypot(
                cx - item["cx"],
                cy - item["cy"]
            )

            if distancia < menor_distancia:
                menor_distancia = distancia
                registro = item
                indice = i

        if registro is None:

            registro = {
                "valor": None,
                "ultima_analise": -float("inf"),
                "ultimo_acerto": -float("inf")
            }

        else:
            usados.add(indice)

        # Executar ORB apenas periodicamente
        if agora - registro["ultima_analise"] >= INTERVALO_ORB:

            altura, largura = imagem.shape[:2]

            x1 = max(0, x)
            y1 = max(0, y)
            x2 = min(largura, x + w)
            y2 = min(altura, y + h)

            recorte = imagem[y1:y2, x1:x2]

            valor = None

            if recorte.size > 0:
                valor = classificar_cedula(recorte)

            registro["ultima_analise"] = agora

            if valor is not None:

                registro["valor"] = valor
                registro["ultimo_acerto"] = agora

        # Expirar reconhecimento antigo
        if agora - registro["ultimo_acerto"] > TEMPO_RETENCAO:
            registro["valor"] = None

        registro["cx"] = cx
        registro["cy"] = cy

        novos.append(registro)

        valor = registro["valor"]

        if valor is not None:

            texto = f"CEDULA R$ {valor:.2f}"
            cor = (0, 200, 0)

        else:

            texto = "CEDULA NAO IDENTIFICADA"
            cor = (0, 165, 255)

        cv2.drawContours(
            saida, [pontos], -1, cor, 2
        )

        cv2.putText(
            saida,
            texto,
            (max(0, x), max(20, y - 10)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6, cor, 2
        )

    historico = novos


    contagem_cedulas = Counter(
    item["valor"]
    for item in novos
    if item["valor"] is not None
)

    total_cedulas = sum(
        valor * quantidade
        for valor, quantidade in contagem_cedulas.items()
)

    return saida, total_cedulas, contagem_cedulas