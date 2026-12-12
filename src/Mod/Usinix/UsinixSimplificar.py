# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Simplificar para análise: cópia da peça sem arredondamentos, chanfros e furos pequenos.

Para a malha da simulação (e para exportar uma peça mais leve), detalhes pequenos só pesam: viram milhares de
elementos minúsculos sem mudar o resultado onde importa. Aqui o Usinix acha esses detalhes pela geometria
(cada tipo com o seu limite de tamanho), tira com o "defeaturing" do OpenCASCADE numa CÓPIA — a peça original
não muda — e lista o que não conseguiu tirar. A ordem é arredondamentos → chanfros → furos: um chanfro que
encontra um arredondamento só sai depois que o arredondamento saiu.
"""

import math

import FreeCAD

PARAM = "User parameter:BaseApp/Preferences/Mod/Usinix/Simplificar"
PADRAO = {"arredondamentos": 5.0, "chanfros": 5.0, "furos": 10.0}
ROTULOS = {"arredondamentos": ("arredondamento", "arredondamentos"), "chanfros": ("chanfro", "chanfros"),
           "furos": ("furo", "furos")}
_TOL = 1e-6


# ------------------------------------------------------------------ geometria
def _tipo(f):
    return type(f.Surface).__name__


def _angulo(f):
    try:
        u0, u1, _v0, _v1 = f.ParameterRange
        return u1 - u0
    except Exception:
        return 2 * math.pi


def _fechada(f):
    return abs(_angulo(f) - 2 * math.pi) < 1e-6


def _concava(f):
    """Cilindro/cone com a normal apontando para o eixo (parede de furo)."""
    try:
        s = f.Surface
        u0, u1, v0, v1 = f.ParameterRange
        u, v = (u0 + u1) / 2.0, (v0 + v1) / 2.0
        p, n = f.valueAt(u, v), f.normalAt(u, v)
        ax = FreeCAD.Vector(s.Axis)
        d = p - FreeCAD.Vector(s.Center if hasattr(s, "Center") else s.Apex)
        d = d - ax * d.dot(ax)
        return n.dot(d) < 0
    except Exception:
        return False


def _vizinhas(sh, i):
    """Índices (0…) das faces que dividem aresta com a face i."""
    f = sh.Faces[i]
    out = set()
    for e in f.Edges:
        try:
            for g in sh.ancestorsOfType(e, type(f)):
                for j, h in enumerate(sh.Faces):
                    if j != i and h.isSame(g):
                        out.add(j)
        except Exception:
            continue
    return out


def _componentes(sh, idx):
    """Agrupa faces que se tocam (uma cadeia de arredondamento sai junta)."""
    resto, grupos = set(idx), []
    viz = {i: _vizinhas(sh, i) & set(idx) for i in idx}
    while resto:
        pilha, g = [resto.pop()], set()
        while pilha:
            i = pilha.pop()
            g.add(i)
            for j in viz[i]:
                if j in resto:
                    resto.discard(j)
                    pilha.append(j)
        grupos.append(sorted(g))
    return grupos


def arredondamentos(sh, raio_max):
    """Faces de arredondamento: cilindro parcial, toro ou esfera parcial com raio até raio_max (e os cones
    pequenos que nascem onde um arredondamento encontra um chanfro)."""
    out = []
    for i, f in enumerate(sh.Faces):
        t, s = _tipo(f), f.Surface
        if t == "Cylinder" and not _fechada(f) and s.Radius <= raio_max + _TOL:
            out.append(i)
        elif t == "Toroid" and s.MinorRadius <= raio_max + _TOL:
            out.append(i)
        elif t == "Sphere" and s.Radius <= raio_max + _TOL and f.Area < 4 * math.pi * s.Radius ** 2 * 0.99:
            out.append(i)
    base = set(out)
    for i, f in enumerate(sh.Faces):
        if i in base or _tipo(f) != "Cone" or _fechada(f):
            continue
        if _vizinhas(sh, i) & base and f.Area <= (raio_max * 4) ** 2:
            out.append(i)
    return sorted(out)


def _largura(f):
    retas = [e for e in f.Edges if type(e.Curve).__name__ in ("Line", "LineSegment")]
    if not retas:
        return None
    return f.Area / max(e.Length for e in retas)


def chanfros(sh, largura_max):
    """Faces planas estreitas (4 arestas) entre duas faces com ângulo de chanfro (15° a 75° com cada uma)."""
    out = []
    for i, f in enumerate(sh.Faces):
        if _tipo(f) != "Plane" or len(f.Edges) != 4:
            continue
        w = _largura(f)
        if w is None or w > largura_max + _TOL:
            continue
        retas = sorted([e for e in f.Edges if type(e.Curve).__name__ in ("Line", "LineSegment")],
                       key=lambda e: -e.Length)[:2]
        if len(retas) < 2:
            continue
        n0 = f.normalAt(0, 0)
        ok = True
        for e in retas:
            outras = [g for g in sh.ancestorsOfType(e, type(f)) if not g.isSame(f)]
            if len(outras) != 1:
                ok = False
                break
            g = outras[0]
            try:
                u, v = g.Surface.parameter(e.CenterOfMass)
                ng = g.normalAt(u, v)
            except Exception:
                ok = False
                break
            a = math.degrees(n0.getAngle(ng))
            if not 15.0 <= a <= 75.0:
                ok = False
                break
        if ok:
            out.append(i)
    return out


def _mesmo_eixo(a, b):
    ax, bx = FreeCAD.Vector(a.Axis), FreeCAD.Vector(b.Axis)
    if ax.cross(bx).Length > 1e-6:
        return False
    ca = FreeCAD.Vector(a.Center if hasattr(a, "Center") else a.Apex)
    cb = FreeCAD.Vector(b.Center if hasattr(b, "Center") else b.Apex)
    d = cb - ca
    return (d - ax * d.dot(ax)).Length < 1e-6


def furos(sh, diametro_max):
    """Grupos de faces de cada furo: parede cilíndrica (inteira, 360°) com diâmetro até diametro_max, mais o
    escareado/fundo cônico e o fundo plano que encostam nela no mesmo eixo."""
    cil = [i for i, f in enumerate(sh.Faces)
           if _tipo(f) == "Cylinder" and 2 * f.Surface.Radius <= diametro_max + _TOL and _concava(f)]
    grupos, usados = [], set()
    for i in cil:
        if i in usados:
            continue
        s = sh.Faces[i].Surface
        g = [j for j in cil if j not in usados and abs(sh.Faces[j].Surface.Radius - s.Radius) < 1e-6
             and _mesmo_eixo(s, sh.Faces[j].Surface)]
        if sum(_angulo(sh.Faces[j]) for j in g) < 2 * math.pi - 1e-3:
            continue                         # parede parcial: é arredondamento côncavo, não furo
        usados.update(g)
        extra = set()
        for j in g:
            for k in _vizinhas(sh, j):
                fk = sh.Faces[k]
                t = _tipo(fk)
                if t == "Cone" and _concava(fk) and _mesmo_eixo(s, fk.Surface):
                    extra.add(k)
                elif t == "Plane" and len(fk.Wires) == 1 and all(type(e.Curve).__name__ == "Circle"
                                                                 for e in fk.Edges):
                    extra.add(k)            # fundo plano de furo cego
        grupos.append(sorted(set(g) | extra))
    return grupos


def encontrar(sh, limites):
    """Quantos de cada tipo a peça tem (para o painel mostrar antes de criar)."""
    out = {}
    if limites.get("arredondamentos"):
        out["arredondamentos"] = len(_componentes(sh, arredondamentos(sh, limites["arredondamentos"])))
    if limites.get("chanfros"):
        out["chanfros"] = len(chanfros(sh, limites["chanfros"]))
    if limites.get("furos"):
        out["furos"] = len(furos(sh, limites["furos"]))
    return out


# ------------------------------------------------------------------ tirar
def _tentar(sh, idx):
    faces = [sh.Faces[i] for i in idx]
    try:
        r = sh.defeaturing(faces)
    except Exception:
        return None
    try:
        if r.isNull() or not r.isValid() or len(r.Solids) != len(sh.Solids):
            return None
        if len(r.Faces) >= len(sh.Faces) and abs(r.Volume - sh.Volume) < 1e-9:
            return None                      # o OpenCASCADE devolveu a mesma peça: não tirou
        a, b = sh.BoundBox, r.BoundBox
        folga = 1e-4 * max(a.DiagonalLength, 1.0)
        if (b.XMin < a.XMin - folga or b.YMin < a.YMin - folga or b.ZMin < a.ZMin - folga or
                b.XMax > a.XMax + folga or b.YMax > a.YMax + folga or b.ZMax > a.ZMax + folga):
            return None                      # tirar um detalhe nunca faz a peça crescer para fora
    except Exception:
        return None
    return r


def _onde(sh, idx):
    c = FreeCAD.Vector()
    for i in idx:
        c += sh.Faces[i].CenterOfMass
    c = c * (1.0 / len(idx))
    return "perto de (%s; %s; %s) mm" % tuple(("%.1f" % v).replace(".", ",") for v in (c.x, c.y, c.z))


def simplificar(sh, limites):
    """Peça simplificada e o relatório {"tirados": {tipo: n}, "ficaram": [texto]}."""
    tirados, ficaram = {}, []
    for tipo in ("arredondamentos", "chanfros", "furos"):
        lim = limites.get(tipo)
        if not lim:
            continue
        if tipo == "arredondamentos":
            grupos = _componentes(sh, arredondamentos(sh, lim))
        elif tipo == "chanfros":
            grupos = [[i] for i in chanfros(sh, lim)]
        else:
            grupos = furos(sh, lim)
        if not grupos:
            continue
        r = _tentar(sh, sorted({i for g in grupos for i in g}))
        if r is not None:
            sh = r
            tirados[tipo] = len(grupos)
            continue
        # todos juntos não saiu: um por vez (os índices mudam a cada tirada, então acha de novo pelo centro)
        alvos = [(g, [sh.Faces[i].CenterOfMass for i in g]) for g in grupos]
        n = 0
        for g, centros in alvos:
            idx = []
            for c in centros:
                for j, f in enumerate(sh.Faces):
                    if (f.CenterOfMass - c).Length < 1e-6:
                        idx.append(j)
                        break
            if len(idx) != len(centros):
                continue
            r = _tentar(sh, idx)
            if r is None:
                ficaram.append("%s %s" % (ROTULOS[tipo][0], _onde(sh, idx)))
            else:
                sh = r
                n += 1
        if n:
            tirados[tipo] = n
    return sh, {"tirados": tirados, "ficaram": ficaram}


def resumo(rel):
    partes = []
    for tipo in ("arredondamentos", "chanfros", "furos"):
        n = rel["tirados"].get(tipo, 0)
        if n:
            partes.append("%d %s" % (n, ROTULOS[tipo][0 if n == 1 else 1]))
    txt = ("Tirados: " + ", ".join(partes) + ".") if partes else "Nada foi tirado."
    if rel["ficaram"]:
        txt += " Não saíram (%d): %s." % (len(rel["ficaram"]), "; ".join(rel["ficaram"][:8]) +
                                         ("…" if len(rel["ficaram"]) > 8 else ""))
    return txt


def criar(obj, limites):
    """Cria no documento a cópia simplificada de obj (a original não muda e fica oculta)."""
    sh = obj.Shape.copy()
    novo_sh, rel = simplificar(sh, limites)
    doc = obj.Document
    doc.openTransaction("Simplificar para análise")
    try:
        f = doc.addObject("Part::Feature", "Simplificada")
        f.Shape = novo_sh
        f.Label = "%s (simplificada)" % obj.Label
        f.addProperty("App::PropertyLink", "Original", "Usinix", "Peça de onde esta cópia simplificada saiu")
        f.Original = obj
        f.addProperty("App::PropertyStringList", "Simplificacao", "Usinix", "O que foi tirado e o que ficou")
        f.Simplificacao = [resumo(rel)]
        doc.recompute()
        try:
            obj.ViewObject.Visibility = False
            f.ViewObject.Visibility = True
            for p in ("ShapeAppearance", "ShapeColor", "LineColor"):
                if hasattr(obj.ViewObject, p) and hasattr(f.ViewObject, p):
                    setattr(f.ViewObject, p, getattr(obj.ViewObject, p))
        except Exception:
            pass
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction()
        raise
    return f, rel


def limites_salvos():
    p = FreeCAD.ParamGet(PARAM)
    out = {}
    for k, v in PADRAO.items():
        lig = p.GetBool(k + "_ligado", True)
        out[k] = p.GetFloat(k, v) if lig else 0.0
    return out


# ------------------------------------------------------------------ interface
if FreeCAD.GuiUp:
    import FreeCADGui
    from PySide import QtCore, QtWidgets

    def _peca_escolhida():
        for o in FreeCADGui.Selection.getSelection():
            sh = getattr(o, "Shape", None)
            if sh is not None and not sh.isNull() and sh.Solids:
                return o
        return None

    class Dialogo(QtWidgets.QDialog):
        def __init__(self, obj, parent=None):
            super().__init__(parent or FreeCADGui.getMainWindow())
            import UsinixUI as UI
            self.setWindowTitle("Simplificar para análise")
            self.obj = obj
            self.resultado = None
            self.setObjectName("UsinixUI")
            self.setStyleSheet(UI.qss())
            lay = QtWidgets.QVBoxLayout(self)
            intro = QtWidgets.QLabel("Cria uma cópia de «%s» sem os detalhes pequenos, para a malha da simulação "
                                     "ficar mais leve. A peça original não muda." % obj.Label)
            intro.setWordWrap(True)
            lay.addWidget(intro)
            c = UI.Cartao("O que tirar", "acabamento")
            p = FreeCAD.ParamGet(PARAM)
            self.campos = {}
            for k, rot, unid in (("arredondamentos", "Arredondamentos com raio até", "mm"),
                                 ("chanfros", "Chanfros com largura até", "mm"),
                                 ("furos", "Furos com diâmetro até", "mm")):
                ch = QtWidgets.QCheckBox(rot)
                ch.setChecked(p.GetBool(k + "_ligado", True))
                num = UI.CampoNumero(p.GetFloat(k, PADRAO[k]), unid, minimo=0.0)
                ch.toggled.connect(lambda _on: self.contar())
                num.valueChanged.connect(lambda _v: self.contar())
                c.grade.addWidget(ch, c._n, 0)
                c.grade.addWidget(num, c._n, 1, QtCore.Qt.AlignRight)
                c._n += 1
                self.campos[k] = (ch, num)
            c.corpo.setVisible(True)
            lay.addWidget(c)
            self.lb = QtWidgets.QLabel()
            self.lb.setWordWrap(True)
            self.lb.setObjectName("UsinixSub")
            lay.addWidget(self.lb)
            bts = QtWidgets.QDialogButtonBox()
            self.bt_criar = bts.addButton("Criar cópia simplificada", QtWidgets.QDialogButtonBox.AcceptRole)
            self.bt_criar.setObjectName("UsinixPrimario")
            self.bt_fechar = bts.addButton("Cancelar", QtWidgets.QDialogButtonBox.RejectRole)
            self.bt_criar.clicked.connect(self.criar)
            self.bt_fechar.clicked.connect(self.reject)
            lay.addWidget(bts)
            self.setMinimumWidth(380)
            self.contar()

        def limites(self):
            return {k: (num.value() if ch.isChecked() else 0.0) for k, (ch, num) in self.campos.items()}

        def contar(self):
            try:
                n = encontrar(self.obj.Shape, self.limites())
            except Exception as ex:
                self.lb.setText("Não deu para analisar a peça: %s" % ex)
                return {}
            partes = ["%d %s" % (v, ROTULOS[k][0 if v == 1 else 1]) for k, v in n.items()]
            self.lb.setText("Encontrados: " + (", ".join(partes) if partes else "nada") + ".")
            self.bt_criar.setEnabled(any(n.values()))
            return n

        def criar(self):
            p = FreeCAD.ParamGet(PARAM)
            for k, (ch, num) in self.campos.items():
                p.SetBool(k + "_ligado", ch.isChecked())
                p.SetFloat(k, num.value())
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
            try:
                f, rel = criar(self.obj, self.limites())
            except Exception as ex:
                self.lb.setText("Não deu para simplificar: %s" % ex)
                return None
            finally:
                QtWidgets.QApplication.restoreOverrideCursor()
            self.resultado = f
            self.lb.setText("Cópia «%s» criada. %s" % (f.Label, resumo(rel)))
            self.bt_criar.setVisible(False)
            self.bt_fechar.setText("Fechar")
            FreeCADGui.Selection.clearSelection()
            FreeCADGui.Selection.addSelection(f)
            return f

    class CmdSimplificar:
        def GetResources(self):
            import UsinixUtil
            return {"Pixmap": UsinixUtil.icone("simplificar.svg"), "MenuText": "Simplificar para análise",
                    "ToolTip": "Cópia da peça escolhida sem arredondamentos, chanfros e furos pequenos (cada tipo "
                               "com seu limite), para a malha da simulação ficar mais leve. A original não muda."}

        def IsActive(self):
            return _peca_escolhida() is not None

        def Activated(self):
            o = _peca_escolhida()
            if o is not None:
                Dialogo(o).show()

    def registrar_comandos():
        if "Usinix_Simplificar" not in FreeCADGui.listCommands():
            FreeCADGui.addCommand("Usinix_Simplificar", CmdSimplificar())
