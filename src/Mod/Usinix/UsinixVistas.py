# SPDX-License-Identifier: LGPL-2.1-or-later
"""Paleta de vistas e cotas gerais para a aba Desenho.

Um clique põe uma vista (frontal, superior, laterais, inferior, posterior ou isométrica) da peça
numa folha — a folha aberta, uma já existente ou uma folha ABNT nova. As vistas ortogonais entram
no mesmo grupo de projeção (1º diedro), então ficam alinhadas e acompanham a escala da folha.
"Cotas gerais" põe o comprimento, a altura e a profundidade totais da peça nas vistas.
"""

import math

import FreeCAD

import UsinixUtil
import UsinixFolhas

VISTAS = (("Front", "Frontal"), ("Top", "Superior"), ("Left", "Lateral esquerda"),
          ("Right", "Lateral direita"), ("Bottom", "Inferior"), ("Rear", "Posterior"),
          ("Iso", "Isométrica"))
NOMES = dict(VISTAS)
ICONES = {"Front": "vista_frontal.svg", "Top": "vista_superior.svg", "Left": "vista_lateral.svg",
          "Right": "vista_lateral.svg", "Bottom": "vista_superior.svg", "Rear": "vista_frontal.svg",
          "Iso": "vista_iso.svg"}


# ============================================================================ lógica (sem interface)
def folhas(doc):
    return [o for o in (doc.Objects if doc else []) if o.isDerivedFrom("TechDraw::DrawPage")]


def _fontes(objs):
    return list(dict.fromkeys(o for o, _sh in UsinixUtil.pecas(objs)))


def _mesmas(a, b):
    return {o.Name for o in a} == {o.Name for o in b}


def grupo_da_peca(page, objs):
    """Grupo de projeção da folha que mostra exatamente essas peças (ou None)."""
    fontes = _fontes(objs)
    for v in page.Views:
        # compara as peças de cada lado: a folha de uma montagem (ou corpo) guarda a montagem em Source,
        # e quem pergunta pode passar a montagem ou as peças dela
        if v.isDerivedFrom("TechDraw::DrawProjGroup") and _mesmas(_fontes(v.Source), fontes):
            return v
    return None


def iso_da_peca(page, objs):
    fontes = _fontes(objs)
    for v in page.Views:
        if v.TypeId == "TechDraw::DrawViewPart" and _mesmas(_fontes(v.Source), fontes) \
                and abs(v.Direction.x - 1) < 1e-6 and abs(v.Direction.y + 1) < 1e-6:
            return v
    return None


def projecoes(grupo):
    return [v.Type for v in grupo.Views] if grupo is not None else []


def vistas_na_folha(page, objs):
    """Chaves das vistas dessa peça que a folha já tem."""
    r = projecoes(grupo_da_peca(page, objs))
    if iso_da_peca(page, objs) is not None:
        r.append("Iso")
    return r


def _so_dessa_peca(page, fontes):
    """A folha só tem vistas dessa peça (então a paleta pode ajustar escala e posições)."""
    for v in page.Views:
        if v.isDerivedFrom("TechDraw::DrawProjGroup") or v.TypeId == "TechDraw::DrawViewPart":
            if not _mesmas(_fontes(v.Source), fontes):
                return False
    return True


def adicionar_vista(page, objs, chave):
    """Põe a vista `chave` (ver VISTAS) das peças na folha e devolve o objeto criado.

    Se a vista já está lá, devolve a existente sem duplicar. Numa folha só dessa peça, a escala
    normalizada e as posições são refeitas para o conjunto caber, como no arranjo da Folha ABNT."""
    doc = page.Document
    fontes = _fontes(objs)
    if not fontes:
        raise ValueError("Escolha uma peça.")
    if chave not in NOMES:
        raise ValueError("Vista desconhecida: %s" % chave)
    grupo = grupo_da_peca(page, fontes)
    iso = iso_da_peca(page, fontes)
    feito = None
    fechou = False
    if chave != "Iso" and (grupo is None or chave not in projecoes(grupo)):
        fechou = UsinixFolhas.fechar_folha(page)
    if chave == "Iso":
        if iso is None:
            iso = UsinixFolhas.nova_iso(doc, page, fontes)
        feito = iso
    else:
        if grupo is None:
            grupo = UsinixFolhas.novo_grupo(doc, page, fontes, ("Front",))
        if chave not in projecoes(grupo):
            grupo.addProjection(chave)
        feito = [v for v in grupo.Views if v.Type == chave][0]
    antes = float(page.Scale or 1.0)
    if _so_dessa_peca(page, fontes):
        UsinixFolhas.posicionar(page, fontes, grupo, iso)
    elif feito is iso and iso is not None:
        iso.Scale = float(page.Scale or 1.0) * UsinixFolhas.FATOR_ISO
    doc.recompute()
    if abs(float(page.Scale or 1.0) - antes) > 1e-9:
        refazer(page)
    if fechou:
        UsinixFolhas.reabrir_folha(page)
    return feito


def refazer(page):
    """Depois de mudar a escala da folha, as vistas do grupo só refazem o desenho se forem tocadas."""
    for v in page.Views:
        if v.isDerivedFrom("TechDraw::DrawProjGroup"):
            for it in v.Views:
                it.touch()
        elif v.isDerivedFrom("TechDraw::DrawViewPart"):
            v.touch()
    page.Document.recompute()


def folha_tem_vistas(page):
    return any(v.isDerivedFrom("TechDraw::DrawViewPart") or v.isDerivedFrom("TechDraw::DrawProjGroup")
               for v in page.Views)


# ---------------------------------------------------------------------------- cotas gerais
def _vertices(vista):
    """[(nome, x, y)] dos vértices visíveis da vista, nas coordenadas da vista."""
    r = []
    i = 0
    while True:
        try:
            v = vista.getVertexByIndex(i)
        except Exception:
            break
        if v is None:
            break
        p = v.Point
        r.append(("Vertex%d" % i, p.x, p.y))
        i += 1
        if i > 20000:
            break
    return _sem_pontos_perdidos(vista, r)


def _sem_pontos_perdidos(vista, vs):
    """Tira os vértices fora da caixa da peça projetada: o cálculo de linhas ocultas do TechDraw às vezes deixa um
    ponto perdido longe (interseção singular de cilindros iguais), e as cotas gerais mediam até ele (43 m numa
    tubulação de 6 m)."""
    try:
        bb = UsinixFolhas._caixa(vista.Source)
        if bb is None or len(vs) < 3:
            return vs
        xs, ys = [], []
        for x in (bb.XMin, bb.XMax):
            for y in (bb.YMin, bb.YMax):
                for z in (bb.ZMin, bb.ZMax):
                    q = vista.projectPoint(FreeCAD.Vector(x, y, z))
                    xs.append(q.x)
                    ys.append(q.y)
        # a vista fica centrada na caixa projetada: só a meia largura e a meia altura importam
        hx = (max(xs) - min(xs)) / 2.0
        hy = (max(ys) - min(ys)) / 2.0
        mx = 0.05 * max(2 * hx, 2 * hy, 1.0)
        bons = [t for t in vs if abs(t[1]) <= hx + mx and abs(t[2]) <= hy + mx]
        return bons if len(bons) >= 2 else vs
    except Exception:
        return vs


def _largura_esperada(vista):
    """Largura (eixo X da vista, em mm de papel) que a peça deve ter na vista, pela caixa envolvente."""
    bb = UsinixFolhas._caixa(vista.Source)
    if bb is None:
        return None
    xs = []
    for x in (bb.XMin, bb.XMax):
        for y in (bb.YMin, bb.YMax):
            for z in (bb.ZMin, bb.ZMax):
                xs.append(vista.projectPoint(FreeCAD.Vector(x, y, z)).x)
    return max(xs) - min(xs)          # sem escala, como getVertexByIndex devolve


def vista_pronta(vista):
    """A linha oculta (HLR) é calculada em segundo plano, e depois de mudar a escala a geometria antiga
    fica até o cálculo novo terminar: só dá para cotar quando ela bate com a escala atual."""
    vs = _vertices(vista)
    if not vs:
        return False
    if vista.isDerivedFrom("TechDraw::DrawBrokenView"):
        # vista interrompida (barra comprida): a largura é menor que a da peça de propósito; a de antes nunca
        # ficava "pronta" e cada folha de barra esperava o tempo todo (20 s) antes do PDF
        return "Touched" not in vista.State
    try:
        esperada = _largura_esperada(vista)
    except Exception:
        return True
    if not esperada:
        return True
    obtida = max(t[1] for t in vs) - min(t[1] for t in vs)
    if abs(obtida - esperada) > 0.01 * esperada + 1e-6:
        # círculos e arcos passam dos vértices (a vista de topo de um eixo só tem o centro e a costura)
        try:
            xs = []
            for _n, e in _arestas(vista):
                import UsinixDetalhe as _D
                c = _D.caixa_aresta(e)
                if c is not None:
                    xs += [c[0], c[1]]
            if xs:
                obtida = max(xs) - min(xs)
        except Exception:
            pass
    # vale para as vistas ortogonais (a caixa projetada é o contorno); a isométrica não é cotada
    return abs(obtida - esperada) <= 0.01 * esperada + 1e-6 or abs(vista.Direction.x - 1) < 1e-6 \
        and abs(vista.Direction.y + 1) < 1e-6


def _extremos(vista, eixo):
    vs = _vertices(vista)
    if len(vs) < 2:
        return None
    k = 1 if eixo == "x" else 2
    a = min(vs, key=lambda t: t[k])
    b = max(vs, key=lambda t: t[k])
    if abs(b[k] - a[k]) < 1e-6:
        return None
    return a, b


def arrumar_arvore(vistas):
    """A árvore só põe a cota sob a vista que ela mede quando a vista é recalculada; sem isso as cotas novas
    ficam soltas na raiz do documento. Recalcula as vistas uma vez, no fim."""
    vs = list({x.Name: x for x in vistas if x is not None}.values())
    for v in vs:
        try:
            v.touch()
        except Exception:
            pass
    if vs:
        vs[0].Document.recompute()


