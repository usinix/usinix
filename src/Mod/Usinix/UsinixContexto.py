# SPDX-License-Identifier: LGPL-2.1-or-later
# Usinix - menu de contexto pela seleção (botão direito na vista 3D e na árvore).
"""Menu de contexto que muda conforme o que está selecionado.

Face plana: "Esboço nesta face", "Extrudar", "Cavidade". Arestas: "Arredondar", "Chanfro".
Esboço: "Extrudar", "Cavidade", "Revolução", "Editar esboço". Operação: "Cotas da operação".
Sempre que houver peça: "Medir" e "Propriedades de massa".

Os itens do Usinix chamam os comandos do FreeCAD (Peça / PartDesign); a bancada é carregada na
hora se ainda não estiver. É feito com o "manipulador de bancada" do FreeCAD, então vale em
qualquer bancada.
"""

import FreeCAD
import FreeCADGui

import UsinixUtil

# comando Usinix -> (comando do FreeCAD, bancada que o registra, rótulo, dica, ícone)
ACOES = {
    "Usinix_CtxEsbocoNaFace": ("PartDesign_NewSketch", "PartDesignWorkbench", "Esboço nesta face",
                              "Cria um esboço apoiado na face selecionada", "Sketcher_NewSketch"),
    "Usinix_CtxExtrudar": ("PartDesign_Pad", "PartDesignWorkbench", "Extrudar",
                          "Extrusão a partir do esboço ou da face selecionada", "PartDesign_Pad"),
    "Usinix_CtxCavidade": ("PartDesign_Pocket", "PartDesignWorkbench", "Cavidade",
                          "Remove material a partir do esboço ou da face selecionada", "PartDesign_Pocket"),
    "Usinix_CtxRevolucao": ("PartDesign_Revolution", "PartDesignWorkbench", "Revolução",
                           "Gira o esboço selecionado em torno de um eixo", "PartDesign_Revolution"),
    "Usinix_CtxFuro": ("PartDesign_Hole", "PartDesignWorkbench", "Furo",
                      "Furo a partir dos círculos do esboço selecionado", "PartDesign_Hole"),
    "Usinix_CtxArredondar": ("PartDesign_Fillet", "PartDesignWorkbench", "Arredondar",
                            "Arredonda as arestas selecionadas", "PartDesign_Fillet"),
    "Usinix_CtxChanfro": ("PartDesign_Chamfer", "PartDesignWorkbench", "Chanfro",
                         "Chanfra as arestas selecionadas", "PartDesign_Chamfer"),
    "Usinix_CtxCasca": ("PartDesign_Thickness", "PartDesignWorkbench", "Casca",
                       "Esvazia a peça tirando as faces selecionadas", "PartDesign_Thickness"),
    "Usinix_CtxEditarEsboco": ("Sketcher_EditSketch", "SketcherWorkbench", "Editar esboço",
                              "Abre o esboço selecionado para edição", "Sketcher_EditSketch"),
    "Usinix_CtxMedir": ("Usinix_Medir", None, "Medir", "Mede a seleção", "umf-measurement"),
}

ORDEM_VISTA_ANCORA = "Std_ViewFitAll"
ORDEM_ARVORE_ANCORA = "Std_Placement"


def _garantir_comando(cmd, bancada):
    """Carrega a bancada que registra `cmd`, se preciso, sem trocar a bancada ativa."""
    if cmd in FreeCADGui.listCommands():
        return True
    if not bancada:
        return False
    try:
        atual = FreeCADGui.activeWorkbench()
        FreeCADGui.activateWorkbench(bancada)
        if atual is not None:
            FreeCADGui.activateWorkbench(atual.name())
    except Exception:
        return False
    return cmd in FreeCADGui.listCommands()


class CmdAcao:
    def __init__(self, nome):
        self.nome = nome
        self.cmd, self.bancada, self.rotulo, self.dica, self.icone = ACOES[nome]

    def GetResources(self):
        return {"Pixmap": self.icone, "MenuText": self.rotulo, "ToolTip": self.dica}

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        import UsinixArredondar
        if UsinixArredondar.desviar_para_juncao(self.cmd):
            return
        if not _garantir_comando(self.cmd, self.bancada):
            FreeCAD.Console.PrintWarning("Usinix: comando %s indisponível\n" % self.cmd)
            return
        FreeCADGui.runCommand(self.cmd, 0)


# ============================================================ análise da seleção
def _tipo_sub(sub):
    nome = sub.split(".")[-1]
    for t in ("Face", "Edge", "Vertex"):
        if nome.startswith(t):
            return t
    return ""


def _face_plana(obj, sub):
    try:
        f = obj.getSubObject(sub)
        return f is not None and f.ShapeType == "Face" and "Plane" in f.Surface.__class__.__name__
    except Exception:
        return False


