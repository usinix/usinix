# SPDX-License-Identifier: LGPL-2.1-or-later
"""Preferências do Usinix: a janela de Preferências (a mesma do menu Editar › Preferências) com grupos do Usinix
em cartões (Geral, Aparência, Mouse e navegação, Painel e árvore, Esboço, Peça, Desenho, Importar e exportar,
Simulação e Sistema). Os cartões gravam nas mesmas configurações que o FreeCAD usa; as páginas originais dele ficam
escondidas, salvo Sistema › Para quem programa › "Mostrar as preferências avançadas do FreeCAD".

Cada interruptor grava na hora. O que só vale ao reabrir o programa diz isso ao lado.
"""

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui, QtWidgets

import UsinixUI as UI

PARAM_PATH = "User parameter:BaseApp/Preferences/Mod/Usinix"
UNIDADES_PATH = "User parameter:BaseApp/Preferences/Units"
SKETCHER_PATH = "User parameter:BaseApp/Preferences/Mod/Sketcher/General"

# (parâmetro, rótulo, padrão, vale só ao reabrir?)
AO_ABRIR = [("TelaInicial", "Mostrar a tela inicial ao abrir", True, False),
            ("OcultarLateralNoInicio", "Esconder o painel lateral na tela inicial", True, False)]
INTERFACE = [("RibbonContextual", "Faixa só com as ferramentas do momento (as raras no “Mais”)", True, False),
             ("CaixaS", "Tecla S na vista 3D abre a caixa de ferramentas no cursor", True, False),
             ("MenuContextoEnxuto", "Botão direito na árvore enxuto (o resto em “Mais opções”)", True, False)]
# o arranjo dos painéis é uma lista (UsinixPainelLateral.ARRANJOS): um só vale por vez
PAINEL = [("PropriedadesEmCartoes", "Propriedades em cartões", True, True),
          ("AbasCompactas", "Abas só com ícone quando falta espaço", True, False),
          ("PainelDeComando", "Comandos em cartões (no lugar dos formulários do FreeCAD)", True, False)]
ESBOCO = [("RetirarAutomaticasEmConflito", "Retirar relações automáticas que não cabem no desenho", True, False),
          ("RecusarSuperRestricao", "Cota a mais vira cota de referência (o esboço não fica vermelho)", True, False),
          ("ReferenciasAutomaticas", "Referências automáticas ao editar (arestas e faces da peça)", True, False)]
ATUALIZACAO = [("VerificarAtualizacoes", "Procurar versão nova ao abrir (no máximo uma vez por dia)", True, False),
               ("AtualizarBetas", "Incluir versões de teste (beta)", True, False)]


ESQUEMAS_PT = {"Internal": "Padrão (mm, kg, s, graus)", "MKS": "MKS (m, kg, s, graus)",
               "Imperial": "Imperial (pol, lb)", "ImperialDecimal": "Imperial decimal (pol)",
               "Centimeter": "Centímetros (cm, m², m³)", "ImperialBuilding": "Imperial para construção (pés e pol)",
               "MmMin": "Peças pequenas e CNC (mm, mm/min)", "ImperialCivil": "Imperial civil (pés, mph)",
               "FEM": "Simulação (mm, N, s)", "MeterDecimal": "Metros decimais (m, m², m³)"}


def _p():
    return FreeCAD.ParamGet(PARAM_PATH)


class Nota(QtWidgets.QLabel):
    """Texto de várias linhas que não corta: a janela de Preferências não repassa a altura do texto quebrado
    (heightForWidth) para a página, então a altura mínima acompanha a largura."""

    def __init__(self, texto, nome="UsinixSub", parent=None):
        super().__init__(texto, parent)
        self.setWordWrap(True)
        self.setObjectName(nome)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        h = self.heightForWidth(self.width())
        if h > 0 and self.minimumHeight() != h:
            self.setMinimumHeight(h)


def redesenhar_esboco_aberto():
    """Esboço em edição: liga e desliga o espaço virtual, o que refaz os ícones das restrições na hora."""
    try:
        gd = FreeCADGui.ActiveDocument
        vp = gd.getInEdit() if gd else None
        if vp is not None and vp.Object.TypeId == "Sketcher::SketchObject":
            FreeCADGui.runCommand("Sketcher_SwitchVirtualSpace")
            FreeCADGui.runCommand("Sketcher_SwitchVirtualSpace")
    except Exception:
        pass


def _u():
    return FreeCAD.ParamGet(UNIDADES_PATH)


# ---------------------------------------------------------------- grupos da janela de Preferências
# A janela de Preferências é uma só (a do menu Editar › Preferências). Os grupos abaixo são os do Usinix, em
# cartões; as páginas originais do FreeCAD ficam escondidas, salvo "Mostrar as preferências avançadas do FreeCAD"
# (Sistema › Para quem programa). Cada cartão grava na mesma configuração que o FreeCAD usa.
# (nome interno do grupo, nome na lista, ícone, cartões)
GRUPOS = [
    ("UsinixGeral", "Geral", "geral", ("unidades", "salvar", "cadastro", "ao_abrir")),
    ("UsinixAparencia", "Aparência", "aparencia", ("tema", "vista", "qualidade")),
    ("UsinixMouse", "Mouse e navegação", "mouse", ("mouse", "navegacao")),
    ("UsinixPainel", "Painel e árvore", "arvore", ("painel", "interface", "arvore_sel")),
    ("UsinixEsboco", "Esboço", "esboco", ("esboco", "esboco_tela", "esboco_entrar")),
    ("UsinixPeca", "Peça", "solido", ("peca_modelo", "peca_previa")),
    ("UsinixDesenho", "Desenho", "folha", ("desenho", "desenho_folha")),
    ("UsinixArquivos", "Importar e exportar", "importar", ("step", "dxf", "iges")),
    ("UsinixSimulacao", "Simulação", "simulacao", ("simulacao",)),
    ("UsinixSistema", "Sistema", "sistema", ("atualizacao", "avisos", "disco", "programacao")),
]
# compatibilidade: (título, cartões) de cada página
PAGINAS = [(nome, cartoes) for _g, nome, _i, cartoes in GRUPOS]
GRUPO = GRUPOS[0][0]
AVANCADO = "PreferenciasAvancadas"         # Mod/Usinix: mostra as páginas originais do FreeCAD

# ícones novos (mesmo traço dos quadros: 24 × 24, linha 1,8)
UI.ICONES.setdefault("geral", '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 '
                              '2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1"/>')
UI.ICONES.setdefault("mouse", '<path d="M12 3a6 6 0 0 0-6 6v6a6 6 0 0 0 12 0V9a6 6 0 0 0-6-6zM12 7v4"/>')
UI.ICONES.setdefault("importar", '<path d="M4 7h12M12 3l4 4-4 4M20 17H8M12 13l-4 4 4 4"/>')
UI.ICONES.setdefault("simulacao", '<path d="M3 17c3-6 6-6 9 0s6 6 9 0M3 7h18"/>')
UI.ICONES.setdefault("sistema", '<path d="M5 5h14v10H5zM9 19h6M12 15v4"/>')
UI.ICONES.setdefault("salvar", '<path d="M5 3h11l3 3v15H5zM8 3v5h7V3M8 21v-7h8v7"/>')

