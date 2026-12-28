"""Gera o SVG animado do robô escaneando o gráfico de contribuições.

Uso: python scripts/contribuicoes.py USUARIO SAIDA.svg
Precisa da variável GITHUB_TOKEN (no GitHub Actions ela já existe).
Só usa a biblioteca padrão.
"""
import json
import os
import re
import sys
import urllib.request

CORES = ["#2b2350", "#1f6158", "#2f9a80", "#5fd6ad", "#d2ffed"]
NIVEIS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
W, H = 280, 76          # grade de pixels; cada pixel vira 3px no README
X0, Y0, PASSO = 8, 25, 5
DURACAO = 24            # segundos por volta
INICIO, FIM = 3, 72     # % da volta em que o robô escaneia

FONTE = {
    "0": "01110 10001 10011 10101 11001 10001 01110", "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00110 01000 10000 11111", "3": "11110 00001 00001 01110 00001 00001 11110",
    "4": "10010 10010 10010 11111 00010 00010 00010", "5": "11111 10000 11110 00001 00001 10001 01110",
    "6": "01110 10000 10000 11110 10001 10001 01110", "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110", "9": "01110 10001 10001 01111 00001 00001 01110",
    ".": "00000 00000 00000 00000 00000 01100 01100", " ": "00000 00000 00000 00000 00000 00000 00000",
    "A": "01110 10001 10001 11111 10001 10001 10001", "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01111 10000 10000 10000 10000 10000 01111", "E": "11111 10000 10000 11110 10000 10000 11111",
    "I": "11111 00100 00100 00100 00100 00100 11111", "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001", "N": "10001 11001 10101 10011 10001 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110", "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110", "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110",
}
ACENTOS = {
    "Ç": ("C", [(2, 7), (2, 8), (1, 8)]),
    "Õ": ("O", [(0, -2), (1, -3), (2, -2), (3, -2), (4, -3)]),
    "Ú": ("U", [(3, -3), (2, -2)]),
}