def _cota(page, vista, tipo, a, b, rotulo, lado, afasta=8.0):
    """Cota entre os vértices a e b; `lado` (cima, baixo, esq, dir) diz de que lado da vista ela fica e
    `afasta`, a quantos mm de papel do contorno."""
    doc = vista.Document
    d = doc.addObject("TechDraw::DrawViewDimension", "Cota")
    d.Label = UsinixUtil.rotulo_unico(page.Document, rotulo)
    d.Type = tipo
    d.MeasureType = "Projected"
    d.References2D = [(vista, a[0]), (vista, b[0])]
    page.addView(d)
    # posição em mm de papel, a partir do centro da vista: 8 mm fora do contorno
    try:
        e = float(vista.getScale())
    except Exception:
        e = float(getattr(vista, "Scale", 1.0) or 1.0)
    vs = _vertices(vista)
    meia_l = max(abs(t[1]) for t in vs) * e
    meia_a = max(abs(t[2]) for t in vs) * e
    d.X, d.Y = {"cima": (0.0, meia_a + afasta), "baixo": (0.0, -(meia_a + afasta)),
                "esq": (-(meia_l + afasta), 0.0), "dir": (meia_l + afasta, 0.0)}[lado]
    _mm_acima_de_10m(d, abs(b[1] - a[1]) if tipo == "DistanceX" else abs(b[2] - a[2]))
    d.recompute()
    return d


def _mm_acima_de_10m(d, valor):
    """O esquema de unidades padrão do FreeCAD passa para metros a partir de 10 m, e a cota de uma linha de
    12.065 mm saía "12,06" (sem unidade, lida como milímetros). Acima de 10 m a cota da Usinix leva o valor em mm
    escrito (texto fixo: refeita pelo Cotar folha se a peça mudar)."""
    if valor < 9999.5:
        return
    try:
        txt = ("%.0f" % valor) if abs(valor - round(valor)) < 0.05 else ("%.1f" % valor).replace(".", ",")
        if "Arbitrary" in d.PropertiesList:
            d.Arbitrary = True
        d.FormatSpec = txt
    except Exception as exc:
        FreeCAD.Console.PrintLog("Usinix: cota acima de 10 m: %s\n" % exc)


def revolucao(objs):
    """Peça torneada (eixo, bucha, anel, polia): (eixo 3D, diâmetros externos, diâmetros internos), ou None.

    É torneada quando as faces cilíndricas e cônicas são todas coaxiais e o eixo é paralelo a X, Y ou Z."""
    import Part
    pecas = UsinixUtil.pecas(objs)
    if len(pecas) != 1:
        return None
    sh = pecas[0][1]
    cil = [f for f in sh.Faces if isinstance(f.Surface, Part.Cylinder)]
    curvas = [f for f in sh.Faces if not isinstance(f.Surface, Part.Plane)]
    if not cil:
        return None
    ref = max(cil, key=lambda f: f.Area).Surface
    eixo = FreeCAD.Vector(ref.Axis).normalize()
    if max(abs(eixo.x), abs(eixo.y), abs(eixo.z)) < 0.999:
        return None
    centro = FreeCAD.Vector(ref.Center)

    def coaxial(surf):
        a = FreeCAD.Vector(getattr(surf, "Axis", FreeCAD.Vector()))
        if a.Length < 1e-9 or abs(abs(a.normalize().dot(eixo)) - 1.0) > 1e-6:
            return False
        c = FreeCAD.Vector(getattr(surf, "Center", getattr(surf, "Apex", centro)))
        d = c - centro
        return (d - eixo * d.dot(eixo)).Length < 1e-3
    revol = tuple(c for c in (getattr(Part, "Cylinder", None), getattr(Part, "Cone", None),
                              getattr(Part, "Toroid", None)) if c is not None)
    fora = [f for f in curvas if not isinstance(f.Surface, revol)
            or not coaxial(f.Surface)]
    # rasgos de chaveta, furos radiais e roscas cosméticas são poucos: a peça segue sendo torneada
    if sum(f.Area for f in fora) > 0.15 * sum(f.Area for f in curvas):
        return None
    ext, inn = [], []
    for f in cil:
        if not coaxial(f.Surface):
            continue
        d = round(2.0 * f.Surface.Radius, 3)
        u0, u1, v0, v1 = f.ParameterRange
        p = f.valueAt((u0 + u1) / 2.0, (v0 + v1) / 2.0)
        n = f.normalAt((u0 + u1) / 2.0, (v0 + v1) / 2.0)
        rad = p - centro
        rad = rad - eixo * rad.dot(eixo)
        (ext if n.dot(rad) > 0 else inn).append(d)
    if not ext:
        return None
    # o contorno da peça, de lado, tem de ser o do maior diâmetro (chapa com um furo não é torneada)
    bb = sh.BoundBox
    lados = [L for L, k in ((bb.XLength, 0), (bb.YLength, 1), (bb.ZLength, 2)) if abs(eixo[k]) < 0.5]
    if any(abs(L - max(ext)) > 0.03 * max(ext) + 0.5 for L in lados):
        return None
    return eixo, sorted(set(ext), reverse=True), sorted(set(inn), reverse=True)


def _alinhado(vista, eixo):
    """'circulo' se a vista olha ao longo do eixo; 'x' ou 'y' se o eixo aparece deitado naquela direção."""
    d = FreeCAD.Vector(vista.Direction).normalize()
    if abs(abs(d.dot(eixo)) - 1.0) < 1e-6:
        return "circulo"
    xd = FreeCAD.Vector(getattr(vista, "XDirection", FreeCAD.Vector(1, 0, 0)))
    if xd.Length < 1e-9:
        xd = FreeCAD.Vector(1, 0, 0)
    return "x" if abs(abs(xd.normalize().dot(eixo)) - 1.0) < 1e-6 else "y"


def _alt_texto():
    """Altura do texto das cotas (mm): a preferência das folhas (3 mm no Usinix)."""
    try:
        import UsinixFolhas
        return UsinixFolhas.texto_cotas()
    except Exception:
        return 3.0


def _largura_texto(txt):
    """Largura aproximada, em mm de papel, do texto de uma cota."""
    return len(txt) * _alt_texto() * 0.62 + 1.0


