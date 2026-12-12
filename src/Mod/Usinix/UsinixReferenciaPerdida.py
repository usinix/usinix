# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Referência perdida: uma operação usava uma face, aresta ou vértice que sumiu depois de uma mudança.

Quando uma operação anterior muda (um furo some, um esboço perde um círculo…), uma operação seguinte que
usava uma aresta ou face daquele trecho fica apontando para algo que não existe mais. O FreeCAD marca a
referência com "?" (ex.: "?Edge11") e a operação dá erro ("Invalid edge link"), sem dizer qual era nem onde.

Aqui o Usinix:
- guarda, a cada recálculo que deu certo, a geometria de cada face/aresta/vértice que as operações usam
  (tipo, centro, tamanho e a própria forma) — só na memória, nada vai para o arquivo;
- quando uma referência aparece perdida, mostra um cartão: o que usava o quê, desenha em vermelho onde ela
  estava e em verde a mais parecida que existe agora, e deixa usar a sugerida ou escolher outra na vista.
"""

import re

import FreeCAD

PARAM = "User parameter:BaseApp/Preferences/Mod/Usinix"
TIPOS_LINK = ("App::PropertyLinkSub", "App::PropertyLinkSubList", "App::PropertyLinkSubGlobal",
              "App::PropertyLinkSubListGlobal", "App::PropertyLinkSubHidden", "App::PropertyLinkSubListHidden",
              "App::PropertyLinkSubChild", "App::PropertyLinkSubListChild")
NOMES = {"Edge": "aresta", "Face": "face", "Vertex": "vértice"}
_RE = re.compile(r"^(Edge|Face|Vertex)(\d+)$")

_memoria = {}          # (doc, obj, prop, ligado, sub) -> assinatura
_ignoradas = set()     # mesmas chaves: "Agora não"


def ligado():
    return FreeCAD.ParamGet(PARAM).GetBool("ReferenciaPerdida", True)


# ------------------------------------------------------------------ leitura das referências
def _subs(v):
    if isinstance(v, str):
        return [v]
    return [s for s in (v or ()) if isinstance(s, str)]


def referencias(obj):
    """(propriedade, objeto ligado, sub) de cada face/aresta/vértice que obj usa."""
    out = []
    for prop in getattr(obj, "PropertiesList", []):
        try:
            if obj.getTypeIdOfProperty(prop) not in TIPOS_LINK:
                continue
            v = getattr(obj, prop)
        except Exception:
            continue
        if not v:
            continue
        pares = [v] if (isinstance(v, tuple) and len(v) == 2 and not isinstance(v[0], tuple)) else list(v)
        for par in pares:
            try:
                ligado_a, subs = par[0], par[1]
            except Exception:
                continue
            if ligado_a is None:
                continue
            for s in _subs(subs):
                nome = s.split(".")[-1]
                if _RE.match(nome.lstrip("?")):
                    out.append((prop, ligado_a, nome))
    return out


def perdidas(obj):
    """Referências marcadas como perdidas pelo FreeCAD ("?Edge11"): (prop, ligado, "Edge11")."""
    return [(p, o, s[1:]) for p, o, s in referencias(obj) if s.startswith("?")]


def _chave(obj, prop, ligado_a, sub):
    return (obj.Document.Name, obj.Name, prop, ligado_a.Name, sub)


def _tamanho(el):
    for a in ("Length", "Area"):
        try:
            v = float(getattr(el, a))
            if v > 0:
                return v
        except Exception:
            pass
    return 0.0


def _geo(el):
    for a in ("Curve", "Surface"):
        try:
            return type(getattr(el, a)).__name__
        except Exception:
            pass
    return "Vertex"


def _centro(el):
    try:
        return FreeCAD.Vector(el.CenterOfMass)
    except Exception:
        try:
            return FreeCAD.Vector(el.Point)
        except Exception:
            return el.BoundBox.Center


def assinatura(el, sub):
    return {"tipo": _RE.match(sub).group(1), "geo": _geo(el), "centro": _centro(el),
            "tamanho": _tamanho(el), "forma": el.copy()}


def guardar(obj):
    """Recálculo que deu certo: anota a geometria de cada referência de obj."""
    try:
        if not obj.isValid():
            return
    except Exception:
        return
    for prop, o, sub in referencias(obj):
        if sub.startswith("?"):
            continue
        sh = getattr(o, "Shape", None)
        if sh is None or sh.isNull():
            continue
        try:
            el = sh.getElement(sub)
        except Exception:
            continue
        _memoria[_chave(obj, prop, o, sub)] = assinatura(el, sub)


def lembranca(obj, prop, ligado_a, sub):
    return _memoria.get(_chave(obj, prop, ligado_a, sub))


# ------------------------------------------------------------------ sugestão e troca
def _elementos(sh, tipo):
    return {"Edge": sh.Edges, "Face": sh.Faces, "Vertex": sh.Vertexes}[tipo]


def sugestoes(ligado_a, assin, n=3):
    """Elementos de mesmo tipo que existem agora, do mais parecido para o menos: [(nome, nota)].
    Nota 0 = mesmo lugar, mesmo tipo de curva/superfície e mesmo tamanho."""
    sh = getattr(ligado_a, "Shape", None)
    if sh is None or sh.isNull() or assin is None:
        return []
    diag = max(sh.BoundBox.DiagonalLength, 1e-9)
    out = []
    for i, el in enumerate(_elementos(sh, assin["tipo"]), 1):
        t = _tamanho(el)
        t0 = assin["tamanho"]
        nota = (_centro(el) - assin["centro"]).Length / diag
        nota += abs(t - t0) / max(t, t0, 1e-9) if (t or t0) else 0.0
        nota += 0.0 if _geo(el) == assin["geo"] else 1.0
        out.append(("%s%d" % (assin["tipo"], i), nota))
    out.sort(key=lambda x: x[1])
    return out[:n]


def elemento_da_selecao(ligado_a, tipo, forma):
    """Nome do elemento de ligado_a que é a forma escolhida na vista (a vista mostra o corpo pela ponta;
    compara pela geometria)."""
    sh = getattr(ligado_a, "Shape", None)
    if sh is None or forma is None:
        return None
    c = _centro(forma)
    for i, el in enumerate(_elementos(sh, tipo), 1):
        try:
            if (_centro(el) - c).Length < 1e-6 and abs(_tamanho(el) - _tamanho(forma)) < 1e-6:
                return "%s%d" % (tipo, i)
        except Exception:
            continue
    return None


def trocar(obj, prop, ligado_a, antigo, novo):
    """Troca a referência perdida (antigo, sem o "?") por novo e recalcula, num passo do Desfazer."""
    v = getattr(obj, prop)

    def troca_subs(subs):
        if isinstance(subs, str):
            return novo if subs.split(".")[-1].lstrip("?") == antigo else subs
        return type(subs)(novo if s.split(".")[-1].lstrip("?") == antigo else s for s in subs)

    if isinstance(v, tuple) and len(v) == 2 and not isinstance(v[0], tuple):
        novo_v = (v[0], list(troca_subs(v[1])) if not isinstance(v[1], str) else troca_subs(v[1]))
    else:
        novo_v = [(o, troca_subs(s)) if o is ligado_a else (o, s) for o, s in v]
    doc = obj.Document
    doc.openTransaction("Trocar referência perdida")
    try:
        setattr(obj, prop, novo_v)
        doc.recompute()
    finally:
        doc.commitTransaction()
    return obj.isValid()


def pendentes(doc):
    """Referências perdidas do documento que o Usinix sabe onde estavam (e que não foram dispensadas)."""
    out = []
    for obj in doc.Objects:
        for prop, o, sub in perdidas(obj):
            k = _chave(obj, prop, o, sub)
            if k in _memoria and k not in _ignoradas:
                out.append((obj, prop, o, sub))
    return out


def descrever(obj, prop, ligado_a, sub):
    m = _RE.match(sub)
    nome = "%s %s" % (NOMES[m.group(1)], m.group(2))
    return ("«{}» usava a {} de «{}», que não existe mais depois da última mudança. Em vermelho, onde ela "
            "estava; em verde, a mais parecida que existe agora.".format(obj.Label, nome, ligado_a.Label)
            if m.group(1) != "Vertex" else
            "«{}» usava o {} de «{}», que não existe mais depois da última mudança. Em vermelho, onde ele "
            "estava; em verde, o mais parecido que existe agora.".format(obj.Label, nome, ligado_a.Label))


def nome_legivel(sub):
    m = _RE.match(sub)
    return "%s %s" % (NOMES[m.group(1)], m.group(2)) if m else sub


# ------------------------------------------------------------------ interface
if FreeCAD.GuiUp:
    import FreeCADGui
    from PySide import QtCore, QtWidgets

    try:
        import shiboken6 as shiboken
    except ImportError:  # pragma: no cover
        import shiboken2 as shiboken

    _ESTADO = {"cartao": None, "obs": None}

    def _global(ligado_a):
        try:
            g = ligado_a.getParentGeoFeatureGroup()
            return g.getGlobalPlacement() if g is not None else FreeCAD.Placement()
        except Exception:
            return FreeCAD.Placement()

    def _polilinhas(forma, pl):
        out = []
        arestas = forma.Edges if forma.Edges else []
        for e in arestas:
            try:
                pts = e.discretize(Deflection=0.05) if e.Length > 0 else []
            except Exception:
                pts = [e.Vertexes[0].Point, e.Vertexes[-1].Point]
            if len(pts) > 1:
                out.append([pl.multVec(p) for p in pts])
        return out

    class Destaque:
        """Onde estava (vermelho, grosso) e a sugestão (verde), por cima de tudo, em Coin."""

        def __init__(self, vista):
            from pivy import coin
            self.vista = vista
            self.raiz = coin.SoSeparator()
            pick = coin.SoPickStyle()
            pick.style = coin.SoPickStyle.UNPICKABLE
            self.raiz.addChild(pick)
            self.camadas = {}
            for k, rgb, larg in (("antes", (0.85, 0.15, 0.1), 5.0), ("sugestao", (0.1, 0.65, 0.3), 4.0)):
                sep = coin.SoSeparator()
                cor = coin.SoBaseColor()
                cor.rgb = rgb
                est = coin.SoDrawStyle()
                est.lineWidth = larg
                est.pointSize = larg + 4
                co = coin.SoCoordinate3()
                ls = coin.SoLineSet()
                ls.numVertices.setValue(0)
                ps = coin.SoPointSet()
                ps.numPoints.setValue(0)
                for x in (est, cor, co, ls):
                    sep.addChild(x)
                sep2 = coin.SoSeparator()
                co2 = coin.SoCoordinate3()
                for x in (est, cor, co2, ps):
                    sep2.addChild(x)
                self.raiz.addChild(sep)
                self.raiz.addChild(sep2)
                self.camadas[k] = (co, ls, co2, ps)
            vista.getSceneGraph().addChild(self.raiz)

        def mostrar(self, k, forma, pl):
            co, ls, co2, ps = self.camadas[k]
            pls = _polilinhas(forma, pl) if forma is not None else []
            pts = [p for x in pls for p in x]
            co.point.setNum(0)
            if pts:
                co.point.setValues(0, len(pts), [(p.x, p.y, p.z) for p in pts])
                ls.numVertices.setValues(0, len(pls), [len(x) for x in pls])
            ls.numVertices.setNum(len(pls))
            vs = [] if forma is None or forma.Edges else [pl.multVec(v.Point) for v in forma.Vertexes]
            co2.point.setNum(0)
            if vs:
                co2.point.setValues(0, len(vs), [(p.x, p.y, p.z) for p in vs])
            ps.numPoints.setValue(len(vs))

        def remover(self):
            try:
                self.vista.getSceneGraph().removeChild(self.raiz)
            except Exception:
                pass

    class Cartao(QtWidgets.QFrame):
        """Cartão flutuante no canto da vista: uma referência perdida por vez."""

        def __init__(self, doc):
            mw = FreeCADGui.getMainWindow()
            super().__init__(mw, QtCore.Qt.Tool | QtCore.Qt.FramelessWindowHint)
            import UsinixUI as UI
            self.setObjectName("UsinixUI")
            self.setAttribute(QtCore.Qt.WA_ShowWithoutActivating, True)
            self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
            self.setStyleSheet(UI.qss() + UI.tema("#UsinixUI { background: palette(window); border: 1px solid "
                                                  "#C9D2DC; border-radius: 8px; }"))
            self.doc = doc
            self.atual = None
            self.escolhendo = False
            self.destaque = None
            lay = QtWidgets.QVBoxLayout(self)
            lay.setContentsMargins(14, 12, 14, 12)
            lay.setSpacing(8)
            self.titulo = QtWidgets.QLabel("Referência perdida")
            self.titulo.setObjectName("UsinixCartaoTitulo")
            lay.addWidget(self.titulo)
            self.texto = QtWidgets.QLabel()
            self.texto.setWordWrap(True)
            lay.addWidget(self.texto)
            self.bt_sugestao = QtWidgets.QPushButton()
            self.bt_sugestao.setObjectName("UsinixPrimario")
            self.bt_sugestao.clicked.connect(self.usar_sugestao)
            self.bt_escolher = QtWidgets.QPushButton("Escolher outra na vista")
            self.bt_escolher.clicked.connect(self.escolher)
            self.bt_depois = QtWidgets.QPushButton("Agora não")
            self.bt_depois.clicked.connect(self.agora_nao)
            for b in (self.bt_sugestao, self.bt_escolher, self.bt_depois):
                lay.addWidget(b)
            self.setFixedWidth(330)

        # ---- conteúdo
        def proxima(self):
            pend = pendentes(self.doc)
            if not pend:
                self.fechar()
                return False
            self.atual = pend[0]
            obj, prop, o, sub = self.atual
            assin = lembranca(obj, prop, o, sub)
            sug = sugestoes(o, assin)
            self.sugerida = sug[0][0] if sug else None
            self.titulo.setText("Referência perdida" + (" (1 de %d)" % len(pend) if len(pend) > 1 else ""))
            self.texto.setText(descrever(obj, prop, o, sub))
            self.escolhendo = False
            self.bt_escolher.setText("Escolher outra na vista")
            if self.sugerida:
                self.bt_sugestao.setText("Usar a %s (a mais parecida)" % nome_legivel(self.sugerida)
                                         if not self.sugerida.startswith("Vertex") else
                                         "Usar o %s (o mais parecido)" % nome_legivel(self.sugerida))
            self.bt_sugestao.setVisible(bool(self.sugerida))
            self._desenhar(o, assin)
            self._posicionar()
            self.show()
            return True

        def _desenhar(self, o, assin):
            try:
                gd = FreeCADGui.getDocument(self.doc.Name)
                vista = gd.activeView() if gd else None
                if vista is None or not hasattr(vista, "getSceneGraph"):
                    return
                if self.destaque is None:
                    self.destaque = Destaque(vista)
                pl = _global(o)
                self.destaque.mostrar("antes", assin["forma"], pl)
                el = o.Shape.getElement(self.sugerida) if self.sugerida else None
                self.destaque.mostrar("sugestao", el, pl)
            except Exception as ex:
                FreeCAD.Console.PrintLog("Usinix: destaque da referência perdida: %s\n" % ex)

        def _posicionar(self):
            mw = FreeCADGui.getMainWindow()
            m = self.layout().contentsMargins()
            larg = self.width() - m.left() - m.right()
            for lb in (self.titulo, self.texto):     # texto com quebra numa janela de largura fixa: altura certa
                lb.setFixedHeight(lb.heightForWidth(larg))
            try:
                area = mw.centralWidget()
                g = area.mapToGlobal(area.rect().topRight())
                self.adjustSize()
                self.move(g.x() - self.width() - 16, g.y() + 150)   # abaixo do cubo de navegação
            except Exception:
                pass

        # ---- ações
        def usar_sugestao(self):
            if self.atual is None or not self.sugerida:
                return False
            obj, prop, o, sub = self.atual
            ok = trocar(obj, prop, o, sub, self.sugerida)
            QtCore.QTimer.singleShot(0, self.proxima)
            return ok

        def escolher(self):
            if not self.escolhendo:
                self.escolhendo = True
                FreeCADGui.Selection.clearSelection()
                self.bt_escolher.setText("Usar a seleção")
                self.texto.setText(self.texto.text().split(" Em vermelho")[0] +
                                   " Clique na vista no elemento que deve ficar no lugar e depois em "
                                   "\"Usar a seleção\".")
                self._posicionar()
                return None
            return self.usar_selecao()

        def usar_selecao(self):
            if self.atual is None:
                return False
            obj, prop, o, sub = self.atual
            tipo = _RE.match(sub).group(1)
            novo = None
            for s in FreeCADGui.Selection.getSelectionEx("", 0):
                for nome, forma in zip(s.SubElementNames, s.SubObjects):
                    folha = nome.split(".")[-1]
                    if not folha.startswith(tipo):
                        continue
                    if s.Object is o and _RE.match(folha):
                        novo = folha
                    else:
                        novo = elemento_da_selecao(o, tipo, forma)
                    if novo:
                        break
                if novo:
                    break
            if not novo:
                self.texto.setText("Escolha na vista uma %s de «%s» e clique em \"Usar a seleção\"."
                                   % (NOMES[tipo], o.Label) if tipo != "Vertex" else
                                   "Escolha na vista um vértice de «%s» e clique em \"Usar a seleção\"." % o.Label)
                self._posicionar()
                return False
            FreeCADGui.Selection.clearSelection()
            ok = trocar(obj, prop, o, sub, novo)
            QtCore.QTimer.singleShot(0, self.proxima)
            return ok

        def agora_nao(self):
            if self.atual is not None:
                obj, prop, o, sub = self.atual
                _ignoradas.add(_chave(obj, prop, o, sub))
            self.proxima()

        def fechar(self):
            if self.destaque is not None:
                self.destaque.remover()
                self.destaque = None
            self.atual = None
            self.hide()
            if _ESTADO.get("cartao") is self:
                _ESTADO["cartao"] = None
            self.deleteLater()

    def cartao():
        c = _ESTADO.get("cartao")
        return c if c is not None and shiboken.isValid(c) else None

    def verificar(doc):
        """Depois de um recálculo: se há referência perdida que se sabe onde estava, mostra o cartão."""
        if not ligado():
            return None
        try:
            if doc is None or doc.Name not in FreeCAD.listDocuments():
                return None
        except Exception:
            return None
        c = cartao()
        if c is not None and c.doc is not doc:
            return c
        if not pendentes(doc):
            if c is not None:
                c.fechar()
            return None
        if c is None:
            c = _ESTADO["cartao"] = Cartao(doc)
        if not c.escolhendo:
            c.proxima()
        return c

    class _Observador:
        def slotRecomputedObject(self, obj):
            try:
                guardar(obj)
            except Exception:
                pass

        def slotRecomputedDocument(self, doc):
            QtCore.QTimer.singleShot(0, lambda d=doc: verificar(d))

        def slotDeletedDocument(self, doc):
            c = cartao()
            if c is not None:
                try:
                    mesmo = c.doc is doc or c.doc.Name == doc.Name
                except Exception:
                    mesmo = True
                if mesmo:
                    c.fechar()
            n = doc.Name
            for k in [k for k in _memoria if k[0] == n]:
                _memoria.pop(k, None)

    def instalar():
        if _ESTADO.get("obs") is None:
            _ESTADO["obs"] = _Observador()
            FreeCAD.addDocumentObserver(_ESTADO["obs"])