def buscar(usuario):
    """Devolve (total, semanas); cada semana é uma lista de (dia_da_semana, nivel)."""
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("Defina a variável GITHUB_TOKEN.")
    consulta = """query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{
      totalContributions weeks{contributionDays{weekday contributionLevel}}}}}}"""
    corpo = json.dumps({"query": consulta, "variables": {"u": usuario}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=corpo, headers={
        "Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "readme-pixel-art"})
    with urllib.request.urlopen(req, timeout=30) as r:
        resp = json.load(r)
    if resp.get("errors"):
        raise SystemExit(f"Erro da API do GitHub: {resp['errors']}")
    cal = resp["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return cal["totalContributions"], [
        [(d["weekday"], NIVEIS.index(d["contributionLevel"])) for d in s["contributionDays"]] for s in cal["weeks"]
    ]


def ret(x, y, w, h, cor, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{cor}"{extra}/>'


def texto(x, y, frase, cor):
    d = ""
    for letra in frase:
        base, marcas = ACENTOS.get(letra, (letra, []))
        for j, linha in enumerate(FONTE[base].split()):
            for m in re.finditer("1+", linha):
                d += f"M{x + m.start()} {y + j}h{len(m[0])}v1h-{len(m[0])}z"
        for dx, dy in marcas:
            d += f"M{x + dx} {y + dy}h1v1h-1z"
        x += 6
    return f'<path fill="{cor}" d="{d}"/>'


def desenho(x, y, linhas, cores):
    return "".join(ret(x + m.start(), y + j, len(m[0]), 1, cores[m[0][0]])
                   for j, linha in enumerate(linhas) for m in re.finditer(r"([a-z])\1*", linha))


def gerar(total, semanas):
    semanas = semanas[-53:]
    n = max(len(semanas) - 1, 1)
    quando = lambda i: INICIO + (FIM - INICIO) * i / n
    fundo, aceso, css = "", "", ""
    for i, semana in enumerate(semanas):
        x = X0 + i * PASSO
        fundo += "".join(ret(x, Y0 + d * PASSO, 4, 4, CORES[0]) for d, _ in semana)
        ativos = "".join(ret(x, Y0 + d * PASSO, 4, 4, CORES[nv]) for d, nv in semana if nv)
        if ativos:
            t = quando(i)
            aceso += f'<g class="s" style="animation-name:k{i}">{ativos}</g>'
            css += f"@keyframes k{i}{{0%,{t - .3:.2f}%{{opacity:0}}{t:.2f}%,95%{{opacity:1}}99%,100%{{opacity:0}}}}"
    percurso = n * PASSO
    # pilha do carrinho: um pacote a cada quarto do ano
    pilha = ""
    for k, (px, py) in enumerate(((-16, 11), (-11, 11), (-16, 7), (-11, 7))):
        t = INICIO + (FIM - INICIO) * (k + 1) / 4
        pilha += f'<g class="s" style="animation-name:p{k}">{ret(px, py, 4, 3, "#f2e9d8")}{ret(px, py, 4, 1, "#58c9a4")}</g>'
        css += f"@keyframes p{k}{{0%,{t - .1:.2f}%{{opacity:0}}{t:.2f}%,77%{{opacity:1}}77.1%,100%{{opacity:0}}}}"
    robo = desenho(-4, 7, [".....r......", ".....s......", "..ssssssss..", ".sskkkkkkss.", ".sskccwckss.",
                           ".sskkkkkkss.", "..ssssssss..", "...dddddd...", ".tttttttttt.", ".tkttkkttkt.", "..tttttttt.."],
                   {"r": "#ff5d73", "s": "#b9c3d9", "k": "#101c30", "c": "#58e0d0", "w": "#ffffff", "d": "#6d7a98", "t": "#59647f"})
    carrinho = ret(-17, 14, 12, 2, "#a5663f") + ret(-6, 15, 4, 1, "#6d3f2b") + ret(-15, 16, 2, 2, "#59647f") + ret(-9, 16, 2, 2, "#59647f")
    altura = 7 * PASSO + 4
    feixe = ret(-1, 20, 6, altura, "#58e0d0", ' opacity=".28"') + ret(1, 20, 2, altura, "#d2ffed", ' opacity=".35"')
    dados = "".join(ret(px, Y0 + 32, 1, 1, "#ffffff", f' class="u" style="animation-delay:-{a}s"')
                    for px, a in ((0, 0), (3, .4), (1, .8), (4, 1.1)))
    css += (
        f".s{{animation:{DURACAO}s linear infinite}}"
        f"@keyframes go{{0%,{INICIO}%{{transform:translate(0,0)}}{FIM}%,78%{{transform:translate({percurso}px,0)}}97%,100%{{transform:translate(0,0)}}}}"
        f".go{{animation:go {DURACAO}s linear infinite}}"
        f"@keyframes fx{{0%,{INICIO - 1}%{{opacity:0}}{INICIO}%,{FIM}%{{opacity:1}}{FIM + 1}%,100%{{opacity:0}}}}"
        f".fx{{animation:fx {DURACAO}s linear infinite}}"
        "@keyframes u{from{transform:translateY(0)}to{transform:translateY(-36px)}}.u{animation:u 1.4s steps(18) infinite}"
        "@media(prefers-reduced-motion:reduce){*{animation:none!important}.fx{opacity:0}}"
    )
    numero = f"{total:,}".replace(",", ".")
    frase = f"{numero} CONTRIBUIÇÕES NO ÚLTIMO ANO"
    xt = (W - len(frase) * 6) // 2
    titulo = f"{numero} contribuições no último ano"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W * 3}" height="{H * 3}" shape-rendering="crispEdges" role="img" aria-labelledby="t">'
        f'<title id="t">{titulo}</title><style>{css}</style>'
        f'<clipPath id="r"><rect width="{W}" height="{H}" rx="3"/></clipPath><g clip-path="url(#r)">'
        f'{ret(0, 0, W, H, "#1d1836")}{ret(0, 18, W, 1, "#574a7d")}{ret(0, 19, W, 1, "#120e24")}{fundo}{aceso}'
        f'{texto(xt, 65, numero, "#ff8fb8")}{texto(xt + len(numero) * 6, 65, frase[len(numero):], "#b8aedb")}'
        f'<g transform="translate({X0} 0)"><g class="go"><g class="fx">{feixe}{dados}</g>{carrinho}{pilha}{robo}</g></g></g></svg>'
    )


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    svg = gerar(*buscar(sys.argv[1]))
    os.makedirs(os.path.dirname(sys.argv[2]) or ".", exist_ok=True)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"{sys.argv[2]}: {len(svg)} bytes")