def _em_corpo(obj):
    try:
        if obj.TypeId == "PartDesign::Body":
            return True
        pai = obj.getParentGeoFeatureGroup()
        return pai is not None and pai.TypeId == "PartDesign::Body"
    except Exception:
        return False


# o que cada tipo de objeto do Usinix mostra no botão direito (só os comandos que ele usa)
POR_TIPO = {
    "folha": ["Usinix_EditarLegenda", "Usinix_CotasGerais", "Usinix_Baloes", "Separator", "Usinix_SalvarPDF",
              "Usinix_ExportarDXF"],
    "barra": ["Usinix_TrabalhosBarra", "Usinix_CorteEstrutura", "Usinix_PecaNaFace", "Usinix_TrocarPerfil", "Usinix_Cantos", "Separator", "Usinix_ListaDeCorte",
              "Usinix_FolhasBarras"],
    "estrutura": ["Usinix_EditarEstrutura", "Usinix_TrabalhosBarra", "Usinix_CorteEstrutura", "Usinix_Cantos", "Separator",
                  "Usinix_ListaDeCorte", "Usinix_FolhasBarras", "Usinix_ExportarExcel"],
    "parafusos": ["Usinix_TrabalhosBarra", "Usinix_ListaMateriais"],
    "chapa": ["Usinix_FolhaChapa", "Usinix_ChapaDXF", "Usinix_DXFLote"],
    "vaso": ["Usinix_MemoriaVaso", "Usinix_MemorialNR13", "Usinix_DesenhoVaso"],
    "protecao": ["Usinix_RelatorioProtecao", "Usinix_ListaMateriais"],
    "tubulacao": ["Usinix_IsometricoTubulacao", "Usinix_ListaMateriais"],
    "anotacao": ["Usinix_EditarAnotacao"],
    "montagem": ["Usinix_ListaMateriais", "Usinix_ExportarExcel", "Usinix_DXFLote", "Usinix_FolhasLote"],
}


def _comandos():
    try:
        return set(FreeCADGui.listCommands())
    except Exception:
        return set()


def tipo_do_objeto(o):
    """folha, barra, estrutura, parafusos, chapa, vaso, protecao, tubulacao, montagem ou None."""
    try:
        props = o.PropertiesList
        if o.isDerivedFrom("TechDraw::DrawPage"):
            return "folha"
        if o.TypeId == "TechDraw::DrawViewAnnotation":
            return "anotacao"
        if "Indice" in props and "Estrutura" in props and "ComprimentoCorte" in props:
            return "barra"
        if "Esqueleto" in props and "Uniao" in props:
            return "estrutura"
        if "ItensParafusos" in props:
            return "parafusos"
        if "PressaoProjeto" in props:
            return "vaso"
        if "ProtecaoNR12" in props:
            return "protecao"
        try:
            import UsinixTubulacao
            if UsinixTubulacao.e_tubulacao(o):
                return "tubulacao"
        except Exception:
            pass
        if o.TypeId in ("Assembly::AssemblyObject", "App::Part"):
            return "montagem"
        if "thickness" in props or "Espessura" in props and "Denominacao" in props:
            return "chapa"
    except Exception:
        return None
    return None


def itens_para(selecao):
    """Comandos a oferecer para a seleção [(obj, [subnomes])]. Lista vazia = nada a acrescentar."""
    if not selecao:
        return []
    itens = []
    objs = [o for o, _ in selecao]
    subs = [(o, s) for o, ss in selecao for s in ss]
    tipos = {_tipo_sub(s) for _o, s in subs}
    so_esbocos = all(o.TypeId == "Sketcher::SketchObject" for o in objs)
    tem_peca = UsinixUtil.tem_peca(objs)

    if len(objs) == 1 and not subs and objs[0].isDerivedFrom("TechDraw::DrawPage"):
        return list(POR_TIPO["folha"])
    tipo = tipo_do_objeto(objs[0]) if len(objs) == 1 else None
    if tipo is None and len(objs) > 1 and all(tipo_do_objeto(o) == "barra" for o in objs):
        tipo = "barra"
    if tipo in POR_TIPO and not (subs and tipo in ("chapa", "montagem")):
        itens = [c for c in POR_TIPO[tipo] if c in _comandos()]
        if itens and tem_peca:
            itens += ["Separator", "Usinix_CtxMedir", "Usinix_Massa", "Usinix_Propriedades"]
        if itens:
            return itens
    if so_esbocos and len(objs) == 1 and not subs:
        # "Editar esboço" já vem do próprio esboço, no topo do menu (não repete aqui)
        itens += ["Usinix_CtxExtrudar", "Usinix_CtxCavidade", "Usinix_CtxRevolucao", "Usinix_CtxFuro"]
    elif so_esbocos and not subs:
        itens += ["Usinix_CtxExtrudar", "Usinix_CtxCavidade"]
    elif tipos == {"Face"}:
        planas = all(_face_plana(o, s) for o, s in subs)
        corpo = all(_em_corpo(o) for o, _ in subs)
        if planas and len(subs) == 1:
            itens.append("Usinix_CtxEsbocoNaFace")
        if planas and corpo:
            itens += ["Usinix_CtxExtrudar", "Usinix_CtxCavidade"]
        if corpo:
            itens += ["Usinix_CtxArredondar", "Usinix_CtxChanfro", "Usinix_CtxCasca", "Usinix_Cotas"]
    elif tipos == {"Edge"}:
        if all(_em_corpo(o) for o, _ in subs):
            itens += ["Usinix_CtxArredondar", "Usinix_CtxChanfro"]
    elif not subs and len(objs) == 1 and objs[0].isDerivedFrom("PartDesign::Feature") and \
            objs[0].TypeId != "PartDesign::Body":
        itens.append("Usinix_Cotas")

    if subs or tem_peca:
        if itens:
            itens.append("Separator")
        itens.append("Usinix_CtxMedir")
    if tem_peca:
        itens.append("Usinix_Massa")
        itens.append("Usinix_Propriedades")
    return itens