# Cartões montados a partir de parâmetros (caminho a partir de BaseApp/Preferences). Tipos:
#   ("bool", caminho, chave, padrão, rótulo)            ("ubool", chave, padrão, rótulo)  (parâmetro do Usinix)
#   ("int", caminho, chave, padrão, rótulo, mín, máx, sufixo)
#   ("float", caminho, chave, padrão, rótulo, mín, máx, casas, sufixo)
#   ("lista", caminho, chave, padrão, rótulo, [(valor, texto)], tipo "int"|"uint"|"float"|"str")
#   ("radio", caminho, [(chave, texto)], rótulo)        (uma chave bool ligada entre várias)
#   ("especial", nome)                                  (método _esp_<nome> da página)
CARTOES = {
    "salvar": ("Salvar e recuperar", "salvar", [
        ("bool", "Document", "CreateBackupFiles", True, "Guardar cópias de segurança ao salvar"),
        ("int", "Document", "CountBackupFiles", 1, "Quantas cópias guardar", 1, 20, ""),
        ("bool", "Document", "AutoSaveEnabled", True, "Recuperação automática (se o programa fechar sem salvar)"),
        ("int", "Document", "AutoSaveTimeout", 15, "Intervalo da recuperação automática", 1, 120, " min"),
        ("int", "Document", "MaxUndoSize", 20, "Passos de desfazer", 5, 500, ""),
        ("bool", "Document", "SaveThumbnail", True, "Miniatura da peça no arquivo (aparece na tela inicial)")], None),
    "ao_abrir": ("Ao abrir", "info", [
        ("ubool", "TelaInicial", True, "Mostrar a tela inicial ao abrir"),
        ("ubool", "OcultarLateralNoInicio", True, "Esconder o painel lateral na tela inicial"),
        ("int", "RecentFiles", "RecentFiles", 4, "Arquivos recentes na lista", 1, 30, "")], None),
    "qualidade": ("Qualidade da vista", "olho", [
        ("lista", "View", "AntiAliasing", 4, "Bordas suaves", [(0, "Desligadas"), (3, "Média"), (4, "Alta")], "int"),
        ("especial", "camera"),
        ("bool", "View", "CornerCoordSystem", True, "Eixos X, Y e Z no canto da vista")],
        "Bordas suaves valem nas vistas abertas depois desta."),
    "navegacao": ("Zoom e giro", "mouse", [
        ("bool", "View", "ZoomAtCursor", True, "Aproximar onde está o cursor"),
        ("bool", "View", "InvertZoom", True, "Inverter o sentido da rodinha"),
        ("lista", "View", "RotationMode", 1, "Girar em torno de",
         [(0, "Centro da tela"), (1, "Ponto sob o cursor"), (2, "Centro da peça")], "int"),
        ("bool", "View", "UseSpinningAnimations", False, "A peça continua girando ao soltar o mouse"),
        ("lista", "NaviCube", "CornerNaviCube", 1, "Canto do cubo de navegação",
         [(0, "Superior esquerdo"), (1, "Superior direito"), (2, "Inferior esquerdo"), (3, "Inferior direito")],
         "int")], None),
    "interface": ("Faixa e menus", "lista", [("ubool", k, d, r) for k, r, d, _x in INTERFACE]
                  + [("especial", "barra_vista")], None),
    "arvore_sel": ("Árvore", "arvore", [
        ("bool", "TreeView", "SyncSelection", True, "Abrir a árvore até o item clicado na vista 3D"),
        ("bool", "TreeView", "PreSelection", True, "Destacar na vista 3D o item sob o cursor na árvore"),
        ("lista", "TreeView", "IconSize", 16, "Tamanho dos ícones da árvore",
         [(16, "Normal"), (20, "Médio"), (24, "Grande")], "int")], None),
    "esboco_tela": ("Na tela", "esboco", [
        ("especial", "modo_limpo"),
        ("bool", "Mod/Sketcher", "ShowCursorCoords", True, "Coordenadas ao lado do cursor"),
        ("bool", "Mod/Sketcher/General", "ShowGrid", False, "Mostrar a grade"),
        ("bool", "Mod/Sketcher/General", "GridAuto", True, "Espaçamento da grade automático (pelo zoom)")], None),
    "esboco_entrar": ("Ao entrar e sair", "esboco", [
        ("bool", "Mod/Sketcher/General", "ForceOrtho", False, "Olhar o esboço de frente, sem perspectiva"),
        ("ubool", "EnquadrarAoSairDoEsboco", True, "Enquadrar a peça ao sair do esboço"),
        ("bool", "Mod/Sketcher", "LeaveSketchWithEscape", True, "Tecla Esc sai do esboço"),
        ("bool", "Mod/Sketcher/General", "HideDependent", True, "Esconder o que depende do esboço enquanto edita")],
        None),
    "peca_modelo": ("Modelo", "solido", [
        ("bool", "Mod/PartDesign", "RefineModel", True, "Limpar as arestas que sobram depois de cada operação"),
        ("bool", "Mod/Part/Boolean", "RefineModel", True, "Limpar as arestas depois de unir, cortar ou cruzar sólidos"),
        ("bool", "Mod/PartDesign", "AllowCompoundDefault", True, "Permitir mais de um sólido no mesmo corpo"),
        ("lista", "Mod/Part", "MeshDeviation", 0.5, "Qualidade das curvas na tela",
         [(0.5, "Normal"), (0.2, "Fina"), (0.1, "Muito fina")], "float")],
        "Curvas mais finas deixam os furos redondos na tela, mas pesam em montagens grandes. Vale para as peças "
        "recalculadas depois."),
    "peca_previa": ("Ao editar uma operação", "exibicao_solido", [
        ("bool", "Mod/PartDesign/Preview", "ShowTransparentPreview", True, "Mostrar a pré-visualização transparente"),
        ("bool", "Mod/PartDesign/Preview", "ShowFinal", False, "Mostrar o resultado final em vez da peça de antes"),
        ("bool", "Mod/PartDesign/Preview", "ShowProfilePreview", True, "Destacar o esboço usado")], None),
    "desenho_folha": ("Folha", "folha", [
        ("lista", "Mod/TechDraw/General", "ProjectionAngle", 0, "Diedro das projeções",
         [(0, "1º diedro (ABNT, ISO)"), (1, "3º diedro (ANSI)")], "int"),
        ("bool", "Mod/TechDraw/General", "KeepPagesUpToDate", True, "Atualizar a folha quando a peça muda"),
        ("lista", "Mod", "PDFVersion", 0, "PDF exportado",
         [(0, "PDF 1.4 (mais compatível)"), (1, "PDF/A-1b (para arquivo)"), (2, "PDF 1.6")], "int"),
        ("especial", "folha_padrao")],
        "Estilo de seta, linhas, hachura e cores ficam em cada cota, vista e folha (nas propriedades)."),
    "step": ("STEP", "importar", [
        ("lista", "Mod/Part/STEP", "Scheme", "AP214IS", "Formato ao exportar",
         [("AP214IS", "AP214 (o mais aceito)"), ("AP242DIS", "AP242 (o mais recente)"), ("AP203", "AP203 (antigo)")],
         "str"),
        ("lista", "Mod/Part/STEP", "Unit", 0, "Unidade ao exportar",
         [(0, "Milímetro"), (1, "Metro"), (2, "Polegada")], "int"),
        ("lista", "Mod/Import", "ImportMode", 0, "Ao importar uma montagem",
         [(0, "Tudo num documento só"), (1, "Uma montagem por documento")], "int")], None),
    "dxf": ("DXF e DWG", "importar", [
        ("especial", "dxf_modo"),
        ("float", "Mod/Draft", "dxfScaling", 1.0, "Escala ao importar DXF", 0.001, 1000.0, 3, ""),
        ("bool", "Mod/Draft", "dxfShowDialog", True, "Perguntar como importar a cada arquivo DXF"),
        ("lista", "Mod/Draft", "DWGConversion", 2, "Conversor de DWG",
         [(2, "ODA File Converter (recomendado)"), (0, "Automático (tenta o LibreDWG primeiro)"),
          (1, "LibreDWG (gravação experimental)"), (3, "QCAD pro")], "int"),
        ("especial", "oda_caminho")], None),
    "iges": ("IGES", "importar", [
        ("lista", "Mod/Part/IGES", "Unit", 0, "Unidade ao exportar",
         [(0, "Milímetro"), (1, "Metro"), (2, "Polegada")], "int")], None),
    "simulacao": ("Simulação", "simulacao", [
        ("lista", "Mod/Fem/General", "DefaultSolver", 1, "Calculador padrão", [(0, "Nenhum"), (1, "CalculiX")], "int"),
        ("especial", "processadores"),
        ("radio", "Mod/Fem/General", [("UseTempDirectory", "Pasta temporária (some ao fechar)"),
                                      ("UseBesideDirectory", "Ao lado do arquivo .FCStd"),
                                      ("UseCustomDirectory", "Pasta escolhida (Avançado)")],
         "Arquivos do cálculo"),
        ("bool", "Mod/Fem/General", "KeepResultsOnReRun", False, "Manter os resultados anteriores ao recalcular")],
        "Tipo de análise, incrementos e modos de vibração ficam no próprio Calculador (nas propriedades)."),
    "avisos": ("Avisos", "info", [
        ("bool", "NotificationArea", "NotificationAreaEnabled", True, "Lista de avisos na barra de status"),
        ("bool", "NotificationArea", "NonIntrusiveNotificationsEnabled", True, "Avisos no canto da tela"),
        ("int", "NotificationArea", "NotificationTime", 20, "Tempo do aviso na tela", 3, 120, " s")], None),
    "disco": ("Espaço em disco", "info", [
        ("lista", "CacheDirectory", "Limit", 500, "Limite dos arquivos temporários",
         [(100, "100 MB"), (300, "300 MB"), (500, "500 MB"), (1024, "1 GB"), (2048, "2 GB")], "uint")], None),
}


