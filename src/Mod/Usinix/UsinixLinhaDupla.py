# SPDX-License-Identifier: LGPL-2.1-or-later
"""Esboço › Linha dupla: duas linhas paralelas, uma de cada lado de uma linha de centro.

A linha de centro é clicada na vista (pontos) ou são linhas e arcos já desenhados no esboço (selecionados
antes). O resultado:

- a linha de centro fica no esboço como geometria de construção;
- de cada lado, uma linha paralela com a sua largura (Largura esquerda e Largura direita). Largura 0 num
  lado: a própria linha de centro fica como a linha daquele lado (uma linha e a sua paralela);
- cantos em quina (por dentro corta, por fora prolonga) ou arredondados (Arredondar cantos);
- Fechar caminho liga o último ponto ao primeiro; Fechar pontas tampa as duas pontas.

As larguras viram cotas do esboço com nome (LarguraEsquerda, LarguraDireita): mudar o valor de uma delas
move todo aquele lado. Tudo entra numa transação só (um Desfazer desfaz a linha dupla inteira).

O cálculo é próprio: o deslocamento do OpenCascade, para uma linha aberta, devolve um contorno fechado com
pontas redondas, que não é o que se quer aqui.
"""
import math

import FreeCAD

V = FreeCAD.Vector
TOL = 1e-7
LIMITE_QUINA = 4.0          # quina mais longe que isso × largura vira canto arredondado (ângulo muito fechado)
TITULO = "Linha dupla"


class ErroLinhaDupla(ValueError):
    pass


def _fmt(v):
    return ("%.2f" % v).rstrip("0").rstrip(".").replace(".", ",")


# ============================================================================ geometria 2D
# Elemento do caminho (no plano do esboço, z = 0), sempre no sentido em que o caminho é percorrido:
#   {"t": "L", "a": V, "b": V}                                   trecho reto de a até b
#   {"t": "A", "c": V, "r": raio, "a": V, "b": V, "ccw": bool}   arco de a até b (anti-horário se ccw)

def linha(a, b):
    return {"t": "L", "a": V(a.x, a.y, 0), "b": V(b.x, b.y, 0)}


def arco(c, r, a, b, ccw):
    return {"t": "A", "c": V(c.x, c.y, 0), "r": float(r), "a": V(a.x, a.y, 0), "b": V(b.x, b.y, 0),
            "ccw": bool(ccw)}


def _copia(e):
    d = dict(e)
    for k in ("a", "b", "c"):
        if k in d:
            d[k] = V(d[k])
    return d


def _unit(v):
    n = math.hypot(v.x, v.y)
    if n < TOL:
        raise ErroLinhaDupla("Dois pontos seguidos estão no mesmo lugar.")
    return V(v.x / n, v.y / n, 0)


def _esq(u):
    """Normal à esquerda de quem anda no sentido u."""
    return V(-u.y, u.x, 0)


def _cruz(a, b):
    return a.x * b.y - a.y * b.x


def tangente(e, onde):
    """Direção de quem percorre o elemento, no começo ("a") ou no fim ("b")."""
    if e["t"] == "L":
        return _unit(e["b"] - e["a"])
    raio = _unit(e[onde] - e["c"])
    t = _esq(raio)
    return t if e["ccw"] else V(-t.x, -t.y, 0)


def _ang(c, p):
    return math.atan2(p.y - c.y, p.x - c.x)


def varredura(e):
    """Ângulo percorrido por um arco (0 a 2π, no sentido dele)."""
    a1, a2 = _ang(e["c"], e["a"]), _ang(e["c"], e["b"])
    d = (a2 - a1) if e["ccw"] else (a1 - a2)
    while d <= TOL:
        d += 2 * math.pi
    return d


def deslocar(e, d):
    """Elemento paralelo a e, a d mm (d > 0: à esquerda de quem anda; d < 0: à direita)."""
    if e["t"] == "L":
        n = _esq(_unit(e["b"] - e["a"]))
        return linha(e["a"] + n * d, e["b"] + n * d)
    r = e["r"] - d if e["ccw"] else e["r"] + d       # à esquerda de um arco anti-horário fica o centro
    if r <= TOL:
        raise ErroLinhaDupla("A largura de %s mm é maior que o raio do arco (%s mm)."
                             % (_fmt(abs(d)), _fmt(e["r"])))
    c = e["c"]
    return arco(c, r, c + _unit(e["a"] - c) * r, c + _unit(e["b"] - c) * r, e["ccw"])


def _intersecoes(e1, e2):
    """Pontos onde as curvas (prolongadas) de e1 e e2 se cruzam."""
    if e1["t"] == "L" and e2["t"] == "L":
        p, r = e1["a"], e1["b"] - e1["a"]
        q, s = e2["a"], e2["b"] - e2["a"]
        den = _cruz(r, s)
        if abs(den) < TOL * max(r.Length * s.Length, 1.0):
            return []
        t = _cruz(q - p, s) / den
        return [p + r * t]
    if e1["t"] == "A" and e2["t"] == "L":
        e1, e2 = e2, e1
    if e1["t"] == "L" and e2["t"] == "A":
        p, u = e1["a"], _unit(e1["b"] - e1["a"])
        c, r = e2["c"], e2["r"]
        f = p - c
        b = f.x * u.x + f.y * u.y
        disc = b * b - (f.x * f.x + f.y * f.y - r * r)
        if disc < -TOL:
            return []
        disc = math.sqrt(max(disc, 0.0))
        return [p + u * (-b - disc), p + u * (-b + disc)]
    c1, r1, c2, r2 = e1["c"], e1["r"], e2["c"], e2["r"]
    dv = c2 - c1
    d = math.hypot(dv.x, dv.y)
    if d < TOL or d > r1 + r2 + TOL or d < abs(r1 - r2) - TOL:
        return []
    a = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
    h = math.sqrt(max(r1 * r1 - a * a, 0.0))
    m = c1 + dv * (a / d)
    n = V(-dv.y / d, dv.x / d, 0)
    return [m + n * h, m - n * h]


def _mais_perto(pontos, alvo):
    return min(pontos, key=lambda p: (p - alvo).Length) if pontos else None