def cotas_de_revolucao(page, por_tipo, rev):
    """Peça torneada, na vista longitudinal: ⌀ de cada trecho (no meio do trecho, entre as geratrizes; os
    textos que ficariam um em cima do outro são escalonados), o comprimento de cada trecho em corrente
    embaixo e o comprimento total em cima. Na vista do círculo, só o que a longitudinal não mostrou (o ⌀
    maior não se repete)."""
    eixo, ext, inn = rev
    criadas = []
    feitos = set()           # diâmetros já cotados
    longitudinal = circular = None
    for tipo in ("Front", "Top", "Left", "Right", "Bottom", "Rear"):
        v = por_tipo.get(tipo)
        if v is None:
            continue
        a = _alinhado(v, eixo)
        if a == "circulo":
            circular = circular or v
        elif longitudinal is None:
            longitudinal = (v, a)
    if longitudinal is not None:
        v, a = longitudinal
        vs = _vertices(v)
        k_ax, k_pp = (1, 2) if a == "x" else (2, 1)
        try:
            e = float(v.getScale())
        except Exception:
            e = 1.0
        ex = _extremos(v, "x" if a == "x" else "y")
        if ex:
            criadas.append(_cota(page, v, "DistanceX" if a == "x" else "DistanceY", ex[0], ex[1],
                                 "Comprimento total", "cima" if a == "x" else "esq", 16.0))
        trechos = []          # (meio ao longo do eixo, d, par de vértices, pontas ao longo)
        if vs:
            c = (min(t[k_pp] for t in vs) + max(t[k_pp] for t in vs)) / 2.0
            for d in ext[:8]:
                cima = [t for t in vs if abs(t[k_pp] - (c + d / 2.0)) < 1e-3]
                baixo = [t for t in vs if abs(t[k_pp] - (c - d / 2.0)) < 1e-3]
                par = None
                for t in cima:
                    b = min(baixo, key=lambda u: abs(u[k_ax] - t[k_ax]), default=None)
                    if b is not None and abs(b[k_ax] - t[k_ax]) < 1e-3:
                        par = (b, t)
                        break
                if par is None:
                    continue
                ao_longo = [t[k_ax] for t in cima]
                trechos.append(((min(ao_longo) + max(ao_longo)) / 2.0, d, par, (min(ao_longo), max(ao_longo))))
        # diâmetros: no meio de cada trecho; texto escalonado quando dois trechos vizinhos ficam perto
        ultimo, nivel = None, 0
        for meio, d, par, _pontas in sorted(trechos, key=lambda t: t[0]):
            txt = "⌀" + (_numero(d) % d)
            cota = _cota(page, v, "DistanceY" if a == "x" else "DistanceX", par[0], par[1],
                         "Ø %s" % UsinixUtil.fmt_dim(d), "dir" if a == "x" else "baixo", 9.0)
            cota.FormatSpec = "⌀" + _numero(d)
            perto = ultimo is not None and abs(meio - ultimo) * e < _alt_texto() * 1.6
            nivel = nivel + 1 if perto else 0
            desloca = 0.0
            if nivel:
                # sobe ou desce o texto (vertical na cota de diâmetro) o comprimento dele
                passo = _largura_texto(txt) + 1.5
                desloca = passo * ((nivel + 1) // 2) * (1 if nivel % 2 else -1)
            if a == "x":
                cota.X, cota.Y = meio * e, desloca
            else:
                cota.X, cota.Y = desloca, meio * e
            cota.recompute()
            criadas.append(cota)
            feitos.add(round(d, 2))
            ultimo = meio
        # comprimento de cada trecho, em corrente, do lado oposto ao total
        if ex and len(trechos) > 1:
            L = abs(ex[1][k_ax] - ex[0][k_ax])
            pos = [ex[0][k_ax], ex[1][k_ax]]
            for _m, _d, _p, (p0, p1) in trechos:
                pos += [p0, p1]
            junto = max(1.0, 0.01 * L)
            # os extremos da peça mandam: um chanfro junto da ponta não pode roubar o lugar do fim do eixo
            # (a corrente somava 49 num trecho de 50 e não fechava com o total)
            marcos = sorted({ex[0][k_ax], ex[1][k_ax]})
            for x in sorted(pos[2:]):
                if all(abs(x - m) > junto for m in marcos):
                    marcos.append(x)
            marcos.sort()
            if len(marcos) > 2:
                lado = "baixo" if a == "x" else "dir"
                for x0, x1 in zip(marcos[:-1], marcos[1:]):
                    va = min((t for t in vs if abs(t[k_ax] - x0) < 1e-3), key=lambda t: t[k_pp], default=None)
                    vb = min((t for t in vs if abs(t[k_ax] - x1) < 1e-3), key=lambda t: t[k_pp], default=None)
                    if va is None or vb is None:
                        continue
                    cota = _cota(page, v, "DistanceX" if a == "x" else "DistanceY", va, vb,
                                 "Trecho %s" % UsinixUtil.fmt_dim(abs(x1 - x0)), lado, 9.0)
                    if a == "x":
                        cota.X = (x0 + x1) / 2.0 * e
                    else:
                        cota.Y = (x0 + x1) / 2.0 * e
                    cota.recompute()
                    criadas.append(cota)
    try:
        nota_de_usinagem(page, longitudinal[0] if longitudinal else None, rev, feitos)   # anotação, não cota
    except Exception as exc:
        FreeCAD.Console.PrintLog("Usinix: nota de usinagem: %s\n" % exc)
    if circular is not None and ext and round(ext[0], 2) not in feitos:
        circ = [c for c in circulos_do_corte(circular) if c[3] and abs(2 * c[1] - ext[0]) < 1e-2]
        if circ:
            nome, r, (cx, cy), _i = circ[0]
            d = page.Document.addObject("TechDraw::DrawViewDimension", "Cota")
            d.Type = "Diameter"
            d.MeasureType = "Projected"
            d.References2D = [(circular, nome)]
            d.FormatSpec = "⌀" + _numero(2 * r)
            d.Label = UsinixUtil.rotulo_unico(page.Document, "Ø %s" % UsinixUtil.fmt_dim(2 * r))
            page.addView(d)
            try:
                e = float(circular.getScale())
            except Exception:
                e = 1.0
            ang = math.radians(45)
            d.X, d.Y = cx * e + (r * e + 8.0) * math.cos(ang), cy * e + (r * e + 8.0) * math.sin(ang)
            d.recompute()
            criadas.append(d)
    return criadas, circular


def detalhes_de_usinagem(objs, rev):
    """O que a corrente de trechos e os diâmetros não mostram numa peça torneada, medido no modelo: chanfros
    (tamanho × ângulo), rasgo de chaveta (largura, comprimento, profundidade) e furos axiais (rosca, ⌀,
    profundidade, ponta). Devolve [linhas de texto]."""
    import Part
    pecas = UsinixUtil.pecas(objs)
    if len(pecas) != 1:
        return []
    obj, sh = pecas[0]
    eixo, ext, inn = rev
    eixo = FreeCAD.Vector(eixo).normalize()
    cil = [f for f in sh.Faces if isinstance(f.Surface, Part.Cylinder)
           and abs(abs(FreeCAD.Vector(f.Surface.Axis).normalize().dot(eixo)) - 1) < 1e-6]
    if not cil:
        return []
    centro = FreeCAD.Vector(max(cil, key=lambda f: f.Area).Surface.Center)

    def ao_longo(bb_pts):
        return [(p - centro).dot(eixo) for p in bb_pts]

    def faixa(f):
        vals = ao_longo([v.Point for v in f.Vertexes]) or [0.0]
        return min(vals), max(vals)
    tot = ao_longo([v.Point for v in sh.Vertexes])
    zmin, zmax = min(tot), max(tot)
    linhas = []

    def externo(f):
        u0, u1, v0, v1 = f.ParameterRange
        pt = f.valueAt((u0 + u1) / 2.0, (v0 + v1) / 2.0)
        rad = pt - centro
        rad = rad - eixo * rad.dot(eixo)
        return f.normalAt((u0 + u1) / 2.0, (v0 + v1) / 2.0).dot(rad) > 0
    trechos = sorted((faixa(f) + (2 * f.Surface.Radius,)) for f in cil if externo(f))

    def diam_em(z):
        """⌀ externo no ponto z do eixo (o maior trecho que passa por ali)."""
        ds = [d for a, b, d in trechos if a - 1e-3 <= z <= b + 1e-3]
        return max(ds) if ds else None

    def na_ponta(z):
        """Ponta pelo diâmetro, não por esquerda/direita: o lado no papel depende da vista."""
        d = diam_da_ponta(z)
        return " (na ponta do Ø%s)" % UsinixUtil.fmt_dim(d) if d else ""

    def diam_da_ponta(z):
        """⌀ do trecho que chega na ponta z (o chanfro tira o cilindro da ponta: vale o trecho mais perto)."""
        if not trechos:
            return None
        return min(trechos, key=lambda t: min(abs(t[0] - z), abs(t[1] - z)))[2]

    def referencia(a, b):
        """Posição de [a, b] pela face mais perto: degrau (troca de ⌀) ou ponta da peça."""
        refs = {round(zmin, 3): "ponta", round(zmax, 3): "ponta"}
        # degrau: onde um trecho termina e outro de ⌀ diferente começa (a borda do chanfro não conta)
        pontas = [(round(z, 3), d) for za, zb, d in trechos for z in (za, zb)]
        for z, d in pontas:
            if z not in refs and zmin + 1e-3 < z < zmax - 1e-3 and \
                    any(abs(z2 - z) < 1e-3 and abs(d2 - d) > 1e-3 for z2, d2 in pontas):
                refs[z] = "degrau"
        cand = []
        for z, tipo in refs.items():
            if z <= a + 1e-3:
                cand.append((a - z, 0 if tipo == "degrau" else 1, z, tipo))
            elif z >= b - 1e-3:
                cand.append((z - b, 0 if tipo == "degrau" else 1, z, tipo))
        if not cand:
            return ""
        dist, _p, z, tipo = min(cand)
        if tipo == "degrau":
            return ", a %s do degrau" % UsinixUtil.fmt_dim(dist)
        return ", a %s da ponta do Ø%s" % (UsinixUtil.fmt_dim(dist), UsinixUtil.fmt_dim(diam_da_ponta(z) or 0))
    # chanfros: cones coaxiais curtos
    chanf = {}
    for f in sh.Faces:
        if not isinstance(f.Surface, Part.Cone):
            continue
        a, b = faixa(f)
        comp = b - a
        ang = math.degrees(f.Surface.SemiAngle)
        if comp <= 0 or comp > 0.25 * max(ext or [1.0]):
            continue
        raios = []
        for v in f.Vertexes:
            r = v.Point - centro
            raios.append((r - eixo * r.dot(eixo)).Length)
        if not raios or min(raios) < 0.05:
            continue                       # ponta da broca (cone até o eixo), não chanfro
        chave = (round(comp, 2), round(abs(ang)))
        chanf[chave] = chanf.get(chave, 0) + 1
    for (comp, ang), n in sorted(chanf.items()):
        linhas.append("%sChanfro %s × %d°" % ("%d× " % n if n > 1 else "", UsinixUtil.fmt_dim(comp), ang))
    # rasgo de chaveta: planos paralelos ao eixo
    planos = [f for f in sh.Faces if isinstance(f.Surface, Part.Plane)
              and abs(FreeCAD.Vector(f.Surface.Axis).normalize().dot(eixo)) < 1e-6]
    if planos:
        normais = [FreeCAD.Vector(f.Surface.Axis).normalize() for f in planos]
        lados = []
        for i in range(len(planos)):
            for j in range(i + 1, len(planos)):
                if abs(normais[i].dot(normais[j])) > 0.999:
                    dist = abs((planos[j].Vertexes[0].Point - planos[i].Vertexes[0].Point).dot(normais[i]))
                    if dist > 1e-3:
                        lados.append((dist, i, j))
        fundo = None
        if lados:
            _w, i0, _j0 = min(lados)
            for k, f in enumerate(planos):
                if abs(normais[k].dot(normais[i0])) < 1e-6:
                    p0 = f.Vertexes[0].Point - centro
                    dist = abs(p0.dot(normais[k]))
                    if dist > 1e-3 and (fundo is None or dist < fundo[0]):
                        fundo = (dist, k)
        if lados:
            larg, i, j = min(lados)
            a = min(faixa(planos[i])[0], faixa(planos[j])[0])
            b = max(faixa(planos[i])[1], faixa(planos[j])[1])
            # rasgo de ponta arredondada: as faces cilíndricas das pontas aumentam o comprimento
            pontas = [f for f in sh.Faces if isinstance(f.Surface, Part.Cylinder)
                      and abs(FreeCAD.Vector(f.Surface.Axis).normalize().dot(eixo)) < 1e-6
                      and abs(2 * f.Surface.Radius - larg) < 1e-3]
            for f in pontas:
                fa, fb = faixa(f)
                a, b = min(a, fa), max(b, fb)
            txt = "Rasgo de chaveta %s × %s" % (UsinixUtil.fmt_dim(larg), UsinixUtil.fmt_dim(b - a))
            if fundo is not None:
                meio = (a + b) / 2.0
                d_local = max([2 * f.Surface.Radius for f in cil if faixa(f)[0] - 1e-6 <= meio <= faixa(f)[1] + 1e-6
                               and (f.normalAt(0, 0).dot(f.valueAt(0, 0) - centro - eixo * (f.valueAt(0, 0) - centro).dot(eixo)) > 0)]
                              or [max(ext)])
                txt += ", prof. %s" % UsinixUtil.fmt_dim(d_local / 2.0 - fundo[0])
            txt += referencia(a, b)
            linhas.append(txt)
    # furos axiais (internos) com rosca ou profundidade
    roscas = {}
    for o in getattr(obj, "Group", []) or []:
        if o.TypeId == "PartDesign::Hole" and getattr(o, "Threaded", False):
            try:
                roscas[round(float(o.Diameter), 2)] = str(o.ThreadSize)
            except Exception:
                pass
    for f in cil:
        u0, u1, v0, v1 = f.ParameterRange
        pt = f.valueAt((u0 + u1) / 2.0, (v0 + v1) / 2.0)
        nrm = f.normalAt((u0 + u1) / 2.0, (v0 + v1) / 2.0)
        rad = pt - centro
        rad = rad - eixo * rad.dot(eixo)
        if nrm.dot(rad) > 0:
            continue                       # externo
        d = 2 * f.Surface.Radius
        a, b = faixa(f)
        passante = a <= zmin + 1e-3 and b >= zmax - 1e-3
        lado = "" if passante else na_ponta(zmin if abs(a - zmin) < abs(zmax - b) else zmax)
        rosca = roscas.get(round(d, 2)) or next((t for dd, t in roscas.items() if 0 <= dd - d < 1.6), None)
        if rosca:
            linhas.append("Furo roscado %s, prof. %s%s" % (rosca, UsinixUtil.fmt_dim(b - a), lado))
        elif not passante:
            linhas.append("Furo ⌀%s, prof. %s%s" % (UsinixUtil.fmt_dim(d), UsinixUtil.fmt_dim(b - a), lado))
    return list(dict.fromkeys(linhas))


def nota_de_usinagem(page, vista, rev, feitos=()):
    """Anotação com os detalhes de usinagem (ver detalhes_de_usinagem) ao lado da vista longitudinal."""
    if vista is None:
        return None
    objs = list(getattr(vista, "Source", []) or [])
    linhas = detalhes_de_usinagem(objs, rev)
    if not linhas:
        return None
    doc = page.Document
    n = doc.addObject("TechDraw::DrawViewAnnotation", "NotaUsinagem")
    n.Label = UsinixUtil.rotulo_unico(doc, "Nota de usinagem")
    page.addView(n)
    n.Text = linhas
    n.TextSize = _alt_texto()
    try:
        import UsinixDetalhe as D
        cx, cy = D._xy_na_folha(vista)
        tam = float(getattr(n.TextSize, "Value", n.TextSize))
        larg = max(len(t) for t in linhas) * tam * 0.58
        alt = len(linhas) * tam * 1.35
        _x0, _x1, y0, _y1 = D._caixa_da_vista(vista)
        abaixo = cy + y0 * float(vista.getScale()) - 22.0 - alt / 2.0      # embaixo da corrente de trechos
        x, y = D.lugar_livre(page, larg / 2.0 + 2.0, (cx, abaixo), ignorar=(n,), meia_y=alt / 2.0 + 2.0)
        n.X, n.Y = x, y
    except Exception as exc:
        FreeCAD.Console.PrintLog("Usinix: posição da nota de usinagem: %s\n" % exc)
        n.X, n.Y = 60.0, 40.0
    return n


def _so_tubulacao(objs):
    """Tubulação (ou objeto que pede sem cotas de furo, Proxy.COTAR_FUROS = False, como a linha de vida do Pro)."""
    try:
        import UsinixTubulacao as T
        lst = [getattr(o, "LinkedObject", None) or o for o in (objs or [])]
        return bool(lst) and all(T.e_tubulacao(o) or getattr(getattr(o, "Proxy", None), "COTAR_FUROS", True) is False
                                 for o in lst)
    except Exception:
        return False


def cotas_gerais(page, objs, furos=False):
    """Comprimento e altura totais na frontal; profundidade na lateral (ou na superior). Com furos=True,
    também a furação de cada vista (ver cotas_de_furos).

    Devolve a lista das cotas criadas. As vistas precisam estar calculadas (ver vista_pronta)."""
    if furos and _so_tubulacao(objs):
        # tubulação: os círculos são furos de flange, pontas de tubo e bocas de válvula, peças de catálogo; cotá-los
        # enchia a folha de "8× ⌀15,9" sem valor para a montagem (a linha se cota pelo isométrico e pela lista)
        furos = False
    grupo = grupo_da_peca(page, objs)
    if grupo is None:
        raise ValueError("Ponha a vista frontal da peça na folha antes das cotas.")
    por_tipo = {v.Type: v for v in grupo.Views}
    frente = por_tipo.get("Front")
    if frente is None:
        raise ValueError("Falta a vista frontal.")
    criadas = []
    try:
        rev = revolucao(objs)
    except Exception:
        rev = None
    if rev is not None:
        # peça torneada: diâmetros e comprimento, não "altura/profundidade" de caixa
        c, circular = cotas_de_revolucao(page, por_tipo, rev)
        criadas.extend(c)
        if furos:
            for tipo in ("Front", "Top", "Left", "Right", "Bottom", "Rear"):
                v = por_tipo.get(tipo)
                if v is None or v is circular:
                    continue        # na vista do círculo, os círculos concêntricos são degraus e chanfros
                criadas.extend(cotas_de_furos(page, v))
            if circular is not None:
                criadas.extend(_furos_internos(page, circular, rev))
        page.Document.recompute()
        arrumar_arvore([d.References2D[0][0] for d in criadas if d.References2D])
        return criadas
    # o lado livre de cada vista no 1º diedro: em cima da frontal só há a inferior; à esquerda, a lateral direita
    ex = _extremos(frente, "x")
    if ex:
        criadas.append(_cota(page, frente, "DistanceX", ex[0], ex[1], "Comprimento total",
                             "baixo" if "Bottom" in por_tipo and "Top" not in por_tipo else "cima"))
    ey = _extremos(frente, "y")
    if ey:
        criadas.append(_cota(page, frente, "DistanceY", ey[0], ey[1], "Altura total",
                             "dir" if "Right" in por_tipo and "Left" not in por_tipo else "esq"))
    lado = por_tipo.get("Left") or por_tipo.get("Right")
    cima = por_tipo.get("Top") or por_tipo.get("Bottom")
    if lado is not None:
        ez = _extremos(lado, "x")
        if ez:
            criadas.append(_cota(page, lado, "DistanceX", ez[0], ez[1], "Profundidade total", "cima"))
    elif cima is not None:
        ez = _extremos(cima, "y")
        if ez:
            criadas.append(_cota(page, cima, "DistanceY", ez[0], ez[1], "Profundidade total", "esq"))
    if furos:
        feitas = []          # direções já cotadas: o mesmo furo aparece como círculo na frontal e na posterior
        for tipo in ("Front", "Top", "Left", "Right", "Bottom", "Rear"):
            v = por_tipo.get(tipo)
            if v is None:
                continue
            d = FreeCAD.Vector(v.Direction)
            if any(abs(abs(d.dot(o)) - 1.0) < 1e-6 for o in feitas):
                continue
            c = cotas_de_furos(page, v)
            if c:
                feitas.append(d)
                criadas.extend(c)
    page.Document.recompute()
    arrumar_arvore([d.References2D[0][0] for d in criadas if d.References2D])
    return criadas


# ---------------------------------------------------------------------------- furação
def _numero(v):
    """Formato da cota: inteiro sem casas (14), senão uma casa (14,5)."""
    return "%.0f" if abs(v - round(v)) < 1e-6 else "%.1f"


def furos_da_vista(vista):
    """[(diâmetro, [(aresta, (x, y)), ...])] dos furos que a vista mostra como círculo inteiro, agrupados
    pelo diâmetro (maior primeiro). O círculo que é o próprio contorno (ponta de um eixo, tubo) fica de fora."""
    vs = _vertices(vista)
    if not vs:
        return []
    xmin, xmax = min(t[1] for t in vs), max(t[1] for t in vs)
    ymin, ymax = min(t[2] for t in vs), max(t[2] for t in vs)
    grupos = {}
    for nome, r, (cx, cy), inteiro in circulos_do_corte(vista):
        if not inteiro:
            continue
        if cx - r <= xmin + 1e-4 and cx + r >= xmax - 1e-4 and cy - r <= ymin + 1e-4 and cy + r >= ymax - 1e-4:
            continue
        if _ponta_de_tubo(vista, r, cx, cy):
            continue
        chave = round(2 * r, 3)
        grupos.setdefault(chave, []).append((nome, (cx, cy)))
    return sorted(grupos.items(), key=lambda t: -t[0])


def _pontas_convexas(vista):
    """[(x, y, R)] na vista das bordas circulares de cilindros externos (ponta de tubo, de barra redonda,
    de pino) com o eixo na direção de visada. Cache na própria vista enquanto a fonte não muda."""
    try:
        import UsinixBaloes as B
        d = FreeCAD.Vector(vista.Direction)
        d.normalize()
        fontes = list(vista.Source) + list(getattr(vista, "XSource", []) or [])
        chave = (tuple(o.Name for o in fontes), tuple(round(c, 6) for c in d),
                 tuple(round(getattr(o.Shape, "Volume", 0.0), 3) for o in fontes))
        cache = _PONTAS.get((vista.Document.Name, vista.Name))
        if cache and cache[0] == chave:
            return cache[1]
        out = []
        import Part
        centro = None
        for o in fontes:
            try:
                sh = Part.getShape(o)
            except Exception:
                sh = o.Shape
            for f in sh.Faces:
                sf = f.Surface
                if sf.__class__.__name__ != "Cylinder":
                    continue
                ax = FreeCAD.Vector(sf.Axis)
                if abs(abs(ax.dot(d)) - 1.0) > 1e-6:
                    continue
                u0, u1, v0, v1 = f.ParameterRange
                pt = f.valueAt((u0 + u1) / 2.0, (v0 + v1) / 2.0)
                n = f.normalAt((u0 + u1) / 2.0, (v0 + v1) / 2.0)
                rad = pt - sf.Center
                rad = rad - ax * rad.dot(ax)
                if rad.Length < 1e-9 or n.dot(rad) <= 0:
                    continue                     # cilindro interno (furo): fica
                for e in f.Edges:
                    if e.Curve.__class__.__name__ == "Circle":
                        if centro is None:
                            centro = vista.projectPoint(vista.getGeometricCenter())
                        a = B._ancora(vista, e.Curve.Center, centro)
                        out.append((a.x, a.y, e.Curve.Radius))
        _PONTAS[(vista.Document.Name, vista.Name)] = (chave, out)
        return out
    except Exception as exc:
        FreeCAD.Console.PrintLog("Usinix: pontas de tubo na vista: %s\n" % exc)
        return []


_PONTAS = {}


def _ponta_de_tubo(vista, r, cx, cy):
    """O círculo é a ponta de um tubo ou barra redonda vista de frente (o contorno externo ou o furo do tubo,
    concêntrico com ele e pouco menor), não um furo? Corrimão de escada dava "4× ⌀38,1 / ⌀34,1"."""
    tol = max(1e-3, 1e-4 * r)
    for x, y, R in _pontas_convexas(vista):
        if abs(x - cx) > tol + 1e-3 * R:
            continue
        if abs(y - cy) > tol + 1e-3 * R and abs(y + cy) > tol + 1e-3 * R:
            continue
        if r <= R + 1e-6 and r >= 0.7 * R:
            return True
    return False


def _furos_internos(page, vista, rev):
    """Na vista do círculo de uma peça torneada: o furo central (diâmetro interno) e os furos fora do
    centro (furação de flange, de polia), sem confundir chanfro e degrau com furo."""
    _eixo, ext, inn = rev
    criadas = []
    try:
        e = float(vista.getScale())
    except Exception:
        e = 1.0
    circ = [c for c in circulos_do_corte(vista) if c[3]]
    if not circ:
        return criadas
    grande = max(circ, key=lambda c: c[1])
    cx0, cy0 = grande[2]
    feitos = set()
    fora = {}
    for nome, r, (cx, cy), _i in circ:
        d = round(2 * r, 3)
        if math.hypot(cx - cx0, cy - cy0) >= 1e-3:
            fora.setdefault(d, []).append((nome, r, cx, cy))      # furação fora do centro
            continue
        if not any(abs(d - x) < 1e-2 for x in inn) or d in feitos:
            continue                  # concêntrico e não é furo: degrau ou chanfro
        feitos.add(d)
        criadas.append(_diametro(page, vista, nome, r, cx, cy, e, -135))
    for k, (d, lst) in enumerate(sorted(fora.items(), key=lambda t: -t[0])):
        nome, r, cx, cy = max(lst, key=lambda t: t[2] + t[3])
        criadas.append(_diametro(page, vista, nome, r, cx, cy, e, 45 + 25 * k, len(lst)))
    return criadas


def _diametro(page, vista, nome, r, cx, cy, e, angulo, n=1):
    d = 2 * r
    c = page.Document.addObject("TechDraw::DrawViewDimension", "Cota")
    c.Type = "Diameter"
    c.MeasureType = "Projected"
    c.References2D = [(vista, nome)]
    c.FormatSpec = ("%d× " % n if n > 1 else "") + "⌀" + _numero(d)
    txt = UsinixUtil.fmt_dim(d)
    c.Label = UsinixUtil.rotulo_unico(page.Document, ("%d× Ø %s" % (n, txt)) if n > 1 else "Ø %s" % txt)
    page.addView(c)
    ang = math.radians(angulo)
    c.X, c.Y = cx * e + (r * e + 8.0) * math.cos(ang), cy * e + (r * e + 8.0) * math.sin(ang)
    c.recompute()
    return c


def _vertice_em(vs, x, y, tol=1e-3):
    for t in vs:
        if abs(t[1] - x) < tol and abs(t[2] - y) < tol:
            return t
    return None


def _unicos(valores, tol=1e-3):
    r = []
    for v in sorted(valores):
        if not r or abs(v - r[-1]) > tol:
            r.append(v)
    return r


def cotas_de_furos(page, vista, max_posicoes=6):
    """Furação da vista: uma cota de diâmetro por grupo de furos iguais ("4× ⌀14") e a posição de cada
    linha e coluna de furos a partir do canto inferior esquerdo (cotas em linha de base, embaixo e à
    direita da vista). Com mais de `max_posicoes` linhas ou colunas, as posições daquele eixo ficam de fora
    (o desenho viraria um emaranhado; use a Tabela de furos). Devolve as cotas criadas."""
    grupos = furos_da_vista(vista)
    if not grupos:
        return []
    doc = page.Document
    try:
        e = float(vista.getScale())
    except Exception:
        e = float(getattr(vista, "Scale", 1.0) or 1.0)
    criadas = []
    for k, (diam, furos) in enumerate(grupos):
        nome, (cx, cy) = max(furos, key=lambda t: t[1][0] + t[1][1])       # o de cima à direita
        d = doc.addObject("TechDraw::DrawViewDimension", "Cota")
        d.Type = "Diameter"
        d.MeasureType = "Projected"
        d.References2D = [(vista, nome)]
        n = len(furos)
        d.FormatSpec = ("%d× " % n if n > 1 else "") + "⌀" + _numero(diam)
        txt = UsinixUtil.fmt_dim(diam)
        d.Label = UsinixUtil.rotulo_unico(page.Document, ("%d× Ø %s" % (n, txt)) if n > 1 else "Ø %s" % txt)
        page.addView(d)
        ang = math.radians(45 + 25 * k)
        dist = diam / 2.0 * e + 8.0
        d.X, d.Y = cx * e + dist * math.cos(ang), cy * e + dist * math.sin(ang)
        d.recompute()
        criadas.append(d)
    vs = _vertices(vista)
    xmin = min(t[1] for t in vs)
    ymin = min(t[2] for t in vs)
    canto = min((t for t in vs if abs(t[1] - xmin) < 1e-3), key=lambda t: t[2])        # embaixo à esquerda
    base_y = min((t for t in vs if abs(t[2] - ymin) < 1e-3), key=lambda t: t[1])
    centros = [c for _d, furos in grupos for _n, c in furos]
    xs = [x for x in _unicos(c[0] for c in centros) if abs(x - xmin) > 1e-3]
    ys = [y for y in _unicos(c[1] for c in centros) if abs(y - ymin) > 1e-3]
    if len(xs) <= max_posicoes:
        for i, x in enumerate(xs):
            cy = min(c[1] for c in centros if abs(c[0] - x) < 1e-3)
            alvo = _vertice_em(vs, x, cy)
            if alvo is not None:
                d = _cota(page, vista, "DistanceX", canto, alvo, "Posição do furo (X)", "baixo", 9.0 + 9.0 * i)
                d.X = (canto[1] + alvo[1]) / 2.0 * e          # texto no meio do trecho: não empilha
                d.recompute()
                criadas.append(d)
    if len(ys) <= max_posicoes:
        for i, y in enumerate(ys):
            cx = min(c[0] for c in centros if abs(c[1] - y) < 1e-3)
            alvo = _vertice_em(vs, cx, y)
            if alvo is not None:
                d = _cota(page, vista, "DistanceY", base_y, alvo, "Posição do furo (Y)", "dir", 9.0 + 9.0 * i)
                d.Y = (base_y[2] + alvo[2]) / 2.0 * e
                d.recompute()
                criadas.append(d)
    doc.recompute()
    return criadas


def esperar_vistas(vistas, segundos=20.0):
    """Espera o cálculo das vistas (útil em script e nos testes)."""
    import time
    try:
        from PySide import QtWidgets
    except ImportError:
        QtWidgets = None
    fim = time.time() + segundos
    tocar = time.time() + 1.5
    while time.time() < fim:
        atrasadas = [v for v in vistas if not vista_pronta(v)]
        if not atrasadas:
            return True
        if time.time() > tocar:
            # um recálculo pedido enquanto o anterior ainda rodava pode ter sido ignorado: pede de novo
            for v in atrasadas:
                v.touch()
            atrasadas[0].Document.recompute()
            tocar = time.time() + 3.0
        if QtWidgets is not None:
            QtWidgets.QApplication.processEvents()
        time.sleep(0.05)
    return False


# ---------------------------------------------------------------------------- folhas em lote
def pecas_do_lote(objs):
    """[(peça, quantidade)] das peças fabricadas da seleção (montagem, parte, estrutura ou peças), na ordem
    da árvore e sem repetir: peças iguais (o mesmo objeto, vínculos dele ou o mesmo código) viram uma folha
    só. Ficam de fora as compradas, as de referência, os cordões de solda e a tubulação."""
    import UsinixBOM
    r = []
    chaves = {}
    for obj, _sh, comprado in UsinixBOM.itens(objs):
        if comprado:
            continue
        base = UsinixBOM._alvo(obj)
        props = base.PropertiesList
        if ("Perna" in props and "Pecas" in props) or UsinixBOM._e_tubulacao(base):
            continue
        codigo = str(getattr(base, "Codigo", "") or "").strip() if "Codigo" in props else ""
        chave = ("codigo", codigo) if codigo else ("obj", base.Document.Name, base.Name)
        if chave in chaves:
            r[chaves[chave]][1] += 1
            continue
        chaves[chave] = len(r)
        r.append([base, 1])
    return [(o, q) for o, q in r]


def folhas_em_lote(doc, objs, formato="A3", norma=None, arranjo="3vistas_iso", prefixo="", cotas=True,
                   pasta_pdf=None, retrato=False):
    """Uma folha ABNT por peça (vistas no 1º diedro, legenda da peça, folha "k / n"), com as cotas gerais.

    prefixo: número do desenho de cada folha = prefixo + "-01", "-02"… (vazio: o código da peça, se tiver).
    pasta_pdf: também salva o PDF de cada folha nessa pasta. Devolve [(folha, peça, quantidade)]."""
    norma = norma or UsinixFolhas.NORMA_PADRAO
    lista = pecas_do_lote(objs)
    if not lista:
        raise ValueError("Nenhuma peça fabricada na seleção.")
    n = len(lista)
    feitas = []
    for k, (obj, qtd) in enumerate(lista, 1):
        campos = {"folha": "%d / %d" % (k, n)}
        if prefixo:
            campos["numero"] = "%s-%02d" % (prefixo.rstrip("-"), k)
        if qtd > 1:
            titulo = UsinixFolhas.campos_padrao(doc, [obj]).get("titulo") or obj.Label
            campos["titulo"] = "%s (%d×)" % (titulo, qtd)
        page = UsinixFolhas.nova_folha(doc, formato, norma, retrato if formato == "A4" else False, campos,
                                      [obj], arranjo=arranjo)
        page.Label = "Folha %02d - %s" % (k, obj.Label)
        feitas.append((page, obj, qtd))
    doc.recompute()
    if cotas:
        for page, obj, _q in feitas:
            grupo = grupo_da_peca(page, [obj])
            if grupo is None or "Front" not in projecoes(grupo):
                continue
            esperar_vistas(list(grupo.Views), 20.0)
            try:
                cotas_gerais(page, [obj], furos=True)
            except ValueError:
                pass
    if pasta_pdf:
        import os
        os.makedirs(pasta_pdf, exist_ok=True)
        for page, _o, _q in feitas:
            try:            # a moldura e a legenda só vão para o PDF depois que a folha foi mostrada
                page.ViewObject.show()
            except Exception:
                pass
            salvar_pdf(page, os.path.join(pasta_pdf, os.path.basename(nome_do_arquivo(page, "pdf"))))
    return feitas


# ---------------------------------------------------------------------------- cotas do corte
def e_corte(vista):
    return vista is not None and vista.isDerivedFrom("TechDraw::DrawViewSection")


def _arestas(vista):
    r = []
    i = 0
    while i < 20000:
        try:
            e = vista.getEdgeByIndex(i)
        except Exception:
            break
        if e is None:
            break
        r.append(("Edge%d" % i, e))
        i += 1
    return r


def circulos_do_corte(vista):
    """[(nome da aresta, raio, centro (x, y), círculo inteiro?)] dos furos e arcos da vista, sem repetir o
    mesmo círculo (mesmo centro e raio)."""
    vistos = []
    r = []
    for nome, e in _arestas(vista):
        c = getattr(e, "Curve", None)
        if c is None or not hasattr(c, "Radius") or not hasattr(c, "Center"):
            continue
        cen = FreeCAD.Vector(c.Center)
        rr = float(c.Radius)
        if any(abs(rr - r0) < 1e-4 and (cen - c0).Length < 1e-4 for r0, c0 in vistos):
            continue
        vistos.append((rr, cen))
        inteiro = e.isClosed() or abs((e.LastParameter - e.FirstParameter) - 2 * math.pi) < 1e-6
        r.append((nome, rr, (cen.x, cen.y), inteiro))
    return r


def cotas_do_corte(page, vista, limite_circulos=12):
    """Cotas na vista em corte: largura e altura totais do corte e o diâmetro (ou raio) de cada furo e
    arco cortado. Devolve as cotas criadas."""
    if not e_corte(vista):
        raise ValueError("Escolha uma vista em corte (Corte, na aba Desenho).")
    if not _vertices(vista):
        raise ValueError("A vista em corte ainda está sendo calculada; tente de novo.")
    doc = page.Document
    criadas = []
    ex = _extremos(vista, "x")
    if ex:
        criadas.append(_cota(page, vista, "DistanceX", ex[0], ex[1], "Largura do corte", "baixo"))
    ey = _extremos(vista, "y")
    if ey:
        criadas.append(_cota(page, vista, "DistanceY", ey[0], ey[1], "Altura do corte", "dir"))
    try:
        e = float(vista.getScale())
    except Exception:
        e = float(getattr(vista, "Scale", 1.0) or 1.0)
    for k, (nome, raio, (cx, cy), inteiro) in enumerate(circulos_do_corte(vista)[:limite_circulos]):
        d = doc.addObject("TechDraw::DrawViewDimension", "Cota")
        d.Type = "Diameter" if inteiro else "Radius"
        d.MeasureType = "Projected"
        d.References2D = [(vista, nome)]
        d.Label = UsinixUtil.rotulo_unico(page.Document, ("Ø %s" if inteiro else "R %s") % UsinixUtil.fmt(2 * raio if inteiro else raio, 1))
        page.addView(d)
        ang = math.radians(45 + 30 * k)
        dist = raio * e + 6.0
        d.X, d.Y = cx * e + dist * math.cos(ang), cy * e + dist * math.sin(ang)
        d.recompute()
        criadas.append(d)
    doc.recompute()
    return criadas


# ---------------------------------------------------------------------------- entregar
def pecas_da_folha(page):
    """Peças mostradas nos grupos de vistas da folha (na ordem em que aparecem), sem repetir."""
    r = []
    for v in page.Views:
        if v.isDerivedFrom("TechDraw::DrawProjGroup") or v.TypeId == "TechDraw::DrawViewPart":
            for o in v.Source:
                if all(o is not x for x in r):
                    r.append(o)
    return r


def nome_do_arquivo(page, extensao):
    """<pasta do projeto>/<nº do desenho ou nome da folha>.<ext>; sem projeto salvo, a pasta pessoal."""
    import os
    import re
    doc = page.Document
    pasta = os.path.dirname(doc.FileName) if doc.FileName else os.path.expanduser("~")
    numero = ""
    try:
        numero = dict(page.Template.EditableTexts).get("numero", "").strip()
    except Exception:
        pass
    base = numero or page.Label or "Folha"
    if doc.FileName and not numero:
        base = "%s - %s" % (os.path.splitext(os.path.basename(doc.FileName))[0], base)
    base = re.sub(r'[<>:"/\\|?*]+', "-", base).strip() or "Folha"
    return os.path.join(pasta, base + "." + extensao)


_DESENHADAS = {}


def folha_desenhada(page, tempo=20.0):
    """Abre a janela da folha e espera as vistas. O PDF de uma folha que nunca foi aberta sai com as vistas fora do
    lugar e sem o modelo da legenda (o TechDraw só monta a cena da folha quando a janela existe)."""
    if not FreeCAD.GuiUp:
        return
    import FreeCADGui
    import time
    chave = (page.Document.Name, page.Name)
    if time.time() - _DESENHADAS.get(chave, 0.0) < 3.0 and "Touched" not in page.State:
        return                                    # acabou de ser esperada (salvar_pdf → exportPageAsPdf)
    try:
        import UsinixFolhas
        UsinixFolhas._abrir_folha(page)
    except Exception as exc:
        FreeCAD.Console.PrintLog("Usinix: abrir a folha: %s\n" % exc)
    partes = []
    for v in page.Views:
        partes += list(v.Views) if v.TypeId == "TechDraw::DrawProjGroup" else [v]
    partes = [v for v in partes if v.isDerivedFrom("TechDraw::DrawViewPart")]
    try:
        esperar_vistas(partes, tempo)
    except Exception:
        pass
    fim = time.time() + 0.6
    while time.time() < fim:                      # a cena da janela redesenha depois do recálculo
        FreeCADGui.updateGui()
        time.sleep(0.05)
    _DESENHADAS[chave] = time.time()


def salvar_pdf(page, caminho=None):
    import TechDrawGui
    folha_desenhada(page)
    try:
        import UsinixConferirFolha
        UsinixConferirFolha.avisar(page)          # escala/material do carimbo, legenda e margem invadidas
    except Exception as exc:
        FreeCAD.Console.PrintLog("Usinix: conferência da folha: %s\n" % exc)
    caminho = caminho or nome_do_arquivo(page, "pdf")
    TechDrawGui.exportPageAsPdf(page, caminho)
    return caminho


def exportar_dxf(page, caminho=None):
    import TechDraw
    caminho = caminho or nome_do_arquivo(page, "dxf")
    TechDraw.writeDXFPage(page, caminho)
    return caminho


def folha_ativa():
    """A folha da janela ativa (ou None)."""
    try:
        import FreeCADGui as G
        from PySide import QtWidgets as W
        area = G.getMainWindow().findChild(W.QMdiArea)
        sub = area.activeSubWindow() if area is not None else None
        if sub is None:
            return None
        titulo = sub.windowTitle()
        doc = FreeCAD.ActiveDocument
        for p in folhas(doc):
            if p.Label and (titulo.startswith(p.Label) or (" : " + p.Label) in titulo or p.Label in titulo):
                return p
    except Exception:
        pass
    return None


# ============================================================================ interface
try:
    import FreeCADGui
    from PySide import QtCore, QtGui, QtWidgets
    import UsinixPainel as P
except ImportError:      # sem interface (testes de console)
    FreeCADGui = None
    P = None


def _filtro_pecas(obj, subs):
    return [(obj.Label, obj)] if UsinixUtil.pecas([obj]) else []


NOVA = "__nova__"

if P is not None:
    class PainelPaletaVistas(UsinixFolhas.ListaDePecas, P.PainelTarefa):
        titulo = "Paleta de vistas"
        ajuda = "Escolha a peça e clique na vista: ela entra na folha na hora."

        def __init__(self, doc=None, objs=None):
            self.doc = doc or FreeCAD.ActiveDocument
            self._objs_iniciais = list(objs or [])
            super().__init__()

        def montar(self):
            f = self.form
            s0 = f.secao("Peça", "selecao")
            self.pecas = f.caixa(s0, "Peça", _filtro_pecas, minimo=1,
                                 dica="Peça, corpo, parte ou montagem.")
            for o in self._objs_iniciais:
                self.pecas.aceitar(o)
            self._montar_lista_pecas(s0, unica=True)      # buscar e marcar a peça aqui mesmo
            s1 = f.secao("Folha", "folha")
            self.folha = QtWidgets.QComboBox()
            s1.linha("folha", self.folha, "Onde as vistas entram.", "Folha")
            self._encher_folhas()
            s2 = f.secao("Vistas", "posicao")
            grade = QtWidgets.QWidget()
            g = QtWidgets.QGridLayout(grade)
            g.setContentsMargins(0, 0, 0, 0)
            g.setSpacing(4)
            self.botoes = {}
            for i, (k, nome) in enumerate(VISTAS):
                b = QtWidgets.QToolButton()
                b.setText(nome)
                b.setObjectName("vista_" + k)
                try:
                    b.setIcon(QtGui.QIcon(UsinixUtil.icone(ICONES[k])))
                except Exception:
                    pass
                b.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
                b.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
                b.setToolTip("Põe a vista %s na folha (1º diedro)." % nome.lower())
                b.clicked.connect(lambda _=False, k=k: self.por(k))
                g.addWidget(b, i // 2, i % 2)
                self.botoes[k] = b
            s2.linha("posicao", grade, "Um clique põe a vista; as ortogonais ficam alinhadas à frontal.")
            s3 = f.secao("Cotas", "comprimento")
            self.btn_cotas = QtWidgets.QPushButton("Cotas gerais e furação")
            self.btn_cotas.setObjectName("cotas_gerais")
            self.btn_cotas.clicked.connect(self.por_cotas)
            s3.linha("comprimento", self.btn_cotas, "Medidas totais da peça e furos (⌀, quantidade e posição) nas vistas já colocadas.")
            self.status = QtWidgets.QLabel("")
            self.status.setWordWrap(True)
            s3.linha("info", self.status, "")
            self.pecas.mudou.connect(self._atualizar)
            self.folha.currentIndexChanged.connect(self._atualizar)
            self._atualizar()

        def _encher_folhas(self):
            self.folha.clear()
            atual = None
            try:
                mdi = FreeCADGui.getMainWindow().findChild(QtWidgets.QMdiArea).activeSubWindow()
                titulo = mdi.windowTitle() if mdi else ""
            except Exception:
                titulo = ""
            for p in folhas(self.doc):
                self.folha.addItem(p.Label, p.Name)
                if p.Label and p.Label in titulo:
                    atual = p.Name
            self.folha.addItem("Nova folha ABNT (A3)", NOVA)
            if atual:
                self.folha.setCurrentIndex(self.folha.findData(atual))

        def pagina(self, criar=False):
            nome = self.folha.currentData()
            if nome and nome != NOVA:
                return self.doc.getObject(nome)
            if not criar:
                return None
            campos = UsinixFolhas.campos_padrao(self.doc, self.pecas.valores())
            page = UsinixFolhas.nova_folha(self.doc, "A3", UsinixFolhas.NORMA_PADRAO, False, campos, None)
            self._encher_folhas()
            self.folha.setCurrentIndex(self.folha.findData(page.Name))
            return page

        def _atualizar(self, *_):
            objs = self.pecas.valores()
            page = self.pagina()
            ja = vistas_na_folha(page, objs) if page is not None and objs else []
            for k, b in self.botoes.items():
                b.setEnabled(bool(objs))
                b.setChecked(False)
                b.setCheckable(True)
                b.setChecked(k in ja)
            self.btn_cotas.setEnabled(bool(objs) and "Front" in ja)

        def por(self, chave):
            objs = self.pecas.valores()
            if not objs:
                self.status.setText("Escolha a peça primeiro.")
                return None
            self.doc.openTransaction("Vista " + NOMES[chave])
            try:
                page = self.pagina(criar=True)
                v = adicionar_vista(page, objs, chave)
            finally:
                self.doc.commitTransaction()
            self.status.setText("Vista %s na folha %s." % (NOMES[chave].lower(), page.Label))
            self._atualizar()
            _mostrar(page)
            return v

        def por_cotas(self):
            objs = self.pecas.valores()
            page = self.pagina()
            if page is None or not objs:
                return []
            grupo = grupo_da_peca(page, objs)
            vistas = list(grupo.Views) if grupo is not None else []
            if not all(vista_pronta(v) for v in vistas):
                self.status.setText("Calculando as vistas…")
                if not esperar_vistas(vistas, 15.0):
                    self.status.setText("As vistas ainda estão sendo calculadas; tente de novo.")
                    return []
            self.doc.openTransaction("Cotas gerais")
            try:
                c = cotas_gerais(page, objs, furos=True)
            except ValueError as ex:
                self.status.setText(str(ex))
                c = []
            finally:
                self.doc.commitTransaction()
            if c:
                self.status.setText("%d cota(s) gerais na folha %s." % (len(c), page.Label))
            return c

        def pendencia(self):
            return None

        def pronto_texto(self):
            return "Clique nas vistas; elas entram na folha na hora."

        def getStandardButtons(self):
            b = QtWidgets.QDialogButtonBox.Close
            return b.value if hasattr(b, "value") else int(b)

        def executar(self):
            return None

    def _mostrar(page):
        try:
            import UsinixFolhas
            UsinixFolhas.abrir_folha_depois(page)
        except Exception:
            pass

    class CmdPaletaVistas:
        def GetResources(self):
            return {"Pixmap": UsinixUtil.icone("paleta_vistas.svg"),
                    "MenuText": "Paleta de vistas",
                    "ToolTip": "Um clique põe a vista frontal, superior, lateral, inferior, posterior ou "
                               "isométrica da peça na folha, alinhadas no 1º diedro. Também põe as cotas "
                               "gerais."}

        def IsActive(self):
            return FreeCAD.ActiveDocument is not None

        def Activated(self):
            try:
                import TechDraw  # noqa: F401
                import TechDrawGui  # noqa: F401
            except ImportError:
                pass
            sel = [s.Object for s in FreeCADGui.Selection.getSelectionEx()]
            PainelPaletaVistas(FreeCAD.ActiveDocument, [o for o in sel if UsinixUtil.pecas([o])]).mostrar()


if P is not None:
    class PainelFolhasLote(P.PainelTarefa):
        titulo = "Folhas em lote"
        ajuda = ("Escolha a montagem, a estrutura ou as peças: o Usinix faz uma folha ABNT para cada peça "
                 "fabricada, com as vistas, a legenda da peça e as cotas gerais. Peças iguais saem numa folha só.")

        def __init__(self, doc=None, objs=None):
            self.doc = doc or FreeCAD.ActiveDocument
            self._objs_iniciais = list(objs or [])
            self.feitas = []
            super().__init__()

        def montar(self):
            f = self.form
            s0 = f.secao("Peças", "selecao")
            self.pecas = f.caixa(s0, "Montagem, estrutura ou peças", _filtro_pecas, minimo=1,
                                 dica="Uma montagem inteira, uma parte ou várias peças (Ctrl + clique).")
            for o in self._objs_iniciais:
                self.pecas.aceitar(o)
            self.resumo = QtWidgets.QLabel("")
            self.resumo.setWordWrap(True)
            s0.linha("info", self.resumo, "")
            s1 = f.secao("Folhas", "folha")
            self.formato = s1.linha("folha", P.lista(UsinixFolhas.FORMATOS, UsinixFolhas.FREECAD_PARAM().GetString(
                "FolhaFormato", UsinixFolhas.FORMATO_PADRAO)), "A0 a A4.", "Formato")
            self.arranjo = QtWidgets.QComboBox()
            for k, (rot, _p, _i) in UsinixFolhas.ARRANJOS.items():
                self.arranjo.addItem(rot, k)
            i = self.arranjo.findData(UsinixFolhas.FREECAD_PARAM().GetString("FolhaArranjo",
                                                                            UsinixFolhas.ARRANJO_PADRAO))
            self.arranjo.setCurrentIndex(max(i, 0))
            s1.linha("posicao", self.arranjo, "Quais vistas entram em cada folha (1º diedro).", "Vistas")
            self.prefixo = s1.linha("quantidade", QtWidgets.QLineEdit(""), "Número do desenho de cada folha: "
                                    "prefixo-01, prefixo-02… Vazio: o código da peça (Propriedades da peça).",
                                    "Prefixo do nº")
            self.cotas = s1.linha("comprimento", P.marcar("Cotas gerais e furação em cada folha", True), "")
            self.pdf = s1.linha("folha", P.marcar("Salvar o PDF de cada folha na pasta do projeto", False), "")
            self.pecas.mudou.connect(self._resumir)
            self._resumir()

        def _resumir(self, *_a):
            try:
                lista = pecas_do_lote(self.pecas.valores())
            except Exception:
                lista = []
            if not lista:
                self.resumo.setText("")
                return
            txt = ", ".join("%s%s" % (o.Label, " (%d×)" % q if q > 1 else "") for o, q in lista[:8])
            if len(lista) > 8:
                txt += "…"
            self.resumo.setText("%d folha(s): %s" % (len(lista), txt))

        def pendencia(self):
            if not self.pecas.valores():
                return "Selecione a montagem, a estrutura ou as peças."
            if not pecas_do_lote(self.pecas.valores()):
                return "Nenhuma peça fabricada na seleção (compradas e de referência ficam de fora)."
            return None

        def pronto_texto(self):
            return "OK cria %d folha(s)." % len(pecas_do_lote(self.pecas.valores()))

        def executar(self):
            import os
            formato = self.formato.currentText()
            UsinixFolhas.FREECAD_PARAM().SetString("FolhaFormato", formato)
            UsinixFolhas.FREECAD_PARAM().SetString("FolhaArranjo", self.arranjo.currentData())
            pasta = None
            if self.pdf.isChecked():
                base = os.path.dirname(self.doc.FileName) if self.doc.FileName else os.path.expanduser("~")
                pasta = os.path.join(base, "Folhas")
            self.feitas = folhas_em_lote(self.doc, self.pecas.valores(), formato,
                                         UsinixFolhas.FREECAD_PARAM().GetString("FolhaNorma",
                                                                               UsinixFolhas.NORMA_PADRAO),
                                         self.arranjo.currentData(), self.prefixo.text().strip(),
                                         self.cotas.isChecked(), pasta, formato == "A4")
            if self.feitas:
                _mostrar(self.feitas[0][0])
            FreeCAD.Console.PrintMessage("Usinix: %d folha(s) criadas%s.\n" % (
                len(self.feitas), (" e salvas em PDF em " + pasta) if pasta else ""))
            return [p for p, _o, _q in self.feitas]

    class CmdFolhasLote:
        def GetResources(self):
            return {"Pixmap": UsinixUtil.icone("folha_abnt.svg"), "MenuText": "Folhas em lote",
                    "ToolTip": "Uma folha ABNT por peça da montagem ou da estrutura, com as vistas, a legenda "
                               "da peça e as cotas gerais (e o PDF de cada uma, se quiser)."}

        def IsActive(self):
            return FreeCAD.ActiveDocument is not None

        def Activated(self):
            try:
                import TechDraw  # noqa: F401
                import TechDrawGui  # noqa: F401
            except ImportError:
                pass
            sel = [s.Object for s in FreeCADGui.Selection.getSelectionEx()]
            PainelFolhasLote(FreeCAD.ActiveDocument, [o for o in sel if UsinixUtil.pecas([o])]).mostrar()

    class CmdCotasCorte:
        def GetResources(self):
            return {"Pixmap": UsinixUtil.icone("cotas.svg"), "MenuText": "Cotas do corte",
                    "ToolTip": "Na vista em corte selecionada (ou na única da folha): largura e altura do corte "
                               "e o diâmetro de cada furo cortado."}

        def IsActive(self):
            return FreeCAD.ActiveDocument is not None and bool(folhas(FreeCAD.ActiveDocument))

        def Activated(self):
            sel = [s.Object for s in FreeCADGui.Selection.getSelectionEx()]
            cortes = [o for o in sel if e_corte(o)]
            page = None
            if cortes:
                page = cortes[0].findParentPage() if hasattr(cortes[0], "findParentPage") else None
            if page is None:
                page = _folha_ou_aviso()
                if page is None:
                    return None
            if not cortes:
                cortes = [v for v in page.Views if e_corte(v)]
            if not cortes:
                r = QtWidgets.QMessageBox.question(
                    FreeCADGui.getMainWindow(), "Cotas do corte",
                    "Esta folha ainda não tem vista em corte.\n\nSelecione a vista e clique em Corte "
                    "(aba Desenho) para criar uma. Criar o corte agora?")
                if r == QtWidgets.QMessageBox.Yes:
                    try:
                        FreeCADGui.runCommand("TechDraw_SectionView", 0)
                    except Exception:
                        pass
                return None
            doc = page.Document
            doc.openTransaction("Cotas do corte")
            try:
                c = cotas_do_corte(page, cortes[0])
            except ValueError as ex:
                doc.abortTransaction()
                QtWidgets.QMessageBox.information(FreeCADGui.getMainWindow(), "Cotas do corte", str(ex))
                return None
            doc.commitTransaction()
            return c

    def _folha_ou_aviso():
        page = folha_ativa()
        if page is None:
            fs = folhas(FreeCAD.ActiveDocument)
            if len(fs) == 1:
                page = fs[0]
        if page is None:
            QtWidgets.QMessageBox.information(FreeCADGui.getMainWindow(), "Desenho",
                                              "Abra a folha que quer usar (clique na aba dela, embaixo da tela).")
        return page

    def _avisar_arquivo(titulo, caminho):
        import os
        mb = QtWidgets.QMessageBox(FreeCADGui.getMainWindow())
        mb.setWindowTitle(titulo)
        mb.setText("%s salvo em:\n%s" % (titulo.split()[-1], caminho))
        abrir = mb.addButton("Abrir a pasta", QtWidgets.QMessageBox.ActionRole)
        ok = mb.addButton("OK", QtWidgets.QMessageBox.AcceptRole)
        # com dois botões e nenhum de cancelar, o Qt ignora o X e o Esc: a janela só saía pelo OK
        mb.setEscapeButton(ok)
        mb.setDefaultButton(ok)
        mb.setWindowModality(QtCore.Qt.NonModal)     # só informa: não prende o programa
        mb.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        mb.buttonClicked.connect(lambda b: b is abrir and QtGui.QDesktopServices.openUrl(
            QtCore.QUrl.fromLocalFile(os.path.dirname(caminho))))
        mb.show()
        return mb

    class CmdAbrirFolha:
        def GetResources(self):
            return {"Pixmap": UsinixUtil.icone("folha_abnt.svg"), "MenuText": "Abrir folha",
                    "ToolTip": "Abre uma das folhas de desenho do projeto."}

        def IsActive(self):
            return bool(folhas(FreeCAD.ActiveDocument))

        def Activated(self):
            fs = folhas(FreeCAD.ActiveDocument)
            if len(fs) == 1:
                _mostrar(fs[0])
                return
            m = QtWidgets.QMenu(FreeCADGui.getMainWindow())
            for p in fs:
                a = m.addAction(p.Label)
                a.triggered.connect(lambda _=False, p=p: _mostrar(p))
            m.popup(QtGui.QCursor.pos())
            self._menu = m

    class CmdCotasGerais:
        def GetResources(self):
            return {"Pixmap": UsinixUtil.icone("cotas.svg"), "MenuText": "Cotas gerais",
                    "ToolTip": "Põe o comprimento, a altura e a profundidade totais da peça e a furação (⌀, "
                               "quantidade e posição dos furos) nas vistas da folha aberta."}

        def IsActive(self):
            return FreeCAD.ActiveDocument is not None and bool(folhas(FreeCAD.ActiveDocument))

        def Activated(self):
            page = _folha_ou_aviso()
            if page is None:
                return None
            pecas = pecas_da_folha(page)
            grupos = [v for v in page.Views if v.isDerivedFrom("TechDraw::DrawProjGroup")]
            if not grupos:
                # o erro já traz o conserto: abrir a paleta com a peça escolhida
                r = QtWidgets.QMessageBox.question(
                    FreeCADGui.getMainWindow(), "Cotas gerais",
                    "As cotas gerais vão na vista frontal, e esta folha ainda não tem uma.\n\n"
                    "Abrir a Paleta de vistas para pôr a frontal?")
                if r == QtWidgets.QMessageBox.Yes:
                    PainelPaletaVistas(FreeCAD.ActiveDocument, pecas).mostrar()
                return None
            grupo = grupos[0]
            sel = [s.Object for s in FreeCADGui.Selection.getSelectionEx()]
            for g in grupos:
                if any(o is g or o in list(g.Views) for o in sel):
                    grupo = g
            alvo = _fontes(grupo.Source)
            vistas = list(grupo.Views)
            esperar_vistas(vistas, 15.0)
            doc = page.Document
            doc.openTransaction("Cotas gerais")
            try:
                c = cotas_gerais(page, alvo, furos=True)
            except ValueError as ex:
                doc.abortTransaction()
                QtWidgets.QMessageBox.information(FreeCADGui.getMainWindow(), "Cotas gerais", str(ex))
                return None
            doc.commitTransaction()
            return c

    class CmdSalvarPDF:
        def GetResources(self):
            return {"Pixmap": UsinixUtil.icone("salvar_pdf.svg"), "MenuText": "Salvar PDF",
                    "ToolTip": "Salva a folha aberta em PDF na pasta do projeto, com o número do desenho no "
                               "nome do arquivo."}

        def IsActive(self):
            return FreeCAD.ActiveDocument is not None and bool(folhas(FreeCAD.ActiveDocument))

        def Activated(self):
            page = _folha_ou_aviso()
            if page is None:
                return None
            caminho, _f = QtWidgets.QFileDialog.getSaveFileName(
                FreeCADGui.getMainWindow(), "Salvar PDF", nome_do_arquivo(page, "pdf"), "PDF (*.pdf)")
            if not caminho:
                return None
            salvar_pdf(page, caminho)
            return _avisar_arquivo("Salvar PDF", caminho)

    class CmdExportarDXF:
        def GetResources(self):
            return {"Pixmap": UsinixUtil.icone("exportar_dxf.svg"), "MenuText": "Exportar DXF/DWG",
                    "ToolTip": "Salva a folha aberta em DXF (para CAD 2D, corte a laser e plasma) ou em DWG "
                               "(pelo ODA File Converter, instalado à parte)."}

        def IsActive(self):
            return FreeCAD.ActiveDocument is not None and bool(folhas(FreeCAD.ActiveDocument))

        def Activated(self):
            page = _folha_ou_aviso()
            if page is None:
                return None
            caminho, filtro = QtWidgets.QFileDialog.getSaveFileName(
                FreeCADGui.getMainWindow(), "Exportar DXF/DWG", nome_do_arquivo(page, "dxf"),
                "DXF (*.dxf);;DWG (*.dwg)")
            if not caminho:
                return None
            return exportar_com_formato(page, caminho, filtro)


def exportar_com_formato(page, caminho, filtro=""):
    """Grava a folha em DXF ou DWG pela extensão (ou pelo filtro escolhido, se o nome veio sem
    extensão). Sem o ODA, explica o que falta e oferece o DXF."""
    import os
    import UsinixDWG
    ext = os.path.splitext(caminho)[1].lower()
    if ext not in (".dxf", ".dwg"):
        ext = ".dwg" if "dwg" in (filtro or "").lower() else ".dxf"
        caminho += ext
    if ext == ".dxf":
        exportar_dxf(page, caminho)
        return _avisar_arquivo("Exportar DXF", caminho)
    if UsinixDWG.localizar_oda() is None:
        escolha = UsinixDWG.aviso_sem_conversor()
        if escolha == "dxf":
            caminho = os.path.splitext(caminho)[0] + ".dxf"
            exportar_dxf(page, caminho)
            return _avisar_arquivo("Exportar DXF", caminho)
        if escolha != "localizado":
            return None
    try:
        UsinixDWG.exportar_folha_dwg(page, caminho)
    except Exception as exc:
        QtWidgets.QMessageBox.warning(FreeCADGui.getMainWindow(), "Exportar DWG",
                                      "Não foi possível gerar o DWG: %s" % exc)
        return None
    return _avisar_arquivo("Exportar DWG", caminho)


def registrar_comandos():
    if FreeCADGui is not None and P is not None:
        FreeCADGui.addCommand("Usinix_PaletaVistas", CmdPaletaVistas())
        FreeCADGui.addCommand("Usinix_AbrirFolha", CmdAbrirFolha())
        FreeCADGui.addCommand("Usinix_CotasGerais", CmdCotasGerais())
        FreeCADGui.addCommand("Usinix_SalvarPDF", CmdSalvarPDF())
        FreeCADGui.addCommand("Usinix_ExportarDXF", CmdExportarDXF())
        FreeCADGui.addCommand("Usinix_FolhasLote", CmdFolhasLote())
        FreeCADGui.addCommand("Usinix_CotasCorte", CmdCotasCorte())


def _janela_da_folha(page):
    try:
        import FreeCADGui
        from PySide import QtWidgets
        mdi = FreeCADGui.getMainWindow().findChild(QtWidgets.QMdiArea)
        for w in mdi.subWindowList():
            t = w.windowTitle().replace("[*]", "").strip()
            if t == page.Label or t.endswith(" : " + page.Label):
                return w
    except Exception:
        pass
    return None


def grupo_na_folha(page, fontes, projecoes=("Front", "Right"), x=None, y=None, escala=None,
                   tipo_projecao="First angle"):
    """Grupo de vistas numa folha que já existe (outra peça na mesma prancha). Criado com a janela da folha
    aberta, o grupo nascia no canto da folha, só como caixas cinza, e só aparecia certo ao fechar e reabrir a
    página: aqui a janela é fechada antes e reaberta depois."""
    import FreeCAD
    doc = page.Document
    janela = _janela_da_folha(page)
    if janela is not None:
        janela.close()
    g = doc.addObject("TechDraw::DrawProjGroup", "Vistas")
    g.Label = "Vistas"
    page.addView(g)
    g.Source = list(fontes)
    g.ProjectionType = tipo_projecao
    if escala:
        g.ScaleType = "Custom"
        g.Scale = float(escala)
    else:
        g.ScaleType = "Page"
    for pr in projecoes:
        g.addProjection(pr)
    if x is not None:
        g.X = float(x)
    if y is not None:
        g.Y = float(y)
    doc.recompute()
    esperar_vistas(list(g.Views), 30.0)
    if janela is not None and FreeCAD.GuiUp:
        try:
            page.ViewObject.doubleClicked()
        except Exception:
            pass
    return g