def _par(caminho):
    return FreeCAD.ParamGet("User parameter:BaseApp/Preferences/" + caminho.strip("/"))


class PaginaUsinix(QtWidgets.QWidget):
    """Cartões do Usinix. Sem argumento monta todos; com cartoes=(…) só os da página."""

    def __init__(self, cartoes=None, titulo="Usinix", parent=None):
        super().__init__(parent)
        self.setObjectName("UsinixUI")
        self.setWindowTitle(titulo)
        self.setStyleSheet(UI.qss())
        self.campos = {}
        col = QtWidgets.QVBoxLayout(self)
        col.setContentsMargins(4, 4, 8, 4)
        col.setSpacing(10)
        self.col = col
        montar = {"tema": self._tema, "vista": self._vista, "mouse": self._mouse, "cadastro": self._cadastro,
                  "painel": self._painel,
                  "esboco": self._esboco,
                  "unidades": self._unidades, "desenho": self._desenho, "atualizacao": self._atualizacao,
                  "programacao": self._programacao}
        if cartoes is None:
            cartoes = [c for _t, cs in PAGINAS for c in cs]
        for c in cartoes:
            if c in montar:
                montar[c]()
            elif c in CARTOES:
                self._cartao(*CARTOES[c])
        col.addStretch(1)
        _estado["janela"] = self

    # a janela de Preferências chama estes dois; os cartões já gravam na hora
    def loadSettings(self):
        pass

    def saveSettings(self):
        pass

    def resizeEvent(self, ev):
        """A janela de Preferências dimensiona a página pela altura sem quebra de linha: com textos quebrados a
        altura mínima acompanha a largura, e a rolagem da janela aparece quando precisa."""
        super().resizeEvent(ev)
        lay = self.layout()
        if lay is not None and lay.hasHeightForWidth():
            h = lay.totalHeightForWidth(self.width())
            if h > 0 and abs(self.minimumHeight() - h) > 2:
                self.setMinimumHeight(h)

    # ---------------------------------------------------------------- cartões por parâmetro
    def _cartao(self, titulo, icone, specs, nota=None):
        c = UI.Cartao(titulo, icone)
        for spec in specs:
            self._linha(c, spec)
        if nota:
            lb = Nota(nota, "UsinixSub")
            c.widget(lb)
        self.col.addWidget(c)
        return c

    @staticmethod
    def _lista(itens, atual):
        cb = QtWidgets.QComboBox()
        cb.setObjectName("UsinixLista")
        cb.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToContents)
        cb.setMinimumWidth(220)
        idx = 0
        for i, (valor, texto) in enumerate(itens):
            cb.addItem(texto)
            if (abs(float(valor) - float(atual)) < 1e-9 if isinstance(valor, (int, float)) and
                    not isinstance(valor, bool) and isinstance(atual, (int, float)) else valor == atual):
                idx = i
        cb.setCurrentIndex(idx)
        return cb

    def _linha(self, c, spec):
        tipo = spec[0]
        if tipo == "especial":
            return getattr(self, "_esp_" + spec[1])(c)
        if tipo == "ubool":
            _t, chave, padrao, rotulo = spec
            sw = UI.Interruptor(_p().GetBool(chave, padrao))
            sw.toggled.connect(lambda on, k=chave: (_p().SetBool(k, bool(on)), self._aplicar(k)))
            c.linha(rotulo, sw)
            self.campos[chave] = sw
            return sw
        if tipo == "radio":
            _t, caminho, opcoes, rotulo = spec
            g = _par(caminho)
            atual = next((i for i, (k, _x) in enumerate(opcoes) if g.GetBool(k, i == 0)), 0)
            cb = self._lista([(i, t) for i, (_k, t) in enumerate(opcoes)], atual)

            def mudar(i, g=g, opcoes=opcoes):
                for j, (k, _x) in enumerate(opcoes):
                    g.SetBool(k, j == i)
            cb.currentIndexChanged.connect(mudar)
            c.linha(rotulo, cb)
            self.campos[caminho + "/" + opcoes[0][0]] = cb
            return cb
        caminho, chave, padrao, rotulo = spec[1:5]
        g = _par(caminho)
        nome = caminho.strip("/") + "/" + chave
        if tipo == "bool":
            sw = UI.Interruptor(g.GetBool(chave, padrao))
            sw.toggled.connect(lambda on, g=g, k=chave: g.SetBool(k, bool(on)))
            c.linha(rotulo, sw)
            self.campos[nome] = sw
            return sw
        if tipo == "int":
            mn, mx, suf = spec[5:8]
            sb = QtWidgets.QSpinBox()
            sb.setObjectName("UsinixNum")
            sb.setButtonSymbols(QtWidgets.QAbstractSpinBox.NoButtons)
            sb.setRange(mn, mx)
            sb.setSuffix(suf)
            sb.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            sb.setMaximumWidth(100)
            sb.setValue(g.GetInt(chave, padrao))
            sb.valueChanged.connect(lambda v, g=g, k=chave: g.SetInt(k, int(v)))
            c.linha(rotulo, sb)
            self.campos[nome] = sb
            return sb
        if tipo == "float":
            mn, mx, casas, suf = spec[5:9]
            sb = QtWidgets.QDoubleSpinBox()
            sb.setObjectName("UsinixNum")
            sb.setButtonSymbols(QtWidgets.QAbstractSpinBox.NoButtons)
            sb.setRange(mn, mx)
            sb.setDecimals(casas)
            sb.setSuffix(suf)
            sb.setLocale(QtCore.QLocale(QtCore.QLocale.Portuguese, QtCore.QLocale.Brazil))
            sb.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            sb.setMaximumWidth(110)
            sb.setValue(g.GetFloat(chave, padrao))
            sb.valueChanged.connect(lambda v, g=g, k=chave: g.SetFloat(k, float(v)))
            c.linha(rotulo, sb)
            self.campos[nome] = sb
            return sb
        if tipo == "lista":
            itens, fmt = spec[5:7]
            ler = {"int": g.GetInt, "uint": g.GetUnsigned, "float": g.GetFloat, "str": g.GetString}[fmt]
            gravar = {"int": g.SetInt, "uint": g.SetUnsigned, "float": g.SetFloat, "str": g.SetString}[fmt]
            cb = self._lista(itens, ler(chave, padrao))
            cb.currentIndexChanged.connect(lambda i, gr=gravar, k=chave, it=itens: gr(k, it[i][0]))
            c.linha(rotulo, cb)
            self.campos[nome] = cb
            return cb
        raise ValueError("tipo de linha desconhecido: %s" % tipo)

    # ---------------------------------------------------------------- linhas especiais
    def _esp_modo_limpo(self, c):
        self._modo_limpo(c)

    def _esp_camera(self, c):
        """Perspectiva ou ortográfica: o FreeCAD guarda as duas chaves (uma de cada botão de rádio)."""
        g = _par("View")
        cb = self._lista([(True, "Sem perspectiva (ortográfica)"), (False, "Perspectiva")],
                         g.GetBool("Orthographic", True))

        def mudar(i):
            g.SetBool("Orthographic", i == 0)
            g.SetBool("Perspective", i == 1)
        cb.currentIndexChanged.connect(mudar)
        c.linha("Câmera", cb)
        self.campos["View/Orthographic"] = cb

    def _esp_barra_vista(self, c):
        """Barra de vistas flutuante: embaixo ou em cima da vista 3D (vale na hora)."""
        import UsinixBarraVista as B
        cb = self._lista(B.POSICOES, B.posicao())

        def mudar(i):
            _p().SetString("BarraVistaPosicao", B.POSICOES[i][0])
            try:
                B.instalar_nas_vistas()
            except Exception as exc:
                FreeCAD.Console.PrintWarning("Usinix: barra de vistas: {}\n".format(exc))
        cb.currentIndexChanged.connect(mudar)
        c.linha("Barra de vistas (flutuante)", cb)
        self.campos["BarraVistaPosicao"] = cb

    def _esp_dxf_modo(self, c):
        """Como importar DXF: o importador lê DxfImportMode e a página antiga, quatro chaves de rádio."""
        g = _par("Mod/Draft")
        itens = [(2, "Formas separadas (recomendado)"), (1, "Primitivas editáveis"),
                 (0, "Objetos 2D editáveis (mais lento)"), (3, "Uma forma só (mais rápido)")]
        cb = self._lista(itens, g.GetInt("DxfImportMode", 2))

        def mudar(i):
            modo = itens[i][0]
            g.SetInt("DxfImportMode", modo)
            for n, k in enumerate(("dxfImportAsDraft", "dxfImportAsPrimitives", "dxfImportAsShapes",
                                   "dxfImportAsFused")):
                g.SetBool(k, n == modo)
        cb.currentIndexChanged.connect(mudar)
        c.linha("Importar DXF como", cb)
        self.campos["Mod/Draft/DxfImportMode"] = cb

    def _esp_oda_caminho(self, c):
        """Onde está o ODA File Converter: achado sozinho nas pastas de instalação ou escolhido à mão."""
        import UsinixDWG
        g = _par("Mod/Draft")
        linha = QtWidgets.QWidget()
        h = QtWidgets.QHBoxLayout(linha)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        ed = QtWidgets.QLineEdit(UsinixDWG.localizar_oda() or "")
        ed.setObjectName("UsinixCampo")
        ed.setPlaceholderText("Não encontrado neste computador")
        ed.setMinimumWidth(220)

        def gravar():
            t = ed.text().strip()
            g.SetString("TeighaFileConverter", t)
        ed.editingFinished.connect(gravar)
        bt = QtWidgets.QPushButton("Localizar…")
        bt.setObjectName("UsinixLocalizarODA")
        bt.setAutoDefault(False)

        def escolher():
            arq = UsinixDWG.pedir_caminho(self)
            if arq:
                ed.setText(arq)
                cb = self.campos.get("Mod/Draft/DWGConversion")
                if cb is not None:
                    cb.setCurrentIndex(0)       # o ODA é o primeiro da lista
        bt.clicked.connect(escolher)
        baixar = QtWidgets.QPushButton("Baixar…")
        baixar.setAutoDefault(False)
        baixar.setToolTip("Abre a página do ODA File Converter no site da Open Design Alliance")
        baixar.clicked.connect(lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl(UsinixDWG.URL_ODA)))
        h.addWidget(ed, 1)
        h.addWidget(bt)
        h.addWidget(baixar)
        c.linha("ODA File Converter", linha)
        self.campos["Mod/Draft/TeighaFileConverter"] = ed

    def _esp_processadores(self, c):
        import os
        g = _par("Mod/Fem/Ccx")
        sb = QtWidgets.QSpinBox()
        sb.setObjectName("UsinixNum")
        sb.setButtonSymbols(QtWidgets.QAbstractSpinBox.NoButtons)
        sb.setRange(1, max(1, os.cpu_count() or 1))
        sb.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        sb.setMaximumWidth(100)
        sb.setValue(max(1, g.GetInt("AnalysisNumCPUs", os.cpu_count() or 1)))
        sb.valueChanged.connect(lambda v: g.SetInt("AnalysisNumCPUs", int(v)))
        c.linha("Processadores no cálculo", sb)
        self.campos["Mod/Fem/Ccx/AnalysisNumCPUs"] = sb

    def _esp_folha_padrao(self, c):
        g = _par("Mod/TechDraw/Files")
        linha = QtWidgets.QWidget()
        h = QtWidgets.QHBoxLayout(linha)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        ed = QtWidgets.QLineEdit(g.GetString("TemplateFile", ""))
        ed.setObjectName("UsinixCampo")
        ed.setPlaceholderText("A folha A4 do Usinix")
        ed.setMinimumWidth(220)
        ed.editingFinished.connect(lambda: g.SetString("TemplateFile", ed.text().strip()))
        bt = QtWidgets.QPushButton("Escolher…")
        bt.setAutoDefault(False)

        def escolher():
            arq, _f = QtWidgets.QFileDialog.getOpenFileName(self, "Folha padrão", ed.text(), "Folhas (*.svg)")
            if arq:
                ed.setText(arq)
                g.SetString("TemplateFile", arq)
        bt.clicked.connect(escolher)
        h.addWidget(ed, 1)
        h.addWidget(bt)
        c.linha("Folha padrão", linha)
        self.campos["Mod/TechDraw/Files/TemplateFile"] = ed

    def _esboco(self):
        c = UI.Cartao("Ao desenhar", "esboco")
        for chave, rotulo, padrao, _r in ESBOCO:
            self._linha(c, ("ubool", chave, padrao, rotulo))
        self._linha(c, ("bool", "Mod/Sketcher", "ShowDialogOnDistanceConstraint", True,
                        "Pedir o valor logo depois de criar a cota"))
        self._linha(c, ("bool", "Mod/Sketcher", "ContinuousCreationMode", True,
                        "Continuar na ferramenta depois de desenhar uma linha"))
        self.col.addWidget(c)
        return c

    # ---------------------------------------------------------------- cartões
    def _painel(self):
        """Painel lateral: onde ficam os painéis (um arranjo só) e as opções que valem em cada arranjo; as que não
        se aplicam ao escolhido ficam apagadas, com o motivo."""
        import UsinixPainelLateral as PL
        c = UI.Cartao("Painel lateral", "arvore")
        cb = self._lista([(k, t) for k, t, _v in PL.ARRANJOS], PL.arranjo())
        c.linha("Onde ficam os painéis", cb)
        self.campos["ArranjoPainel"] = cb
        for chave, rotulo, padrao, reabrir in PAINEL:
            sw = UI.Interruptor(_p().GetBool(chave, padrao))
            sw.toggled.connect(lambda on, k=chave: (_p().SetBool(k, bool(on)), self._aplicar(k)))
            c.linha(rotulo + (" (vale ao reabrir)" if reabrir else ""), sw, chave=chave)
            self.campos[chave] = sw
        aviso = Nota("", "UsinixDica")
        c.widget(aviso)
        self.campos["painel_aviso"] = aviso

        def valer():
            atual = PL.arranjo()
            motivo = {}
            if atual == "freecad":
                motivo["PropriedadesEmCartoes"] = motivo["AbasCompactas"] = \
                    "Não se aplica aos painéis do FreeCAD."
            elif atual == "transparente_direita":
                motivo["AbasCompactas"] = "Neste arranjo não há abas para encolher."
            for chave, _r, _d, _x in PAINEL:
                for w in c.linhas[chave]:
                    w.setEnabled(chave not in motivo)
                    w.setToolTip(motivo.get(chave, ""))
            aviso.setText("Feche e abra o Usinix para este arranjo valer." if PL.precisa_reabrir() else "")
            aviso.setVisible(PL.precisa_reabrir())

        def mudar(i):
            try:
                PL.escolher_arranjo(PL.ARRANJOS[i][0])
            except Exception as exc:
                FreeCAD.Console.PrintWarning("Usinix: painel lateral: {}\n".format(exc))
            valer()
        cb.currentIndexChanged.connect(mudar)
        valer()
        self.col.addWidget(c)
        return c

    def _grupo(self, titulo, icone, itens):
        c = UI.Cartao(titulo, icone)
        for chave, rotulo, padrao, reabrir in itens:
            sw = UI.Interruptor(_p().GetBool(chave, padrao))
            sw.toggled.connect(lambda on, k=chave: (_p().SetBool(k, bool(on)), self._aplicar(k)))
            c.linha(rotulo + (" (vale ao reabrir)" if reabrir else ""), sw)
            self.campos[chave] = sw
        self.col.addWidget(c)
        return c

    def _cadastro(self):
        """Dados das pranchas: vão preenchidos em toda prancha nova (e continuam editáveis em cada uma)."""
        import UsinixFolhas
        c = UI.Cartao("Seus dados", "folha")
        nota = Nota("Vão na legenda de toda prancha nova (em cada prancha ainda dá para mudar), no autor "
                                "e na empresa dos arquivos e no cabeçalho do STEP e do IGES. Ficam só neste "
                                "computador.", "UsinixDica")
        c.widget(nota)
        atual = UsinixFolhas.cadastro()
        self.cadastro = {}
        for chave, rotulo in UsinixFolhas.CADASTRO:
            ed = QtWidgets.QLineEdit(atual.get(chave, ""))
            ed.setObjectName("UsinixCampo")
            ed.setClearButtonEnabled(True)
            ed.setMinimumWidth(280)
            ed.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
            ed.textChanged.connect(lambda txt, k=chave: (UsinixFolhas.gravar_cadastro({k: txt}),
                                                         espalhar_dados(UsinixFolhas.cadastro())))
            c.linha(rotulo, ed)
            self.cadastro[chave] = ed
            self.campos["folha_" + chave] = ed
        limpar = QtWidgets.QPushButton("Limpar os dados")
        limpar.setAutoDefault(False)
        limpar.clicked.connect(lambda: [ed.clear() for ed in self.cadastro.values()])
        c.widget(limpar)
        self.campos["folha_limpar"] = limpar
        self.col.addWidget(c)
        return c

    def _modo_limpo(self, cartao):
        """Modo limpo do esboço: ícones de restrição só da geometria selecionada (as cotas ficam sempre).
        É lido pelo próprio esboço (parâmetro do Sketcher), por isso fica fora da lista ESBOCO."""
        g = FreeCAD.ParamGet(SKETCHER_PATH)
        sw = UI.Interruptor(g.GetBool("ShowOnlySelectedConstraintIcons", True))

        def mudar(on):
            g.SetBool("ShowOnlySelectedConstraintIcons", bool(on))
            redesenhar_esboco_aberto()
        sw.toggled.connect(mudar)
        cartao.linha("Ícones das restrições só da linha ou ponto selecionado (modo limpo)", sw)
        self.campos["modo_limpo"] = sw

    def _aplicar(self, chave):
        """Opções que valem na hora."""
        if chave == "RibbonContextual":
            try:
                import UsinixRibbon
                rb = UsinixRibbon._state.get("ribbon")
                if rb is not None and rb.tabbar.currentIndex() >= 0:
                    rb.build(rb._tabs[rb.tabbar.currentIndex()])
            except Exception:
                pass

    def _mouse(self):
        """Mouse da vista 3D pelo nome do programa de origem (SolidWorks, Inventor/Fusion...)."""
        import UsinixOrigemCAD
        c, combo = UsinixOrigemCAD.cartao_preferencias(UI)
        self.campos["mouse"] = combo
        self.col.addWidget(c)
        return c

    def _programacao(self):
        """Relatório e console Python, e as páginas originais do FreeCAD: fechados para quem só desenha."""
        c = UI.Cartao("Para quem programa", "comando")
        g = FreeCAD.ParamGet("User parameter:BaseApp/Preferences/Mod/Usinix")
        sw = UI.Interruptor(not g.GetBool("ModoDistribuicao", True))

        def mudar(on):
            g.SetBool("ModoDistribuicao", not bool(on))
            try:
                import UsinixGui
                UsinixGui.apply_modo_distribuicao(not bool(on))
            except Exception:
                pass
        sw.toggled.connect(mudar)
        c.linha("Mostrar Relatório e console Python", sw)
        self.campos["programacao"] = sw
        av = UI.Interruptor(_p().GetBool(AVANCADO, False))

        def avancado(on):
            _p().SetBool(AVANCADO, bool(on))
            dlg = self.window()
            if dlg is not None and dlg.metaObject().className() == "Gui::Dialog::DlgPreferencesImp":
                arrumar_janela(dlg)
        av.toggled.connect(avancado)
        c.linha("Mostrar as preferências avançadas do FreeCAD", av)
        nota = Nota("Ligado, aparecem abaixo destes grupos as páginas originais do FreeCAD: Python, "
                                "Complementos, Bancadas, Relatório, cache e as opções de cada bancada.", "UsinixSub")
        c.widget(nota)
        self.campos[AVANCADO] = av
        self.col.addWidget(c)
        return c

    def _tema(self):
        import UsinixEstilo
        c = UI.Cartao("Tema", "aparencia")
        atual = "escuro" if UsinixEstilo.escuro() else "claro"
        seg = UI.Segmentado([("claro", "Claro", "olho"), ("escuro", "Escuro", "olho")], atual, colunas=2)
        seg.mudou.connect(self._trocar_tema)
        c.widget(seg)
        nota = Nota("Trocar o tema fecha e abre o Usinix de novo (ele pergunta antes).", "UsinixSub")
        c.widget(nota)
        self.campos["tema"] = seg
        self.col.addWidget(c)

    def _vista(self):
        """Cores da vista 3D (fundo, peça, adição e subtração de material) e visual do cubo de navegação."""
        import UsinixEstilo as E
        c = UI.Cartao("Vista 3D", "aparencia")
        rot = QtWidgets.QLabel("Cores")
        rot.setObjectName("UsinixSub")
        c.widget(rot)
        ops = [(k, E.ESQUEMAS_VISTA[k][0], None, self._dica_esquema(k)) for k in E.ORDEM_ESQUEMAS]
        seg = UI.Segmentado(ops, E.esquema_vista(), colunas=5)
        for k, b in seg.botoes.items():
            b.setIcon(QtGui.QIcon(amostra_esquema(k)))
            b.setIconSize(QtCore.QSize(64, 40))
            b.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
        seg.mudou.connect(E.aplicar_esquema_vista)
        c.widget(seg)
        nota = Nota("Vale na hora: fundo, cor das peças novas e a cor da pré-visualização ao adicionar "
                                "ou retirar material. Peça pintada à mão continua como está.", "UsinixDica")
        c.widget(nota)
        rot2 = QtWidgets.QLabel("Cubo de navegação")
        rot2.setObjectName("UsinixSub")
        c.widget(rot2)
        cub = UI.Segmentado([(k, E.CUBOS[k][0]) for k in E.ORDEM_CUBOS], E.cubo_vista(), colunas=4)
        for k, b in cub.botoes.items():
            b.setIcon(QtGui.QIcon(amostra_cubo(k)))
            b.setIconSize(QtCore.QSize(40, 40))
            b.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
        cub.mudou.connect(E.aplicar_cubo)
        c.widget(cub)
        self.campos["esquema_vista"] = seg
        self.campos["cubo_vista"] = cub
        self.col.addWidget(c)

    @staticmethod
    def _dica_esquema(k):
        import UsinixEstilo as E
        cs = E.cores_esquema(k)
        return "Fundo {} → {} · peça {} · adição {} · subtração {}".format(
            cs["topo"], cs["base"], cs["peca"], cs["adicao"], cs["subtracao"])

    def _trocar_tema(self, chave):
        import UsinixEstilo
        if (chave == "escuro") == UsinixEstilo.escuro():
            return
        try:
            FreeCADGui.runCommand("Usinix_TemaEscuro", 0)
        finally:
            # se o usuário desistiu, a escolha volta a mostrar o tema atual
            self.campos["tema"].definir("escuro" if UsinixEstilo.escuro() else "claro")

    def _unidades(self):
        c = UI.Cartao("Unidades", "medida")
        cb = QtWidgets.QComboBox()
        cb.setObjectName("UsinixLista")
        cb.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        cb.setMinimumContentsLength(26)
        cb.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        try:
            nomes = list(FreeCAD.Units.listSchemas())
        except Exception:
            nomes = []
        for i, n in enumerate(nomes):
            cb.addItem(ESQUEMAS_PT.get(n, n), i)
        cb.setCurrentIndex(max(0, min(_u().GetInt("UserSchema", 0), cb.count() - 1)))
        cb.activated.connect(self._esquema)
        c.linha("Sistema de unidades", cb)
        self.campos["esquema"] = cb
        dec = QtWidgets.QSpinBox()
        dec.setObjectName("UsinixNum")
        dec.setButtonSymbols(QtWidgets.QAbstractSpinBox.NoButtons)
        dec.setRange(0, 8)
        dec.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        dec.setMaximumWidth(80)
        dec.setValue(_u().GetInt("Decimals", 2))
        dec.valueChanged.connect(self._decimais)
        c.linha("Casas decimais nos campos", dec)
        self.campos["decimais"] = dec
        self.col.addWidget(c)

    def _mm(self, valor, minimo=0.5, maximo=50.0):
        sb = QtWidgets.QDoubleSpinBox()
        sb.setObjectName("UsinixNum")
        sb.setButtonSymbols(QtWidgets.QAbstractSpinBox.NoButtons)
        sb.setRange(minimo, maximo)
        sb.setDecimals(1)
        sb.setSingleStep(0.5)
        sb.setSuffix(" mm")
        sb.setLocale(QtCore.QLocale(QtCore.QLocale.Portuguese, QtCore.QLocale.Brazil))     # 3,5 mm
        sb.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        sb.setMaximumWidth(90)
        sb.setValue(valor)
        return sb

    def _desenho(self):
        """Texto das cotas e dos rótulos das vistas. São dois tamanhos diferentes no FreeCAD (Dimensões ›
        Tamanho da fonte e Geral › Tamanho do rótulo), e mudar o rótulo não muda as cotas."""
        import UsinixFolhas
        c = UI.Cartao("Desenho técnico", "folha")
        cot = self._mm(UsinixFolhas.texto_cotas())
        cot.editingFinished.connect(lambda: UsinixFolhas.definir_texto_cotas(cot.value()))
        c.linha("Texto das cotas", cot)
        rot = self._mm(UsinixFolhas.texto_rotulos())
        rot.editingFinished.connect(lambda: FreeCAD.ParamGet(UsinixFolhas.ROTULOS_PATH).SetFloat(
            "LabelSize", rot.value()))
        c.linha("Texto do nome das vistas", rot)
        nota = Nota("As cotas que estão no tamanho padrão acompanham a mudança, também nos desenhos "
                                "abertos; uma cota mudada à mão fica como está.", "UsinixDica")
        c.widget(nota)
        self.campos["texto_cotas"] = cot
        self.campos["texto_rotulos"] = rot
        self.col.addWidget(c)

    def _esquema(self, i):
        _u().SetInt("UserSchema", int(i))
        try:
            FreeCAD.Units.setSchema(int(i))
        except Exception:
            pass

    def _decimais(self, n):
        _u().SetInt("Decimals", int(n))
        try:
            FreeCAD.Units.setDecimals(int(n))
        except Exception:
            pass

    def _atualizacao(self):
        c = self._grupo("Atualizações", "info", ATUALIZACAO)
        b = QtWidgets.QPushButton("Verificar agora")
        b.setAutoDefault(False)
        b.clicked.connect(self._verificar)
        c.widget(b)
        self.campos["verificar"] = b

    def _verificar(self):
        import UsinixAtualizar
        self._verificacao = UsinixAtualizar.verificar_agora(self)