# ============================================================================ caminho
def caminho_de_pontos(pontos, fechado=False):
    """Trechos retos ligando os pontos (repetidos e alinhados no meio são tirados)."""
    pts = []
    for p in pontos:
        p = V(p.x, p.y, 0)
        if not pts or (p - pts[-1]).Length > 1e-6:
            pts.append(p)
    if fechado and len(pts) > 2 and (pts[0] - pts[-1]).Length < 1e-6:
        pts.pop()
    # pontos alinhados no meio de um trecho reto não fazem canto
    mudou = True
    while mudou and len(pts) > 2:
        mudou = False
        n = len(pts)
        faixa = range(n) if fechado else range(1, n - 1)
        for i in faixa:
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
            u, w = b - a, c - b
            if abs(_cruz(_unit(u), _unit(w))) < 1e-9 and (u.x * w.x + u.y * w.y) > 0:
                pts.pop(i)
                mudou = True
                break
    if len(pts) < 2 or (fechado and len(pts) < 3):
        raise ErroLinhaDupla("Clique pelo menos %d pontos diferentes." % (3 if fechado else 2))
    els = [linha(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    if fechado:
        els.append(linha(pts[-1], pts[0]))
    return els, pts


def conferir_caminho(els, fechado):
    for i in range(len(els) - 1):
        if (els[i]["b"] - els[i + 1]["a"]).Length > 1e-5:
            raise ErroLinhaDupla("As linhas escolhidas não formam um caminho contínuo (quebra depois da %dª)."
                                 % (i + 1))
    if fechado and (els[-1]["b"] - els[0]["a"]).Length > 1e-5:
        raise ErroLinhaDupla("O caminho não fecha: a última linha não volta ao começo.")


def calcular(els, esq, dir, fechado=False, arredondar=False, pontas=False):
    """Linha dupla de um caminho.

    Devolve {"lados": {+1: itens, -1: itens}, "pontas": [(e_esq, e_dir) ...], "juntas": [...], "avisos": [...]}
    em que cada item de um lado é ("trecho", i, elemento) ou ("canto", j, elemento) (arco no canto j) e cada
    junta descreve como os itens vizinhos se encostam (para as restrições).
    """
    if esq < 0 or dir < 0:
        raise ErroLinhaDupla("As larguras não podem ser negativas.")
    if esq <= TOL and dir <= TOL:
        raise ErroLinhaDupla("Pelo menos uma das larguras precisa ser maior que zero (com 0 num lado, a "
                             "linha de centro vira a linha daquele lado).")
    conferir_caminho(els, fechado)
    n = len(els)
    avisos = []
    nj = n if fechado else n - 1
    tipos = []           # por junta: "reta" (seguem alinhados), "suave" (tangentes com arco) ou "canto"
    giro = []
    for j in range(nj):
        e1, e2 = els[j], els[(j + 1) % n]
        t1, t2 = tangente(e1, "b"), tangente(e2, "a")
        cr = _cruz(t1, t2)
        dt = t1.x * t2.x + t1.y * t2.y
        if abs(cr) < 1e-9:
            if dt < 0:
                raise ErroLinhaDupla("O caminho volta sobre si mesmo no %dº ponto." % (j + 2))
            tipos.append("reta" if e1["t"] == "L" and e2["t"] == "L" else "suave")
        else:
            tipos.append("canto")
        giro.append(cr)

    lados = {}
    juntas = {}
    for s, w in ((+1, esq), (-1, dir)):
        if w <= TOL:
            # largura 0: o lado é a própria linha de centro
            lados[s] = [("trecho", i, _copia(e)) for i, e in enumerate(els)]
            juntas[s] = {j: ("tangente" if tipos[j] == "suave" else "coincidente") for j in range(nj)}
            continue
        off = [deslocar(e, s * w) for e in els]
        cantos = {}
        jt = {}
        for j in range(nj):
            k = (j + 1) % n
            vtx = els[j]["b"]
            if tipos[j] != "canto":
                jt[j] = "tangente" if tipos[j] == "suave" else "coincidente"
                continue
            fora = (s > 0 and giro[j] < 0) or (s < 0 and giro[j] > 0)
            if fora:
                usar_arco = arredondar or els[j]["t"] == "A" or els[k]["t"] == "A"
                if not usar_arco:
                    x = _mais_perto(_intersecoes(off[j], off[k]), vtx)
                    if x is None or (x - vtx).Length > LIMITE_QUINA * w:
                        usar_arco = True
                        avisos.append("O canto do %dº ponto é muito fechado: ficou arredondado." % (j + 2))
                    else:
                        off[j]["b"], off[k]["a"] = V(x), V(x)
                        jt[j] = "coincidente"
                if usar_arco:
                    cantos[j] = arco(vtx, w, off[j]["b"], off[k]["a"], giro[j] > 0)
                    jt[j] = "arco"
            else:
                x = _mais_perto(_intersecoes(off[j], off[k]), vtx)
                if x is None:
                    raise ErroLinhaDupla("Não deu para fechar o canto do %dº ponto por dentro com essa largura."
                                         % (j + 2))
                off[j]["b"], off[k]["a"] = V(x), V(x)
                jt[j] = "coincidente"
        # cada trecho tem de continuar no mesmo sentido (senão a largura é maior que o trecho)
        for i, (e, o) in enumerate(zip(els, off)):
            if o["t"] == "L":
                u = e["b"] - e["a"]
                d = o["b"] - o["a"]
                if (u.x * d.x + u.y * d.y) <= 1e-6 * u.Length:
                    raise ErroLinhaDupla("O %dº trecho (%s mm) fica curto demais para a largura de %s mm do lado %s: "
                                         "aumente o trecho, diminua a largura ou abra mais o canto."
                                         % (i + 1, _fmt(u.Length), _fmt(w), "esquerdo" if s > 0 else "direito"))
            else:
                if varredura(o) > varredura(e) + 1e-6 or (o["a"] - o["b"]).Length < 1e-6:
                    raise ErroLinhaDupla("O %dº trecho (arco) é curto demais para a largura de %s mm."
                                         % (i + 1, _fmt(w)))
        itens = []
        for i in range(n):
            itens.append(("trecho", i, off[i]))
            if i in cantos:
                itens.append(("canto", i, cantos[i]))
        lados[s] = itens
        juntas[s] = jt

    lista_pontas = []
    if not fechado:
        ini = (lados[+1][0][2], lados[-1][0][2])
        fim = (lados[+1][-1][2], lados[-1][-1][2])
        lista_pontas = [("a", ini), ("b", fim)]
    return {"lados": lados, "juntas": juntas, "pontas": lista_pontas, "tipos": tipos, "avisos": avisos,
            "fechado": fechado, "fechar_pontas": bool(pontas), "n": n}


def segmentos(res):
    """Pares de pontos para desenhar (prévia): arcos viram poligonais."""
    out = []

    def add(e):
        if e["t"] == "L":
            out.append([e["a"], e["b"]])
            return
        c, r = e["c"], e["r"]
        a1 = _ang(c, e["a"])
        sw = varredura(e) * (1 if e["ccw"] else -1)
        m = max(4, int(abs(sw) / 0.15))
        out.append([c + V(math.cos(a1 + sw * k / m), math.sin(a1 + sw * k / m), 0) * r for k in range(m + 1)])

    for s in (+1, -1):
        for _t, _i, e in res["lados"][s]:
            add(e)
    if res["fechar_pontas"]:
        for onde, (ee, ed) in res["pontas"]:
            add(linha(ee[onde], ed[onde]))
    return out


# ============================================================================ no esboço
def _geo(e, construcao=False):
    """(geometria do Part, mapa {"a": pos, "b": pos}) — o Sketcher guarda arcos sempre anti-horários."""
    import Part
    if e["t"] == "L":
        g = Part.LineSegment(V(e["a"]), V(e["b"]))
        return g, {"a": 1, "b": 2}
    c = V(e["c"])
    p1, p2 = (e["a"], e["b"]) if e["ccw"] else (e["b"], e["a"])
    a1 = _ang(c, p1)
    a2 = _ang(c, p2)
    while a2 <= a1 + 1e-9:
        a2 += 2 * math.pi
    g = Part.ArcOfCircle(Part.Circle(c, V(0, 0, 1), e["r"]), a1, a2)
    return g, ({"a": 1, "b": 2} if e["ccw"] else {"a": 2, "b": 1})


def _cota_no_meio(sk, k, s, larguras, centro_caminho, mm_por_px=None, cabe=None):
    """Põe o texto da cota de largura k no trecho, longe das pontas e dos cantos, e do lado de fora do caminho
    (o lado do trecho oposto ao resto do desenho), passando da faixa da linha dupla: na ponta o texto ficava em
    cima das linhas (e da tampa) e, no canto de um contorno fechado, saía cortado. A cota da esquerda fica a
    1/3 do trecho e a da direita a 2/3, para uma não cobrir a outra.

    larguras: {+1: esquerda, -1: direita}; centro_caminho: ponto médio dos vértices da linha de centro.
    cabe(ponto do esboço) -> bool, com a vista: se o texto do lado de fora sair da tela, vai para o lado de
    dentro (antes ele ficava cortado na borda de baixo da área de desenho)."""
    c = sk.Constraints[k]
    try:
        g1, g2 = sk.Geometry[c.First], sk.Geometry[c.Second]
    except Exception:
        return False
    if g1.TypeId != "Part::GeomLineSegment" or g2.TypeId != "Part::GeomLineSegment":
        return False
    p1, p2 = (g1.StartPoint, g1.EndPoint) if c.FirstPos == 1 else (g1.EndPoint, g1.StartPoint)
    comp = (p2 - p1).Length
    if comp < TOL:
        return False
    u = (p2 - p1) * (1.0 / comp)
    meio = (p1 + p2) * 0.5
    # lado de fora: oposto ao centro do caminho (num trecho reto sozinho, a esquerda)
    lado_dentro = _cruz(u, centro_caminho - meio)
    fora = -1 if lado_dentro > 1e-9 * comp else +1
    # o texto corre na direção da cota: precisa sair da faixa, mas perto dela (bem longe, saía da tela). Com a
    # vista à mão, o meio comprimento do texto vem do zoom (letra do esboço em pixels × mm por pixel);
    # sem vista, uma estimativa pelo tamanho do trecho
    meio_texto = None
    if mm_por_px:
        nome_valor = len("%s = %s mm" % (c.Name or "LarguraEsquerda", _fmt(larguras[s]))) + 2
        meio_texto = 0.5 * nome_valor * 0.42 * _letra_do_esboco_px() * mm_por_px
        folga = meio_texto + 10.0 * mm_por_px
    else:
        folga = min(max(4.0, 0.12 * comp), 25.0)
    a = comp / 3.0 if s > 0 else 2.0 * comp / 3.0
    alvo = fora * (larguras[fora] + folga)          # centro do texto, medido na normal esquerda do trecho
    if cabe is not None and meio_texto is not None:
        base = p1 + u * a
        esq_n = V(-u.y, u.x, 0)

        def na_tela(centro):
            return all(cabe(base + esq_n * (centro + d)) for d in (-meio_texto, meio_texto))
        if not na_tela(alvo):
            outro = -fora * (larguras[-fora] + folga)
            if na_tela(outro):
                alvo = outro
    # SoDatumLabel: texto = meio da cota + normal·LabelDistance + direção·LabelPosition, com a direção indo da
    # linha de centro para a linha do lado (s·esquerda) e a normal = direção girada 90° (= −s·u): andar a ao longo
    # do trecho pede LabelDistance = −s·a
    sk.setLabelDistance(k, -s * a)
    sk.setLabelPosition(k, s * alvo - 0.5 * larguras[s])
    return True


def _letra_do_esboco_px():
    try:
        return max(8, FreeCAD.ParamGet("User parameter:BaseApp/Preferences/Mod/Sketcher/View").GetInt(
            "EditSketcherFontSize", 17))
    except Exception:
        return 17


def _nome_livre(sk, base):
    usados = {c.Name for c in sk.Constraints if c.Name}
    if base not in usados:
        return base
    k = 2
    while "%s%d" % (base, k) in usados:
        k += 1
    return "%s%d" % (base, k)


def elementos_do_esboco(sk, geo_ids):
    """Caminho (na ordem e no sentido) formado por linhas e arcos do esboço; devolve (els, mapa, fechado)
    com mapa[i] = (geoId, {"a": pos, "b": pos})."""
    import Part
    pedacos = []
    for gid in geo_ids:
        g = sk.Geometry[gid]
        if isinstance(g, Part.LineSegment):
            pedacos.append((gid, linha(g.StartPoint, g.EndPoint), {"a": 1, "b": 2}))
        elif isinstance(g, Part.ArcOfCircle):
            pedacos.append((gid, arco(g.Center, g.Radius, g.StartPoint, g.EndPoint, True), {"a": 1, "b": 2}))
        else:
            raise ErroLinhaDupla("A linha dupla segue só linhas e arcos (não curvas, círculos ou elipses).")
    if not pedacos:
        raise ErroLinhaDupla("Selecione linhas ou arcos do esboço.")

    def inverter(p):
        gid, e, m = p
        if e["t"] == "L":
            return gid, linha(e["b"], e["a"]), {"a": m["b"], "b": m["a"]}
        return gid, arco(e["c"], e["r"], e["b"], e["a"], not e["ccw"]), {"a": m["b"], "b": m["a"]}

    def perto(p, q):
        return (p - q).Length < 1e-5

    resto = pedacos[1:]
    cadeia = [pedacos[0]]
    while resto:
        achou = False
        for idx, p in enumerate(resto):
            ini, fim = cadeia[0][1]["a"], cadeia[-1][1]["b"]
            if perto(p[1]["a"], fim):
                cadeia.append(p)
            elif perto(p[1]["b"], fim):
                cadeia.append(inverter(p))
            elif perto(p[1]["b"], ini):
                cadeia.insert(0, p)
            elif perto(p[1]["a"], ini):
                cadeia.insert(0, inverter(p))
            else:
                continue
            resto.pop(idx)
            achou = True
            break
        if not achou:
            raise ErroLinhaDupla("As linhas selecionadas não formam um caminho só, contínuo e sem ramificações.")
    fechado = len(cadeia) > 2 and perto(cadeia[0][1]["a"], cadeia[-1][1]["b"])
    if len(cadeia) == 2 and perto(cadeia[0][1]["a"], cadeia[-1][1]["b"]):
        fechado = True
    return [c[1] for c in cadeia], [(c[0], c[2]) for c in cadeia], fechado


def criar(sk, pontos=None, esq=5.0, dir=5.0, fechado=False, arredondar=False, pontas=False,
          geo_ids=None, encaixes=None, horizontais=(), verticais=(), recalcular=True, mm_por_px=None, cabe=None):
    """Desenha a linha dupla no esboço sk.

    pontos: linha de centro clicada (coordenadas do esboço) — ou geo_ids: linhas/arcos que já estão no
    esboço (viram construção). encaixes: {índice do ponto: (geoId, pos)} para ligar a pontos que já existiam.
    horizontais/verticais: índices dos trechos clicados que ficaram exatamente na horizontal/vertical.
    Devolve {"centro": [...], "esq": [...], "dir": [...], "pontas": [...], "avisos": [...], "nomes": (e, d)}.
    """
    import Sketcher
    if geo_ids:
        els, mapa_c, fechado_sel = elementos_do_esboco(sk, geo_ids)
        fechado = fechado_sel
        pts = None
    else:
        els, pts = caminho_de_pontos(pontos or [], fechado)
        mapa_c = None
    res = calcular(els, esq, dir, fechado, arredondar, pontas)
    n = len(els)
    zero = {+1: esq <= TOL, -1: dir <= TOL}
    algum_zero = zero[+1] or zero[-1]

    con = []                # (constraint, papel) — papel: None, ("largura", lado)
    # ---- linha de centro (construção)
    if mapa_c is None:
        ids = sk.addGeometry([_geo(e)[0] for e in els], not algum_zero)
        if isinstance(ids, int):
            ids = [ids]
        mapa_c = [(gid, {"a": 1, "b": 2}) for gid in list(ids)]
        for j in range(n - 1 + (1 if fechado else 0)):
            k = (j + 1) % n
            con.append((Sketcher.Constraint("Coincident", mapa_c[j][0], 2, mapa_c[k][0], 1), None))
        for i in horizontais:
            if 0 <= i < n:
                con.append((Sketcher.Constraint("Horizontal", mapa_c[i][0]), None))
        for i in verticais:
            if 0 <= i < n:
                con.append((Sketcher.Constraint("Vertical", mapa_c[i][0]), None))
        if encaixes and pts is not None:
            for ip, (g, pos) in encaixes.items():
                if ip < 0 or ip > len(pts) - 1:
                    continue
                if ip < n:
                    con.append((Sketcher.Constraint("Coincident", mapa_c[ip][0], 1, g, pos), None))
                else:
                    con.append((Sketcher.Constraint("Coincident", mapa_c[n - 1][0], 2, g, pos), None))
    else:
        for gid, _m in mapa_c:
            if not algum_zero and not sk.getConstruction(gid):
                sk.toggleConstruction(gid)

    # ---- os dois lados
    lados_ids = {}
    for s in (+1, -1):
        w = esq if s > 0 else dir
        itens = res["lados"][s]
        if zero[s]:
            lados_ids[s] = [g for g, _m in mapa_c]      # o lado de largura 0 é a linha de centro
            continue
        geos = [_geo(e) for _t, _i, e in itens]
        ids = sk.addGeometry([g for g, _m in geos], False)
        if isinstance(ids, int):
            ids = [ids]
        ids = list(ids)
        lados_ids[s] = ids
        papel = ("largura", s)
        jt = res["juntas"][s]
        pos_item = [m for _g, m in geos]
        nit = len(itens)

        def _tangencias(t):
            """Quantas pontas do item t encostam, tangentes, num arco (canto ou trecho em arco)."""
            k = 0
            for viz, junta in ((t - 1, itens[t][1] - 1), (t + 1, itens[t][1])):
                if fechado:
                    viz %= nit
                    junta %= n
                elif viz < 0 or viz >= nit:
                    continue
                if itens[viz][0] == "canto":
                    k += 1
                elif jt.get(junta) == "tangente" and itens[viz][0] == "trecho" and itens[t][0] == "trecho":
                    k += 1
            return k

        # restrições de cada item (uma reta que encosta tangente num arco já tem a distância dada por ele:
        # pôr de novo seria redundante e o resolvedor reclama). A primeira reta de cada lado leva a cota de
        # largura mesmo assim: é ela que aparece com o nome (sem ela, com cantos arredondados, a cota visível
        # era o raio, "R5 mm"); o raio que sobra sai como redundante.
        primeira_reta = next((t for t, (tp, _i, e) in enumerate(itens) if tp == "trecho" and e["t"] == "L"), None)
        for t, ((tipo, i, e), gid, m) in enumerate(zip(itens, ids, pos_item)):
            cg, cm = mapa_c[i]
            if tipo == "canto":
                vg, vm = mapa_c[i]
                con.append((Sketcher.Constraint("Coincident", gid, 3, vg, vm["b"]), None))
                con.append((Sketcher.Constraint("Radius", gid, w), papel))
            elif e["t"] == "L":
                k = _tangencias(t)
                if k < 2:
                    con.append((Sketcher.Constraint("Parallel", gid, cg), None))
                if k < 1 or t == primeira_reta:
                    con.append((Sketcher.Constraint("Distance", cg, cm["a"], gid, w), papel))
            else:
                con.append((Sketcher.Constraint("Coincident", gid, 3, cg, 3), None))
                con.append((Sketcher.Constraint("Distance", cg, cm["a"], gid, w), papel))
        # como os vizinhos se encostam
        pares = [(t, t + 1) for t in range(nit - 1)]
        if fechado:
            pares.append((nit - 1, 0))
        for t1, t2 in pares:
            (tp1, i1, e1), (tp2, i2, e2) = itens[t1], itens[t2]
            g1, g2 = ids[t1], ids[t2]
            p1, p2 = pos_item[t1]["b"], pos_item[t2]["a"]
            if tp1 == "canto" or tp2 == "canto":
                con.append((Sketcher.Constraint("Tangent", g1, p1, g2, p2), None))
                continue
            kind = jt.get(i1, "coincidente")
            if kind == "tangente":
                con.append((Sketcher.Constraint("Tangent", g1, p1, g2, p2), None))
            else:
                con.append((Sketcher.Constraint("Coincident", g1, p1, g2, p2), None))

    # ---- pontas: linha de tampa (normal com Fechar pontas; senão de construção, só para travar)
    tampas = []
    for onde, (ee, ed) in res["pontas"]:
        g = linha(ee[onde], ed[onde])
        gid = sk.addGeometry(_geo(g)[0], not res["fechar_pontas"])
        tampas.append(gid)
        t_esq = 0 if onde == "a" else len(lados_ids[+1]) - 1
        t_dir = 0 if onde == "a" else len(lados_ids[-1]) - 1
        ic = 0 if onde == "a" else n - 1
        cg, cm = mapa_c[ic]
        m_e = cm if zero[+1] else _geo(res["lados"][+1][t_esq][2])[1]
        m_d = cm if zero[-1] else _geo(res["lados"][-1][t_dir][2])[1]
        con.append((Sketcher.Constraint("Coincident", gid, 1, lados_ids[+1][t_esq], m_e[onde]), None))
        con.append((Sketcher.Constraint("Coincident", gid, 2, lados_ids[-1][t_dir], m_d[onde]), None))
        if not algum_zero:      # com um lado 0 a ponta da tampa já é a ponta da linha de centro
            con.append((Sketcher.Constraint("PointOnObject", cg, cm[onde], gid), None))
        if els[ic]["t"] == "L":
            con.append((Sketcher.Constraint("Perpendicular", gid, cg), None))
        else:
            con.append((Sketcher.Constraint("PointOnObject", cg, 3, gid), None))

    base = sk.ConstraintCount
    sk.addConstraint([c for c, _p in con])
    papeis = {base + k: p for k, (_c, p) in enumerate(con)}

    # ---- tira o que o resolvedor acha redundante (larguras que já saem dos cantos, por exemplo)
    for _volta in range(12):
        sk.solve()
        red = sorted(set(list(getattr(sk, "RedundantConstraints", []) or []) +
                         list(getattr(sk, "PartiallyRedundantConstraints", []) or [])), reverse=True)
        red = [r - 1 for r in red if r - 1 >= base]
        if not red:
            break
        # prefere tirar a de largura (as outras fixam a forma), e entre elas o raio de canto (a cota visível
        # tem de ser a distância); uma de cada vez, da mais nova
        larg = [r for r in red if papeis.get(r)]
        larg.sort(key=lambda r: (sk.Constraints[r].Type != "Radius", -r))
        alvo = (larg or red)[0]
        sk.delConstraint(alvo)
        papeis = {(k if k < alvo else k - 1): p for k, p in papeis.items() if k != alvo}

    # ---- cotas de largura: a primeira de cada lado ganha nome, as outras seguem ela
    vertices = [e["a"] for e in els] + ([] if fechado else [els[-1]["b"]])
    centro_caminho = V(sum(p.x for p in vertices) / len(vertices), sum(p.y for p in vertices) / len(vertices), 0)
    nomes = {}
    for s, base_nome in ((+1, "LarguraEsquerda"), (-1, "LarguraDireita")):
        ks = sorted(k for k, p in papeis.items() if p == ("largura", s))
        if not ks:
            continue
        # a cota com nome é uma distância (não um raio de canto), posta no meio do trecho
        dist = [k for k in ks if sk.Constraints[k].Type == "Distance"]
        if dist:
            ks.remove(dist[0])
            ks.insert(0, dist[0])
            _cota_no_meio(sk, ks[0], s, {+1: esq, -1: dir}, centro_caminho, mm_por_px, cabe)
        nome = _nome_livre(sk, base_nome)
        sk.renameConstraint(ks[0], nome)
        nomes[s] = nome
        for k in ks[1:]:
            sk.setExpression(".Constraints[%d]" % k, ".Constraints.%s" % nome)
        # só as duas cotas com nome aparecem no desenho; as que seguem elas ficam escondidas
        if ks[1:]:
            try:
                sk.setVirtualSpace(ks[1:], True)
            except Exception:
                pass
    if recalcular:
        sk.recompute()
    return {"centro": [g for g, _m in mapa_c], "esq": lados_ids[+1], "dir": lados_ids[-1], "pontas": tampas,
            "avisos": res["avisos"], "nomes": (nomes.get(+1), nomes.get(-1))}


# ============================================================================ interface
PARAM = "User parameter:BaseApp/Preferences/Mod/Usinix/LinhaDupla"
ENCAIXE_PX = 10          # distância (pixels) para encaixar num ponto que já existe
ANGULO_EIXO = 2.5        # graus: perto disso da horizontal/vertical, o trecho fica exatamente nela
AJUDA_CLIQUES = ("Clique os pontos da linha de centro. Enter conclui e sai; clique duplo ou botão direito "
                 "conclui e continua para a próxima; "
                 "Backspace desfaz o último ponto; Esc sai. Clicar no primeiro ponto fecha o caminho.")
AJUDA_SELECAO = "A linha dupla segue as linhas selecionadas. Enter ou ✓ conclui."

_ATUAL = {"ferramenta": None}

if FreeCAD.GuiUp:
    import FreeCADGui
    from PySide import QtCore, QtGui, QtWidgets

    try:
        import shiboken6 as shiboken
    except ImportError:  # pragma: no cover
        import shiboken2 as shiboken

    def modo_continuo():
        """Preferência do FreeCAD (Esboço › Modo contínuo): a ferramenta continua depois de desenhar."""
        return FreeCAD.ParamGet("User parameter:BaseApp/Preferences/Mod/Sketcher").GetBool(
            "ContinuousCreationMode", True)

    def _params():
        return FreeCAD.ParamGet(PARAM)

    def esboco_em_edicao():
        try:
            vp = FreeCADGui.ActiveDocument.getInEdit() if FreeCADGui.ActiveDocument else None
            obj = vp.Object if vp is not None else None
        except Exception:
            return None
        return obj if obj is not None and obj.TypeId == "Sketcher::SketchObject" else None

    def arestas_selecionadas(sk):
        """geoIds das linhas/arcos do esboço sk selecionados (no modo de edição: Edge1 = geometria 0)."""
        ids = []
        try:
            for s in FreeCADGui.Selection.getSelectionEx(sk.Document.Name):
                if s.Object != sk:
                    continue
                for nome in s.SubElementNames:
                    nome = nome.rpartition(".")[2]
                    if nome.startswith("Edge") and nome[4:].isdigit():
                        g = int(nome[4:]) - 1
                        if 0 <= g < sk.GeometryCount and g not in ids:
                            ids.append(g)
        except Exception:
            return []
        return ids

    class Previa:
        """Linha de centro (tracejada, laranja), os dois lados (azul) e os pontos clicados, em Coin."""

        def __init__(self, vista):
            from pivy import coin
            self.vista = vista
            self.raiz = coin.SoSeparator()
            pick = coin.SoPickStyle()
            pick.style = coin.SoPickStyle.UNPICKABLE
            self.raiz.addChild(pick)
            self.centro = self._camada((0.969, 0.62, 0.0), 1.5, 0xF0F0)
            self.lados = self._camada((0.0, 0.45, 1.0), 2.0, 0xFFFF)
            sep = coin.SoSeparator()
            cor = coin.SoBaseColor()
            cor.rgb = (0.969, 0.62, 0.0)
            est = coin.SoDrawStyle()
            est.pointSize = 7
            self.coords_pts = coin.SoCoordinate3()
            self.pts = coin.SoPointSet()
            self.pts.numPoints.setValue(0)
            for x in (est, cor, self.coords_pts, self.pts):
                sep.addChild(x)
            self.raiz.addChild(sep)
            vista.getSceneGraph().addChild(self.raiz)

        def _camada(self, rgb, larg, padrao):
            from pivy import coin
            sep = coin.SoSeparator()
            cor = coin.SoBaseColor()
            cor.rgb = rgb
            est = coin.SoDrawStyle()
            est.lineWidth = larg
            est.linePattern = padrao
            co = coin.SoCoordinate3()
            ls = coin.SoLineSet()
            ls.numVertices.setValue(0)
            for x in (est, cor, co, ls):
                sep.addChild(x)
            self.raiz.addChild(sep)
            return co, ls

        @staticmethod
        def _por(camada, polilinhas):
            co, ls = camada
            pts = [p for pl in polilinhas for p in pl]
            co.point.setNum(0)
            if pts:
                co.point.setValues(0, len(pts), [(p.x, p.y, p.z) for p in pts])
                ls.numVertices.setValues(0, len(polilinhas), [len(pl) for pl in polilinhas])
            ls.numVertices.setNum(len(polilinhas))

        def mostrar(self, centro, lados, pontos):
            self._por(self.centro, [centro] if len(centro) > 1 else [])
            self._por(self.lados, lados)
            self.coords_pts.point.setNum(0)
            if pontos:
                self.coords_pts.point.setValues(0, len(pontos), [(p.x, p.y, p.z) for p in pontos])
            self.pts.numPoints.setValue(len(pontos))

        def remover(self):
            try:
                self.vista.getSceneGraph().removeChild(self.raiz)
            except Exception:
                pass

    class Ferramenta(QtCore.QObject):
        """A ferramenta em uso: painel no topo do painel de tarefas, cliques na vista e prévia."""

        def __init__(self, sk, geo_ids=None):
            super().__init__(FreeCADGui.getMainWindow())
            self.sk = sk
            self.doc = sk.Document
            self.geo_ids = list(geo_ids or [])
            self.pontos = []          # coordenadas do esboço
            self.encaixes = {}        # índice do ponto: (geoId, pos)
            self.horiz, self.vert = set(), set()
            self.cursor = None
            self.ultimo_resultado = None
            gdoc = FreeCADGui.getDocument(self.doc.Name)
            self.vista = gdoc.activeView() if gdoc else None
            self.gp = sk.getGlobalPlacement()
            self.viewport = None
            self.previa = Previa(self.vista) if self.vista is not None else None
            self._pontos_esboco = None
            self.form = self._montar()
            self._encaixar_painel()
            self._ligar()
            self.timer = QtCore.QTimer(self)
            self.timer.setInterval(400)
            self.timer.timeout.connect(self._vigiar)
            self.timer.start()
            self.atualizar()

        # ---- painel
        def _montar(self):
            import UsinixPainel as P
            p = _params()
            w = QtWidgets.QFrame()
            w.setObjectName("UsinixLinhaDupla")
            w.setStyleSheet("#UsinixLinhaDupla{background:palette(base);border:1px solid #003A70;border-radius:6px}")
            lay = QtWidgets.QVBoxLayout(w)
            lay.setContentsMargins(10, 8, 10, 10)
            topo = QtWidgets.QHBoxLayout()
            tit = QtWidgets.QLabel("<b>Linha dupla</b>")
            tit.setStyleSheet("color:#003A70;font-size:14px")
            topo.addWidget(tit)
            topo.addStretch(1)
            self.bt_ok = QtWidgets.QToolButton()
            self.bt_ok.setText("✓")
            self.bt_ok.setToolTip("Concluir e sair")
            self.bt_ok.setObjectName("UsinixLinhaDuplaOK")
            self.bt_sair = QtWidgets.QToolButton()
            self.bt_sair.setText("✗")
            self.bt_sair.setToolTip("Sair sem desenhar o que está em andamento (Esc)")
            self.bt_sair.setObjectName("UsinixLinhaDuplaSair")
            for b, cor in ((self.bt_ok, "#1E7A4C"), (self.bt_sair, "#A33A2B")):
                b.setStyleSheet("QToolButton{font-size:16px;font-weight:bold;color:%s;padding:0 6px}" % cor)
                topo.addWidget(b)
            lay.addLayout(topo)
            self.lb_pontos = QtWidgets.QLabel()
            lay.addWidget(self.lb_pontos)
            grade = QtWidgets.QFormLayout()
            # 0 vale: aquele lado é a própria linha de centro (uma linha e a sua paralela)
            e0, d0 = p.GetFloat("Esquerda", 5.0), p.GetFloat("Direita", 5.0)
            if e0 <= 0 and d0 <= 0:
                e0 = d0 = 5.0
            self.esq = P.numero(e0, 0.0, 100000.0, " mm", 2)
            self.dir = P.numero(d0, 0.0, 100000.0, " mm", 2)
            self.esq.setObjectName("UsinixLarguraEsquerda")
            self.dir.setObjectName("UsinixLarguraDireita")
            self.esq.setToolTip("Distância da linha de centro até a linha da esquerda (de quem anda do primeiro "
                                "ponto para o segundo). Com 0, a linha de centro é a linha da esquerda.")
            self.dir.setToolTip("Distância da linha de centro até a linha da direita. Com 0, a linha de centro "
                                "é a linha da direita.")
            grade.addRow("Largura esquerda", self.esq)
            grade.addRow("Largura direita", self.dir)
            lay.addLayout(grade)
            self.arred = P.marcar("Arredondar cantos", p.GetBool("Arredondar", False))
            self.fechar = P.marcar("Fechar caminho", p.GetBool("Fechar", False))
            self.fechar.setToolTip("Liga o último ponto ao primeiro em toda linha dupla desenhada por cliques, "
                                   "até você desmarcar (clicar no primeiro ponto fecha só aquela linha).")
            self.pontas = P.marcar("Fechar pontas", p.GetBool("Pontas", False))
            self.arred.setToolTip("Por fora, os cantos viram arcos com raio igual à largura daquele lado.")
            self.pontas.setToolTip("Liga as duas linhas nas pontas, formando um contorno fechado.")
            for c in (self.arred, self.fechar, self.pontas):
                lay.addWidget(c)
            if self.geo_ids:
                self.fechar.setEnabled(False)
                self.fechar.setToolTip("Com linhas selecionadas, o caminho fecha sozinho se elas fecham.")
            self.lb_ajuda = QtWidgets.QLabel(AJUDA_SELECAO if self.geo_ids else AJUDA_CLIQUES)
            self.lb_ajuda.setWordWrap(True)
            self.lb_ajuda.setStyleSheet("color:#5B6876")
            lay.addWidget(self.lb_ajuda)
            self.lb_msg = QtWidgets.QLabel()
            self.lb_msg.setWordWrap(True)
            self.lb_msg.setObjectName("UsinixLinhaDuplaMensagem")
            lay.addWidget(self.lb_msg)
            for sb in (self.esq, self.dir):
                sb.setMinimumWidth(60)
                sb.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
            for x in (self.lb_ajuda, self.lb_msg, self.lb_pontos):
                x.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
            w.setMinimumWidth(0)
            w.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
            self.bt_ok.clicked.connect(self.ok)
            self.bt_sair.clicked.connect(self.sair)
            for s in (self.esq, self.dir):
                s.valueChanged.connect(lambda *_a: self.atualizar())
            for c in (self.arred, self.fechar, self.pontas):
                c.toggled.connect(lambda *_a: self.atualizar())
            return w

        def _encaixar_painel(self):
            import UsinixUI as UI
            panel = UI.painel_de_tarefas()
            if panel is not None and panel.layout() is not None:
                panel.layout().insertWidget(0, self.form)
            else:   # sem painel de tarefas visível: janela solta por cima
                self.form.setParent(FreeCADGui.getMainWindow(), QtCore.Qt.Tool)
                self.form.show()

        def mensagem(self, texto, tipo="info"):
            cor = {"erro": "#A33A2B", "ok": "#1E7A4C"}.get(tipo, "#5B6876")
            self.lb_msg.setStyleSheet("color:%s" % cor)
            self.lb_msg.setText(texto or "")

        # ---- vista
        def _ligar(self):
            if self.vista is None:
                return
            for vw in self._viewers():
                self.viewport = vw.viewport()
                self.viewport.installEventFilter(self)
                self.viewport.setMouseTracking(True)
                break
            QtWidgets.QApplication.instance().installEventFilter(self)

        def _viewers(self):
            try:
                w = self.vista.graphicsView()
            except Exception:
                w = None
            achados = []
            if w is not None:
                achados = [w] if w.metaObject().className() == "Gui::View3DInventorViewer" else []
            if not achados:
                mw = FreeCADGui.getMainWindow()
                mdi = mw.findChild(QtWidgets.QMdiArea)
                sw = mdi.activeSubWindow() if mdi else None
                alvo = sw.widget() if sw else None
                if alvo is not None:
                    achados = [v for v in alvo.findChildren(QtWidgets.QAbstractScrollArea)
                               if v.metaObject().className() == "Gui::View3DInventorViewer"]
            return achados

        def _desligar(self):
            try:
                QtWidgets.QApplication.instance().removeEventFilter(self)
            except Exception:
                pass
            if self.viewport is not None and shiboken.isValid(self.viewport):
                self.viewport.removeEventFilter(self)
            self.viewport = None

        def ponto_da_tela(self, x, y):
            """Ponto do plano do esboço (coordenadas do esboço) sob o pixel (x, y) da vista (como o Coin: y para
            cima, pixels do dispositivo)."""
            v = self.vista
            p0 = V(v.getPoint(int(x), int(y)))
            d = V(v.getViewDirection())
            try:
                cam = v.getCameraNode()
                if cam.getTypeId().getName() == "PerspectiveCamera":
                    d = p0 - V(*cam.position.getValue().getValue())
            except Exception:
                pass
            n = self.gp.Rotation.multVec(V(0, 0, 1))
            den = d.dot(n)
            if abs(den) < 1e-12:
                return None
            g = p0 + d * ((self.gp.Base - p0).dot(n) / den)
            loc = self.gp.inverse().multVec(g)
            return V(loc.x, loc.y, 0)

        def mm_por_px(self):
            """Quantos mm do esboço cabem num pixel da vista agora (para pôr o texto das cotas perto)."""
            try:
                a = self.ponto_da_tela(100, 100)
                b = self.ponto_da_tela(200, 100)
                if a is None or b is None:
                    return None
                return (b - a).Length / 100.0 or None
            except Exception:
                return None

        def cabe_na_tela(self, local):
            """O ponto do esboço aparece na área de desenho agora (com uma margem de 8 pixels)?"""
            try:
                x, y = self._tela(local)[:2]
                dpr = self.viewport.devicePixelRatioF() if self.viewport is not None else 1.0
                w, h = self.viewport.width() * dpr, self.viewport.height() * dpr
                m = 8 * dpr
                return m <= x <= w - m and m <= y <= h - m
            except Exception:
                return True

        def _tela(self, local):
            q = self.vista.getPointOnScreen(self.gp.multVec(local))
            return V(q[0], q[1], 0)

        def _candidatos(self):
            if self._pontos_esboco is None:
                pts = [(V(0, 0, 0), (-1, 1))]
                for g in range(self.sk.GeometryCount):
                    for pos in (1, 2, 3):
                        try:
                            p = self.sk.getPoint(g, pos)
                        except Exception:
                            continue
                        pts.append((V(p.x, p.y, 0), (g, pos)))
                self._pontos_esboco = pts
            return self._pontos_esboco

        def encaixar(self, x, y):
            """(ponto, referência) para o pixel (x, y): encaixa no primeiro ponto clicado, em pontos do esboço,
            ou na horizontal/vertical do ponto anterior. referência: ("primeiro",), ("ponto", g, pos),
            ("h",), ("v",) ou None."""
            p = self.ponto_da_tela(x, y)
            if p is None:
                return None, None
            tol = ENCAIXE_PX
            try:
                tol *= self.viewport.devicePixelRatioF() if self.viewport is not None else 1.0
            except Exception:
                pass
            alvo = V(x, y, 0)
            if len(self.pontos) >= 3 and not self.geo_ids:
                if (self._tela(self.pontos[0]) - alvo).Length <= tol:
                    return V(self.pontos[0]), ("primeiro",)
            melhor = None
            for q, ref in self._candidatos():
                dd = (self._tela(q) - alvo).Length
                if dd <= tol and (melhor is None or dd < melhor[0]):
                    melhor = (dd, q, ref)
            if melhor is not None:
                return V(melhor[1]), ("ponto",) + tuple(melhor[2])
            if self.pontos:
                a = self.pontos[-1]
                dv = p - a
                if dv.Length > 1e-9:
                    ang = abs(math.degrees(math.atan2(dv.y, dv.x)))
                    if min(ang, 180 - ang) <= ANGULO_EIXO:
                        return V(p.x, a.y, 0), ("h",)
                    if abs(ang - 90) <= ANGULO_EIXO:
                        return V(a.x, p.y, 0), ("v",)
            return p, None

        # ---- pontos
        def adicionar(self, p, ref=None):
            if ref and ref[0] == "primeiro":
                return self.concluir(fechar=True)      # fecha só esta, sem mexer na opção
            if self.pontos and (p - self.pontos[-1]).Length < 1e-6:
                return False
            i = len(self.pontos)
            self.pontos.append(V(p))
            if ref and ref[0] == "ponto":
                self.encaixes[i] = (ref[1], ref[2])
            elif ref and ref[0] == "h" and i > 0:
                self.horiz.add(i - 1)
            elif ref and ref[0] == "v" and i > 0:
                self.vert.add(i - 1)
            self.mensagem("")
            self.atualizar()
            return True

        def desfazer_ponto(self):
            if not self.pontos:
                return
            i = len(self.pontos) - 1
            self.pontos.pop()
            self.encaixes.pop(i, None)
            self.horiz.discard(i - 1)
            self.vert.discard(i - 1)
            self.atualizar()

        def limpar(self):
            self.pontos, self.encaixes, self.horiz, self.vert = [], {}, set(), set()
            self.atualizar()

        def opcoes(self):
            return dict(esq=self.esq.value(), dir=self.dir.value(), fechado=self.fechar.isChecked(),
                        arredondar=self.arred.isChecked(), pontas=self.pontas.isChecked())

        def atualizar(self):
            if not shiboken.isValid(self.form):
                return
            if self.geo_ids:
                self.lb_pontos.setText("Linhas escolhidas: %d" % len(self.geo_ids))
            else:
                n = len(self.pontos)
                self.lb_pontos.setText("Pontos: %s" % ("nenhum clicado" if n == 0 else
                                                       "1 clicado" if n == 1 else "%d clicados" % n))
            if self.previa is None:
                return
            o = self.opcoes()
            centro, lados = [], []
            try:
                if self.geo_ids:
                    els, _m, fech = elementos_do_esboco(self.sk, self.geo_ids)
                    res = calcular(els, o["esq"], o["dir"], fech, o["arredondar"], o["pontas"])
                else:
                    pts = list(self.pontos) + ([self.cursor] if self.cursor is not None else [])
                    centro = [self.gp.multVec(p) for p in pts + ([pts[0]] if o["fechado"] and len(pts) > 2 else [])]
                    res = None
                    if len(pts) >= 2:
                        try:
                            els, _p = caminho_de_pontos(pts, o["fechado"] and len(pts) > 2)
                            res = calcular(els, o["esq"], o["dir"], o["fechado"] and len(pts) > 2,
                                           o["arredondar"], o["pontas"])
                        except ErroLinhaDupla:
                            res = None
                if res is not None:
                    lados = [[self.gp.multVec(p) for p in pl] for pl in segmentos(res)]
            except ErroLinhaDupla as ex:
                self.mensagem(str(ex), "erro")
            self.previa.mostrar(centro, lados, [self.gp.multVec(p) for p in self.pontos])

        def _guardar_opcoes(self):
            p = _params()
            p.SetFloat("Esquerda", self.esq.value())
            p.SetFloat("Direita", self.dir.value())
            p.SetBool("Arredondar", self.arred.isChecked())
            p.SetBool("Pontas", self.pontas.isChecked())
            if not self.geo_ids:
                p.SetBool("Fechar", self.fechar.isChecked())

        def concluir(self, fechar=False):
            """Desenha a linha dupla do que foi clicado (ou selecionado). A ferramenta continua (cliques).
            fechar=True fecha esta linha (clique no primeiro ponto) sem mudar a opção "Fechar caminho"."""
            o = self.opcoes()
            if fechar:
                o["fechado"] = True
            if not self.geo_ids and len(self.pontos) < 2:
                self.mensagem("Clique pelo menos dois pontos.", "erro")
                return False
            self.doc.openTransaction(TITULO)
            try:
                if self.geo_ids:
                    r = criar(self.sk, esq=o["esq"], dir=o["dir"], arredondar=o["arredondar"], pontas=o["pontas"],
                              geo_ids=self.geo_ids, mm_por_px=self.mm_por_px(), cabe=self.cabe_na_tela)
                else:
                    fech = o["fechado"] and len(self.pontos) > 2
                    r = criar(self.sk, pontos=self.pontos, encaixes=self.encaixes, horizontais=self.horiz,
                              verticais=self.vert, mm_por_px=self.mm_por_px(), cabe=self.cabe_na_tela,
                              **dict(o, fechado=fech))
            except Exception as ex:
                self.doc.abortTransaction()
                self.mensagem(str(ex), "erro")
                return False
            self.doc.commitTransaction()
            self._guardar_opcoes()        # só o que deu certo fica para a próxima vez
            self.ultimo_resultado = r
            self._pontos_esboco = None
            self.cursor = None
            self.limpar()
            nomes = [n for n in r["nomes"] if n]
            if len(nomes) == 2:
                texto = "Linha dupla pronta. As larguras são as cotas %s e %s do esboço." % tuple(nomes)
            elif nomes:
                texto = "Linha dupla pronta. A largura é a cota %s do esboço." % nomes[0]
            else:
                texto = "Linha dupla pronta."
            if r["avisos"]:
                texto += " " + " ".join(r["avisos"])
            self.mensagem(texto, "ok")
            if self.geo_ids:
                self.geo_ids = []
                self.sair()
            return True

        def concluir_pelo_mouse_ou_tecla(self, sair=False):
            """Clique duplo ou botão direito: desenha e, com o modo contínuo do esboço desligado
            (Preferências › Esboço), sai da ferramenta, como as do FreeCAD. O Enter passa sair=True: quem
            aperta Enter terminou, então sai sempre (achado 68 da 1.34.6)."""
            feito = self.concluir()
            if feito and (sair or not modo_continuo()) and self.ativa():
                self.sair()
            return feito

        def _na_janela_da_cota(self):
            """Logo depois de um clique numa cota: o próximo clique é o segundo do duplo clique."""
            import time
            return time.monotonic() <= getattr(self, "_cota_ate", 0.0)

        def _segundo_clique_atrasado(self, ev):
            """Segundo clique do duplo clique (pela hora do evento) que o esboço já não reconheceria."""
            import time
            c = getattr(self, "_cota_clique", None)
            if not c or not c["soltou"]:
                return False
            limite = QtWidgets.QApplication.doubleClickInterval()
            d = ev.position() - c["pos"]
            return 0 <= ev.timestamp() - c["ts"] <= limite and abs(d.x()) + abs(d.y()) <= 5 and \
                (time.monotonic() - c["hora"]) * 1000.0 > limite * 0.9

        def _nome_da_cota_sob_cursor(self):
            """"Constraint3" quando o que está sob o mouse é uma cota com valor; senão None."""
            try:
                for n in FreeCADGui.Selection.getPreselection().SubElementNames:
                    n = n.split(".")[-1]
                    if n.startswith("Constraint") and \
                            self.sk.Constraints[int(n[10:]) - 1].Type in ("Distance", "DistanceX", "DistanceY",
                                                                          "Angle", "Radius", "Diameter"):
                        return n
            except Exception:
                pass
            return None

        def _editar_cota(self, nome):
            FreeCADGui.Selection.clearSelection()
            FreeCADGui.Selection.addSelection(self.sk, nome)
            FreeCADGui.runCommand("Sketcher_ChangeDimensionConstraint")

        def _cota_sob_cursor(self):
            """Uma cota (ou outra restrição) do esboço está sob o mouse: o clique é dela (o duplo clique abre a
            edição do valor), não um ponto novo da linha."""
            try:
                pre = FreeCADGui.Selection.getPreselection()
                if pre is None or pre.Object is None:
                    return False
                # esboço dentro de um corpo: a pré-seleção vem pelo corpo ("Sketch.Constraint3")
                direto = pre.Object.Name == self.sk.Name
                return any("Constraint" in n and (direto or (self.sk.Name + ".") in n)
                           for n in pre.SubElementNames)
            except Exception:
                return False

        def ok(self):
            if self.geo_ids or len(self.pontos) >= 2:
                if not self.concluir():
                    return
            self.sair()

        def sair(self):
            if _ATUAL.get("ferramenta") is self:
                _ATUAL["ferramenta"] = None
            try:
                self.timer.stop()
            except Exception:
                pass
            self._desligar()
            if self.previa is not None:
                self.previa.remover()
                self.previa = None
            if shiboken.isValid(self.form):
                self.form.hide()
                self.form.setParent(None)
                self.form.deleteLater()

        def ativa(self):
            return _ATUAL.get("ferramenta") is self

        def _vigiar(self):
            try:
                vivo = self.sk.Document is not None and esboco_em_edicao() is self.sk
            except Exception:
                vivo = False
            if not vivo:
                self.sair()

        # ---- eventos
        def _cursor_coin(self, ev=None):
            """Posição do mouse em pixels do Coin (y para cima), como View3DInventorViewer::fromQPoint."""
            try:
                if ev is not None and self.viewport is not None:
                    pos = ev.position() if hasattr(ev, "position") else ev.pos()
                    dpr = self.viewport.devicePixelRatioF()
                    alt = int(round(self.viewport.height() * dpr))
                    return int(round(pos.x() * dpr)), alt - int(round(pos.y() * dpr)) - 1
                x, y = self.vista.getCursorPos()
                return x, y
            except Exception:
                return None

        def _focar_vista(self):
            # o clique na vista é consumido aqui; sem isso o foco ficaria no campo de largura
            # e o Backspace apagaria o número em vez do último ponto
            try:
                f = QtWidgets.QApplication.focusWidget()
                if f is not None and f is not self.viewport:
                    f.clearFocus()
                self.viewport.setFocus(QtCore.Qt.MouseFocusReason)
            except Exception:
                pass

        def _campo_com_foco(self):
            f = QtWidgets.QApplication.focusWidget()
            return isinstance(f, (QtWidgets.QAbstractSpinBox, QtWidgets.QLineEdit, QtWidgets.QAbstractButton))

        def eventFilter(self, obj, ev):
            try:
                return self._evento(obj, ev)
            except Exception as ex:   # um erro aqui não pode travar a vista
                FreeCAD.Console.PrintWarning("Usinix: linha dupla: %s\n" % ex)
                return False

        def _evento(self, obj, ev):
            t = ev.type()
            if obj is self.viewport and not self.geo_ids:
                if t == QtCore.QEvent.MouseMove:
                    pos = self._cursor_coin(ev)
                    if pos is not None and self.pontos:
                        self.cursor, _ref = self.encaixar(*pos)
                        self.atualizar()
                    return False
                if t in (QtCore.QEvent.MouseButtonPress, QtCore.QEvent.MouseButtonDblClick) and \
                        ev.button() == QtCore.Qt.LeftButton and not self.pontos:
                    self._comer_soltar = False
                    if self._segundo_clique_atrasado(ev):
                        # o esboço mede o intervalo pela hora em que processa o clique: com o computador ocupado
                        # o segundo "chegava tarde" e a janela do valor não abria. Vale a hora do clique.
                        nome, self._cota_clique = self._cota_clique["nome"], None
                        self._da_cota = self._comer_soltar = True
                        self._cota_ate = 0.0
                        QtCore.QTimer.singleShot(0, lambda: self._editar_cota(nome))
                        return True
                    if self._na_janela_da_cota() or self._cota_sob_cursor():
                        # clique numa cota sem linha em andamento: vai para o esboço, com o segundo clique do duplo
                        # (depois do primeiro a cota fica selecionada e deixa de estar "sob o mouse") e cada soltar
                        # do botão (sem o soltar, o esboço ficava arrastando a cota)
                        import time
                        self._da_cota = True
                        self._cota_ate = time.monotonic() + \
                            QtWidgets.QApplication.doubleClickInterval() / 1000.0 + 0.15
                        nome = self._nome_da_cota_sob_cursor()
                        if nome:
                            self._cota_clique = {"nome": nome, "ts": ev.timestamp(), "hora": time.monotonic(),
                                                 "pos": ev.position(), "soltou": False}
                        return False
                if t == QtCore.QEvent.MouseButtonRelease and getattr(self, "_comer_soltar", False):
                    return True
                if t == QtCore.QEvent.MouseButtonRelease and getattr(self, "_da_cota", False):
                    # não zera aqui: o mesmo evento passa por mais de um filtro (aplicação e vista) e o segundo
                    # o engolia; zera no próximo clique que vira ponto
                    if getattr(self, "_cota_clique", None):
                        self._cota_clique["soltou"] = True
                    return False
                if t == QtCore.QEvent.MouseButtonPress:
                    self._da_cota = False
                    if ev.button() == QtCore.Qt.LeftButton and not (ev.modifiers() & QtCore.Qt.ControlModifier):
                        self._focar_vista()
                        pos = self._cursor_coin(ev)
                        if pos is not None:
                            p, ref = self.encaixar(*pos)
                            if p is not None:
                                self.adicionar(p, ref)
                        return True
                    if ev.button() == QtCore.Qt.RightButton:
                        if len(self.pontos) >= 2:
                            self.concluir_pelo_mouse_ou_tecla()
                        elif not self.pontos:
                            self.sair()
                        return True
                    return False
                if t == QtCore.QEvent.MouseButtonDblClick:
                    if ev.button() == QtCore.Qt.LeftButton:
                        if len(self.pontos) >= 2:
                            self.concluir_pelo_mouse_ou_tecla()
                        return True
                    return False
                if t == QtCore.QEvent.MouseButtonRelease and ev.button() in (QtCore.Qt.LeftButton,
                                                                             QtCore.Qt.RightButton):
                    return True
                return False
            if t in (QtCore.QEvent.KeyPress, QtCore.QEvent.ShortcutOverride):
                k = ev.key()
                janela = obj.window() if isinstance(obj, QtWidgets.QWidget) else QtWidgets.QApplication.activeWindow()
                if janela is not None and janela is not FreeCADGui.getMainWindow():
                    return False      # tecla de outra janela (um diálogo aberto por cima)
                if k == QtCore.Qt.Key_Escape:
                    if t == QtCore.QEvent.KeyPress:
                        if self.pontos:
                            self.limpar()
                        else:
                            self.sair()
                    return True        # o Esc não pode sair do esboço
                if self._campo_com_foco():
                    return False
                if k in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
                    if t == QtCore.QEvent.KeyPress:
                        if self.geo_ids:
                            self.concluir()
                        elif len(self.pontos) >= 2:
                            self.concluir_pelo_mouse_ou_tecla(sair=True)
                    return True
                desfaz = k == QtCore.Qt.Key_Backspace or (k == QtCore.Qt.Key_Z and
                                                         ev.modifiers() & QtCore.Qt.ControlModifier)
                if desfaz and self.pontos:
                    if t == QtCore.QEvent.KeyPress:
                        self.desfazer_ponto()
                    return True
            return False

    def iniciar(sk=None, geo_ids=None):
        """Abre a ferramenta no esboço em edição (ou em sk). Linhas selecionadas viram a linha de centro."""
        sk = sk or esboco_em_edicao()
        if sk is None:
            return None
        anterior = _ATUAL.get("ferramenta")
        if anterior is not None:
            anterior.sair()
        if geo_ids is None:
            geo_ids = arestas_selecionadas(sk)
        if geo_ids:
            try:
                elementos_do_esboco(sk, geo_ids)
            except ErroLinhaDupla as ex:
                QtWidgets.QMessageBox.information(FreeCADGui.getMainWindow(), TITULO,
                                                  "%s\n\nSem seleção, a ferramenta desenha por cliques." % ex)
                return None
            try:
                FreeCADGui.Selection.clearSelection()
            except Exception:
                pass
        f = Ferramenta(sk, geo_ids)
        _ATUAL["ferramenta"] = f
        return f

    def ferramenta():
        return _ATUAL.get("ferramenta")

    class CmdLinhaDupla:
        def GetResources(self):
            import UsinixUtil
            return {"Pixmap": UsinixUtil.icone("linha_dupla.svg"), "MenuText": "Linha dupla",
                    "ToolTip": "Desenha duas linhas paralelas, uma de cada lado de uma linha de centro clicada na "
                               "vista (ou das linhas selecionadas). As larguras viram cotas do esboço e a linha de "
                               "centro fica como construção."}

        def IsActive(self):
            return esboco_em_edicao() is not None

        def Activated(self):
            iniciar()

    def registrar_comandos():
        FreeCADGui.addCommand("Usinix_LinhaDupla", CmdLinhaDupla())