def _selecao_atual():
    res = []
    for s in FreeCADGui.Selection.getSelectionEx():
        res.append((s.Object, list(s.SubElementNames)))
    return res


class Manipulador:
    """Acrescenta os itens do Usinix no começo do menu de contexto."""

    def modifyContextMenu(self, recipient):
        try:
            if not FreeCAD.ParamGet(UsinixUtil.PARAM_PATH).GetBool("MenuContexto", True):
                return []
            gd = FreeCADGui.ActiveDocument
            if gd is not None and gd.getInEdit() is not None:
                return []  # dentro do esboço/edição, o menu é o do próprio editor
            itens = itens_para(_selecao_atual())
            if not itens:
                return []
            ancora = ORDEM_VISTA_ANCORA if recipient == "View" else ORDEM_ARVORE_ANCORA
            ops = [{"insert": c, "menuItem": ancora} for c in itens]
            ops.append({"insert": "Separator", "menuItem": ancora})
            return ops
        except Exception as exc:
            FreeCAD.Console.PrintLog("Usinix menu de contexto: %s\n" % exc)
            return []


# ---------------------------------------------------------------- menu enxuto da árvore
# Botão direito na árvore: o FreeCAD põe ~45 itens (o menu passava da altura de uma tela de notebook e quebrava em
# duas colunas). Ficam à vista o que é do objeto (Editar…, comandos do Usinix) e o dia a dia; o resto vai para
# "Mais opções".
A_VISTA = ("Std_ToggleVisibility", "Std_SetAppearance", "Std_Copy", "Std_Paste", "Std_Delete")
SO_PROGRAMACAO = ("Std_SendToPythonConsole", "Std_Expressions")
TEXTOS = {"Ocular seleção": "Ocultar seleção", "Search Objects": "Procurar objetos",
          "Mostrar Itens Ocultos em árvore": "Mostrar itens ocultos na árvore",
          "Alternar Visibilidade em Árvore": "Ocultar na árvore", "Fechar Documento": "Fechar documento",
          "Configurações da Árvore": "Configurações da árvore"}
ROTULO_MAIS = "Mais opções"


def enxuto():
    return FreeCAD.ParamGet(UsinixUtil.PARAM_PATH).GetBool("MenuContextoEnxuto", True)


def _programando():
    return not FreeCAD.ParamGet(UsinixUtil.PARAM_PATH).GetBool("ModoDistribuicao", True)


def _acoes_da_arvore():
    """QActions próprias das árvores (Renomear, Recalcular, Mostrar ocultos…): filhas do Gui::TreeWidget."""
    from PySide import QtGui, QtWidgets
    mw = FreeCADGui.getMainWindow()
    saida = {}
    for t in mw.findChildren(QtWidgets.QTreeWidget) if mw else []:
        if t.metaObject().className() == "Gui::TreeWidget":
            for a in t.findChildren(QtGui.QAction):
                saida[id(a)] = a
    return saida


def menu_da_arvore(menu):
    """True se o menu é o do botão direito na árvore (tem Propriedades e ações da própria árvore)."""
    if menu.property("usinix_mais") or menu.property("usinix_enxuto"):
        return False
    acoes = menu.actions()
    if not any(a.objectName() in ("Std_Properties", "Std_Expressions") for a in acoes):
        return False
    da_arvore = _acoes_da_arvore()
    return any(id(a) in da_arvore for a in acoes)