def espalhar_dados(dados):
    """Seus dados → autor e empresa dos documentos novos (Documento) e cabeçalho do STEP e do IGES."""
    empresa = (dados.get("empresa") or "").strip()
    autor = (dados.get("projetista") or dados.get("resp_tecnico") or "").strip()
    _par("Document").SetString("prefCompany", empresa)
    _par("Document").SetString("prefAuthor", autor)
    for caminho in ("Mod/Part/STEP", "Mod/Part/IGES"):
        _par(caminho).SetString("Company", empresa)
        _par(caminho).SetString("Author", autor)


def amostra_esquema(nome, largura=64, altura=40):
    """Miniatura do esquema: fundo em degradê, um bloco na cor da peça e as faixas de adição e subtração."""
    import UsinixEstilo as E
    from PySide import QtGui
    cs = E.cores_esquema(nome)
    dpr = 2
    pm = QtGui.QPixmap(largura * dpr, altura * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    g = QtGui.QLinearGradient(0, 0, 0, altura)
    g.setColorAt(0, QtGui.QColor(cs["topo"]))
    g.setColorAt(1, QtGui.QColor(cs["base"]))
    caminho = QtGui.QPainterPath()
    caminho.addRoundedRect(QtCore.QRectF(0.5, 0.5, largura - 1, altura - 1), 6, 6)
    p.fillPath(caminho, g)
    p.setPen(QtGui.QPen(QtGui.QColor(0, 0, 0, 40), 1))
    p.drawPath(caminho)
    # bloco isométrico simples na cor da peça
    peca = QtGui.QColor(cs["peca"])
    cx, cy, a = largura * 0.40, altura * 0.52, 11.0
    topo = QtGui.QPolygonF([QtCore.QPointF(cx, cy - a), QtCore.QPointF(cx + a * 1.3, cy - a * 0.5),
                            QtCore.QPointF(cx, cy), QtCore.QPointF(cx - a * 1.3, cy - a * 0.5)])
    esq = QtGui.QPolygonF([QtCore.QPointF(cx - a * 1.3, cy - a * 0.5), QtCore.QPointF(cx, cy),
                           QtCore.QPointF(cx, cy + a), QtCore.QPointF(cx - a * 1.3, cy + a * 0.5)])
    dir_ = QtGui.QPolygonF([QtCore.QPointF(cx, cy), QtCore.QPointF(cx + a * 1.3, cy - a * 0.5),
                            QtCore.QPointF(cx + a * 1.3, cy + a * 0.5), QtCore.QPointF(cx, cy + a)])
    p.setPen(QtGui.QPen(QtGui.QColor(cs["aresta"]), 0.8))
    for poli, fator in ((topo, 115), (esq, 100), (dir_, 70)):
        p.setBrush(peca.lighter(fator) if fator > 100 else peca.darker(int(10000 / fator)) if fator < 100 else peca)
        p.drawPolygon(poli)
    # adição e subtração
    for i, chave in enumerate(("adicao", "subtracao")):
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(QtGui.QColor(cs[chave]))
        p.drawRoundedRect(QtCore.QRectF(largura - 16, 8 + i * 13, 10, 10), 3, 3)
    p.end()
    return pm


def amostra_cubo(nome, lado=40):
    """Miniatura do cubo de navegação: uma face com o texto, o chanfro e a cor de realce num canto."""
    import UsinixEstilo as E
    from PySide import QtGui
    c = E.cores_cubo(nome)
    dpr = 2
    pm = QtGui.QPixmap(lado * dpr, lado * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    # fundo neutro quadriculado, para a transparência aparecer
    for i in range(0, lado, 8):
        for j in range(0, lado, 8):
            p.fillRect(i, j, 8, 8, QtGui.QColor("#E9EDF2") if (i + j) // 8 % 2 else QtGui.QColor("#C9D2DC"))
    base = QtGui.QColor(c["base"][0])
    base.setAlpha(c["base"][1])
    m = lado * 0.14
    ch = (lado - 2 * m) * c["chanfro"] * 1.4
    r = QtCore.QRectF(m, m, lado - 2 * m, lado - 2 * m)
    poli = QtGui.QPolygonF([QtCore.QPointF(r.left() + ch, r.top()), QtCore.QPointF(r.right() - ch, r.top()),
                            QtCore.QPointF(r.right(), r.top() + ch), QtCore.QPointF(r.right(), r.bottom() - ch),
                            QtCore.QPointF(r.right() - ch, r.bottom()), QtCore.QPointF(r.left() + ch, r.bottom()),
                            QtCore.QPointF(r.left(), r.bottom() - ch), QtCore.QPointF(r.left(), r.top() + ch)])
    p.setPen(QtGui.QPen(QtGui.QColor(c["texto"]), c["borda"]))
    p.setBrush(base)
    p.drawPolygon(poli)
    p.setPen(QtCore.Qt.NoPen)
    p.setBrush(QtGui.QColor(c["realce"]))
    p.drawPolygon(QtGui.QPolygonF([QtCore.QPointF(r.right() - ch, r.top()), QtCore.QPointF(r.right(), r.top()),
                                   QtCore.QPointF(r.right(), r.top() + ch)]) if ch > 1 else
                  QtGui.QPolygonF([QtCore.QPointF(r.right() - 4, r.top()), QtCore.QPointF(r.right(), r.top()),
                                   QtCore.QPointF(r.right(), r.top() + 4)]))
    f = QtGui.QFont("Poppins")
    f.setPixelSize(max(7, int(lado * c["letra"] * 0.62)))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QtGui.QColor(c["texto"]))
    p.drawText(r, QtCore.Qt.AlignCenter, "TOPO")
    p.end()
    return pm


_estado = {"janela": None}


def _pagina(interno, titulo, cartoes):
    """Classe de página para a janela de Preferências (o FreeCAD cria uma a cada abertura da janela)."""
    def __init__(self):
        self.form = PaginaUsinix(cartoes, titulo)

    def loadSettings(self):
        pass

    def saveSettings(self):
        pass
    return type("Pagina" + interno, (), {"__init__": __init__, "loadSettings": loadSettings,
                                         "saveSettings": saveSettings})


class _OrdemDoGrupo(QtCore.QObject):
    """Ao abrir a janela de Preferências: os grupos do Usinix no topo da lista (ver arrumar_janela)."""

    def eventFilter(self, obj, ev):
        try:
            if ev.type() == QtCore.QEvent.Show and isinstance(obj, QtWidgets.QDialog) and \
                    obj.metaObject().className() == "Gui::Dialog::DlgPreferencesImp":
                arrumar_janela(obj)
        except Exception:
            pass
        return False


# grupos do FreeCAD com o nome das bancadas do Usinix (pelo nome interno do grupo, que não muda com o idioma)
NOMES_GRUPOS = {"Workbenches": "Bancadas", "TechDraw": "Desenho", "Addon Manager": "Complementos",
"Measure": "Medir", "FEM": "Simulação", "Part/Part Design": "Peça",
                "Sketcher": "Esboço", "Assembly": "Montagem", "SheetMetal": "Chapa", "Spreadsheet": "Planilha",
                "Import-Export": "Importar e exportar"}
NOMES_PAGINAS = {"Addon Manager Options": "Opções", "General settings": "Geral",
                 "Bancadas de trabalho disponíveis": "Bancadas disponíveis"}
# bancadas na página Bancadas: nome do Usinix; Part entra junto com Part Design (uma linha só, "Peça")
NOMES_BANCADAS = {"PartDesignWorkbench": "Peça", "SketcherWorkbench": "Esboço", "AssemblyWorkbench": "Montagem",
                  "FemWorkbench": "Simulação", "TechDrawWorkbench": "Desenho", "SpreadsheetWorkbench": "Planilha",
                  "SurfaceWorkbench": "Superfícies", "SMWorkbench": "Chapa", "MeasureWorkbench": "Medir",
                  "MaterialWorkbench": "Material", "DraftWorkbench": "Desenho 2D", "MeshWorkbench": "Malha",
                  "CAMWorkbench": "Usinagem (CAM)", "PointsWorkbench": "Pontos", "BIMWorkbench": "BIM",
                  "OpenSCADWorkbench": "OpenSCAD", "RobotWorkbench": "Robô", "InspectionWorkbench": "Inspeção",
                  "ReverseEngineeringWorkbench": "Engenharia reversa", "TestWorkbench": "Testes"}
JUNTAS = {"PartWorkbench": "PartDesignWorkbench"}           # escondida, segue a da direita
ESSENCIAIS = ("PartDesignWorkbench", "PartWorkbench", "SketcherWorkbench", "UsinixWorkbench")
DICA_ESSENCIAL = "Essencial para os desenhos do Usinix: não pode ser desligada."


# grupos do FreeCAD que não fazem sentido no Usinix (a tela inicial é a aba Início do Usinix)
GRUPOS_FORA = ("Start",)


PAPEL_GRUPO = int(QtCore.Qt.UserRole) + 1        # DlgPreferencesImp::GroupNameRole
PREFIXO_AVANCADO = "Avançado: "


def avancado():
    return _p().GetBool(AVANCADO, False)


def _renomear(modelo):
    """Grupos do FreeCAD em português (e com "Avançado:" na frente, para não confundir com os do Usinix)."""
    nossos = {g for g, _n, _i, _c in GRUPOS}
    for i in range(modelo.rowCount()):
        g = modelo.item(i)
        if g is None:
            continue
        interno = g.data(PAPEL_GRUPO)
        if interno in nossos:
            continue
        base = g.data(PAPEL_GRUPO + 100)
        if base is None:
            base = NOMES_GRUPOS.get(interno, g.text())
            g.setData(base, PAPEL_GRUPO + 100)
        quer = PREFIXO_AVANCADO + base
        if g.text() != quer:
            g.setText(quer)
        for j in range(g.rowCount()):
            pg = g.child(j)
            if pg is not None and pg.text() in NOMES_PAGINAS:
                pg.setText(NOMES_PAGINAS[pg.text()])


def arrumar_bancadas(dlg):
    """Página Bancadas: nomes do Usinix, Part junto com Part Design (uma linha "Peça") e Peça, Esboço e Usinix
    sem como desligar. Devolve {bancada: linha visível?}."""
    feito = {}
    for nome in set(NOMES_BANCADAS) | set(JUNTAS) | set(ESSENCIAIS):
        w = dlg.findChild(QtWidgets.QWidget, nome)
        if w is None or w.metaObject().className() != "Gui::Dialog::wbListItem":
            continue
        caixas = w.findChildren(QtWidgets.QCheckBox)
        liga = caixas[0] if caixas else None           # o primeiro é o de ligar/desligar a bancada
        if nome in ESSENCIAIS and liga is not None:
            if not liga.isChecked():
                liga.setChecked(True)
            liga.setEnabled(False)
            liga.setToolTip(DICA_ESSENCIAL)
        if nome in NOMES_BANCADAS:
            for lb in w.findChildren(QtWidgets.QLabel):
                if lb.pixmap() is None or lb.pixmap().isNull():
                    if lb.text() and not lb.text().startswith("(") and lb.text() != NOMES_BANCADAS[nome] and \
                            "W," not in lb.text():
                        lb.setText(NOMES_BANCADAS[nome] + (" (Part e Part Design)" if nome == "PartDesignWorkbench"
                                                           else ""))
                        break
        visivel = True
        if nome in JUNTAS:
            lista = w.parentWidget()
            while lista is not None and not isinstance(lista, QtWidgets.QListWidget):
                lista = lista.parentWidget()
            if lista is not None:
                for k in range(lista.count()):
                    if lista.itemWidget(lista.item(k)) is w:
                        lista.item(k).setHidden(True)
                        visivel = False
        feito[nome] = visivel
    # "Bancada padrão" e outras listas de bancadas: com os nomes do Usinix
    for cb in dlg.findChildren(QtWidgets.QComboBox):
        for i in range(cb.count()):
            dado = cb.itemData(i)
            if isinstance(dado, str) and dado in NOMES_BANCADAS and cb.itemText(i) != NOMES_BANCADAS[dado]:
                cb.setItemText(i, NOMES_BANCADAS[dado])
    return feito


def arrumar_janela(dlg):
    """Janela de Preferências com a cara do Usinix: os grupos do Usinix no topo, com nome e ícone, sem a linha
    repetida da página; os grupos do FreeCAD escondidos (com "Avançado:" na frente quando a opção de mostrá-los
    está ligada; "Começar" sempre fora) e a página Bancadas arrumada. Devolve quantos grupos do Usinix achou."""
    arvore = dlg.findChild(QtWidgets.QTreeView, "groupsTreeView")
    modelo = arvore.model() if arvore is not None else None
    if modelo is None or not hasattr(modelo, "takeRow"):
        return -1
    try:
        _renomear(modelo)
        arrumar_bancadas(dlg)
    except Exception as exc:
        FreeCAD.Console.PrintLog("Usinix preferências: {}\n".format(exc))
    ordem = [g for g, _n, _i, _c in GRUPOS]
    atual = [modelo.item(i).data(PAPEL_GRUPO) for i in range(modelo.rowCount())]
    quer = [g for g in ordem if g in atual] + [g for g in atual if g not in ordem]
    if atual != quer:
        linhas = {}
        while modelo.rowCount():
            linha = modelo.takeRow(0)
            linhas.setdefault(linha[0].data(PAPEL_GRUPO), []).append(linha)
        for g in quer:
            for linha in linhas.pop(g, []):
                modelo.appendRow(linha)
    info = {g: (n, i) for g, n, i, _c in GRUPOS}
    mostra = avancado()
    achados = 0
    primeiro = None
    for i in range(modelo.rowCount()):
        item = modelo.item(i)
        interno = item.data(PAPEL_GRUPO)
        if interno in info:
            achados += 1
            nome, icone = info[interno]
            if item.text() != nome:
                item.setText(nome)
            try:
                item.setIcon(UI.icone(icone))
            except Exception:
                pass
            arvore.setRowHidden(i, QtCore.QModelIndex(), False)
            for j in range(item.rowCount()):
                arvore.setRowHidden(j, item.index(), True)       # um grupo, uma página: sem linha repetida
            if primeiro is None and item.rowCount():
                primeiro = item.child(0).index()
        else:
            arvore.setRowHidden(i, QtCore.QModelIndex(), interno in GRUPOS_FORA or not mostra)
    _realce_do_grupo(arvore)
    # aberta pelo menu (ou num grupo agora escondido): começa no Geral do Usinix
    pilha = dlg.findChild(QtWidgets.QStackedWidget, "groupWidgetStack")
    corrente = pilha.currentWidget() if pilha is not None else None
    grupo_atual = corrente.property("GroupName") if corrente is not None else None
    escondido = grupo_atual not in info and (not mostra or grupo_atual in GRUPOS_FORA)
    if primeiro is not None and escondido:
        arvore.setCurrentIndex(primeiro)
        arvore.clicked.emit(primeiro)
    return achados


def _realce_do_grupo(arvore):
    """A página de um grupo do Usinix fica escondida (é a única), então o realce de seleção iria para uma linha
    invisível: o grupo dela fica realçado junto."""
    if arvore.property("usinix_realce"):
        return
    arvore.setProperty("usinix_realce", True)
    modelo = arvore.model()
    nossos = {g for g, _n, _i, _c in GRUPOS}
    sel = arvore.selectionModel()

    def mudou(*_a):
        for idx in sel.selectedIndexes():
            pai = idx.parent()
            if pai.isValid() and modelo.itemFromIndex(pai).data(PAPEL_GRUPO) in nossos and \
                    not sel.isSelected(pai):
                modelo.itemFromIndex(pai).setSelectable(True)
                sel.select(pai, QtCore.QItemSelectionModel.Select)
    sel.selectionChanged.connect(mudou)
    mudou()


_registro = {"filtro": None, "paginas": []}


def registrar_paginas():
    """Põe os grupos do Usinix na janela de Preferências (uma vez por sessão)."""
    if _registro["paginas"]:
        return _registro["paginas"]
    for interno, nome, _icone, cartoes in GRUPOS:
        cls = _pagina(interno, nome, cartoes)
        FreeCADGui.addPreferencePage(cls, interno)
        _registro["paginas"].append(cls)
    app = QtWidgets.QApplication.instance()
    if app is not None and _registro["filtro"] is None:
        _registro["filtro"] = _OrdemDoGrupo(app)
        app.installEventFilter(_registro["filtro"])
    return _registro["paginas"]


def abrir(grupo=None):
    """Abre a janela de Preferências (a única) já no grupo pedido (Geral do Usinix, se nenhum)."""
    registrar_paginas()
    FreeCADGui.showPreferences(grupo or GRUPO, 0)


class CmdPreferencias:
    def GetResources(self):
        return {"Pixmap": "preferences-general", "MenuText": "Preferências",
                "ToolTip": "Todas as preferências num lugar só, em cartões: geral, aparência, mouse, painel, esboço, "
                           "peça, desenho, arquivos, simulação e sistema"}

    def IsActive(self):
        return True

    def Activated(self):
        abrir()


def registrar():
    FreeCADGui.addCommand("Usinix_Preferencias", CmdPreferencias())
    registrar_paginas()
