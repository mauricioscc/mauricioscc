"""
Divide a fatia "other" do gráfico de linguagens pelos repositórios privados.

O profile-3d-contrib não enxerga a linguagem dos privados com um token
read:user. A contagem deles fica em linguagens_privadas.json (só totais por
linguagem, sem nomes de repositórios) e é atualizada manualmente.
"""
import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

SVG = Path("profile-3d-contrib/profile-night-green.svg")
DADOS = Path("linguagens_privadas.json")
NS = "http://www.w3.org/2000/svg"
CORES = {"TypeScript": "#3178c6", "Python": "#3572A5", "HTML": "#e34c26",
         "C#": "#178600", "JavaScript": "#f1e05a", "other": "#444444"}
TITULO = re.compile(r"(.+) (\d+)")
RAIO, EXTERNO, INTERNO = 130.0, 117.0, 65.0
ALTURA_LINHA = RAIO * 2 / 8


def q(tag):
    return f"{{{NS}}}{tag}"


def achar_pizza(root):
    """Retorna (grupo, fatias): o <g> com legenda + rosca e {linguagem: (commits, cor)}."""
    for grupo in root.iter(q("g")):
        filhos = list(grupo)
        if len(filhos) != 2 or any(f.tag != q("g") for f in filhos):
            continue
        fatias = {}
        for path in filhos[1].findall(q("path")):
            m = TITULO.fullmatch(path.findtext(q("title"), ""))
            if m:
                cor = path.get("style", "").replace("fill:", "").strip(" ;")
                fatias[m.group(1)] = (int(m.group(2)), cor)
        if "other" in fatias:
            return grupo, fatias
    return None, None


def redistribuir(fatias, privados):
    """Move commits de "other" para as linguagens privadas, sem mudar o total."""
    outros = fatias["other"][0]
    total_privado = sum(privados.values())
    # Se a janela de 12 meses encolher o "other", reduz na mesma proporção.
    fator = min(1.0, outros / total_privado) if total_privado else 0.0
    somas = {nome: n for nome, (n, _) in fatias.items() if nome != "other"}
    for nome, n in privados.items():
        somas[nome] = somas.get(nome, 0) + int(n * fator)
    total = sum(n for n, _ in fatias.values())
    ordem = sorted(((k, v) for k, v in somas.items() if v > 0), key=lambda kv: -kv[1])[:5]
    resto = total - sum(n for _, n in ordem)
    if resto > 0:
        ordem.append(("other", resto))
    return ordem


def ponto(raio, angulo):
    return f"{raio * math.sin(angulo):.3f},{-raio * math.cos(angulo):.3f}"


def arco(inicio, fim):
    fim = min(fim, inicio + 2 * math.pi - 0.0001)
    grande = 1 if fim - inicio > math.pi else 0
    return (f"M{ponto(EXTERNO, inicio)}A{EXTERNO:g},{EXTERNO:g},0,{grande},1,{ponto(EXTERNO, fim)}"
            f"L{ponto(INTERNO, fim)}A{INTERNO:g},{INTERNO:g},0,{grande},0,{ponto(INTERNO, inicio)}Z")


def animar(el, i, n):
    passos = 5
    valores = ";".join("0" if k < i else f"{min((k - i) / passos, 1):g}" for k in range(n + passos))
    ET.SubElement(el, q("animate"), {"attributeName": "fill-opacity", "values": valores,
                                      "dur": "3s", "repeatCount": "1"})


def redesenhar(grupo, fatias, ordem):
    legenda, rosca = list(grupo)
    for g in (legenda, rosca):
        for filho in list(g):
            g.remove(filho)
    n = len(ordem)
    deslocamento = (8 - n) / 2 + 0.5
    fonte = ALTURA_LINHA / 1.5
    total = sum(v for _, v in ordem)
    angulo = 0.0
    for i, (nome, valor) in enumerate(ordem):
        cor = CORES.get(nome) or fatias.get(nome, (0, CORES["other"]))[1]
        y = (i + deslocamento) * ALTURA_LINHA
        marca = ET.SubElement(legenda, q("rect"), {
            "x": "0", "y": f"{y - fonte / 2:.3f}", "width": f"{fonte:.3f}", "height": f"{fonte:.3f}",
            "fill": cor, "class": "stroke-bg", "stroke-width": "1px"})
        animar(marca, i, n)
        texto = ET.SubElement(legenda, q("text"), {
            "dominant-baseline": "middle", "x": f"{fonte * 1.2:.3f}", "y": f"{y:.3f}",
            "class": "fill-fg", "font-size": f"{fonte:.3f}px"})
        texto.text = nome
        animar(texto, i, n)
        fim = angulo + 2 * math.pi * valor / total
        fatia = ET.SubElement(rosca, q("path"), {
            "d": arco(angulo, fim), "style": f"fill: {cor};",
            "class": "stroke-bg", "stroke-width": "2px"})
        ET.SubElement(fatia, q("title")).text = f"{nome} {valor}"
        animar(fatia, i, n)
        angulo = fim


def main():
    ET.register_namespace("", NS)
    tree = ET.parse(SVG)
    grupo, fatias = achar_pizza(tree.getroot())
    if grupo is None:
        print('Sem fatia "other": nada a ajustar.')
        return
    privados = json.loads(DADOS.read_text(encoding="utf-8"))["commits"]
    ordem = redistribuir(fatias, privados)
    redesenhar(grupo, fatias, ordem)
    tree.write(SVG, encoding="utf-8", xml_declaration=True)
    print("Linguagens:", ", ".join(f"{k} {v}" for k, v in ordem))


if __name__ == "__main__":
    main()