def enxugar(menu):
    """Reorganiza o menu da árvore: do objeto e dia a dia à vista, o resto em "Mais opções"."""
    from PySide import QtWidgets
    menu.setProperty("usinix_enxuto", True)
    acoes = menu.actions()
    da_arvore = _acoes_da_arvore()
    for a in acoes:
        t = a.text().replace("&", "")
        if t in TEXTOS:
            a.setText(TEXTOS[t])
        if a.menu() is not None:
            for b in a.menu().actions():
                tb = b.text().replace("&", "")
                if tb in TEXTOS:
                    b.setText(TEXTOS[tb])
    # topo: ações do próprio objeto (Editar esboço, Corpo ativo…) vêm antes do primeiro separador
    topo = []
    for a in acoes:
        if a.isSeparator():
            break
        if not a.objectName() or a.objectName().startswith("Usinix_"):
            topo.append(a)
    usinix = [a for a in acoes if a.objectName().startswith("Usinix_") and a not in topo]
    renomear = [a for a in acoes if id(a) in da_arvore and a.text().replace("&", "") == "Renomear"]
    fechar = [a for a in acoes if id(a) in da_arvore and a.text().replace("&", "") in ("Fechar documento",)]
    dia = []
    for nome in A_VISTA:
        for a in acoes:
            if a.objectName() == nome and a.isVisible() and (a.isEnabled() or nome != "Std_Paste"):
                dia.append(a)
    ficam = topo + usinix + renomear + fechar + dia
    resto = [a for a in acoes if a not in ficam and not a.isSeparator() and a.isVisible()
             and (_programando() or a.objectName() not in SO_PROGRAMACAO)
             and (a.isEnabled() or a.objectName() not in ("Std_Cut", "Std_Paste"))]
    if not any(a.objectName() == "Std_Placement" for a in acoes):
        a = _posicionamento()
        if a is not None:
            resto.append(a)
    for a in acoes:
        menu.removeAction(a)
    grupos = [topo, usinix, renomear + fechar + dia]
    for g in grupos:
        if not g:
            continue
        if menu.actions():
            menu.addSeparator()
        for a in g:
            menu.addAction(a)
    if resto:
        mais = QtWidgets.QMenu(ROTULO_MAIS, menu)
        mais.setProperty("usinix_mais", True)
        anterior_sep = True
        ultimo_grupo = None
        for a in resto:
            grupo = _grupo_de(a, acoes)
            if ultimo_grupo is not None and grupo != ultimo_grupo and not anterior_sep:
                mais.addSeparator()
            mais.addAction(a)
            anterior_sep = False
            ultimo_grupo = grupo
        if menu.actions():
            menu.addSeparator()
        menu.addMenu(mais)
    return menu


def _posicionamento():
    """FreeCAD 26.3 só põe "Posicionamento" no menu quando o Placement é editável: esboço e recurso presos a um
    plano ficavam sem ele (o Usinix abre o deslocamento da fixação). Devolve a ação, se cabe na seleção."""
    try:
        sel = FreeCADGui.Selection.getSelection()
        if len(sel) != 1 or "Placement" not in sel[0].PropertiesList:
            return None
        acoes = FreeCADGui.Command.get("Std_Placement").getAction()
        return acoes[0] if acoes else None
    except Exception:
        return None


def _grupo_de(a, acoes):
    """Índice do bloco (entre separadores) em que a ação estava no menu original."""
    g = 0
    for b in acoes:
        if b.isSeparator():
            g += 1
        elif b is a:
            return g
    return g


def _criar_filtro():
    from PySide import QtCore, QtWidgets

    class Filtro(QtCore.QObject):
        def eventFilter(self, obj, ev):
            try:
                if ev.type() == QtCore.QEvent.Polish and isinstance(obj, QtWidgets.QMenu) and enxuto() and \
                        menu_da_arvore(obj):
                    enxugar(obj)
            except Exception as exc:
                FreeCAD.Console.PrintLog("Usinix menu enxuto: %s\n" % exc)
            return False
    return Filtro()


_estado = {"manip": None, "filtro": None}


def instalar_menu_enxuto():
    from PySide import QtWidgets
    app = QtWidgets.QApplication.instance()
    if app is not None and _estado["filtro"] is None:
        _estado["filtro"] = _criar_filtro()
        app.installEventFilter(_estado["filtro"])
    return _estado["filtro"]


def registrar_comandos():
    for nome in ACOES:
        FreeCADGui.addCommand(nome, CmdAcao(nome))


def install():
    if _estado["manip"] is None:
        _estado["manip"] = Manipulador()
        FreeCADGui.addWorkbenchManipulator(_estado["manip"])
    try:
        instalar_menu_enxuto()
    except Exception as exc:
        FreeCAD.Console.PrintLog("Usinix menu enxuto: %s\n" % exc)


def uninstall():
    if _estado["manip"] is not None:
        FreeCADGui.removeWorkbenchManipulator(_estado["manip"])
        _estado["manip"] = None
