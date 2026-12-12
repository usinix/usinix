# SPDX-License-Identifier: LGPL-2.1-or-later
"""Usinix: barra de vistas flutuante, pequena, embaixo da vista 3D (como a barra "heads-up" dos outros CAD).

Fica centralizada na parte de baixo de cada vista 3D (ou em cima, parâmetro BarraVistaPosicao = "superior",
em Preferências › Painel e árvore › Faixa e menus), por cima do modelo: enquadrar, vistas padrão (com as
demais num menu), estilo de exibição e plano de corte. Pode ser desligada pelo parâmetro BarraVista.
"""
import os

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui, QtWidgets

PARAM = "User parameter:BaseApp/Preferences/Mod/Usinix"
NOME = "UsinixBarraVista"
MARGEM = 10

# (comando, dica) ; "|" separa grupos ; ("menu", rótulo, ícone, [comandos]) abre um menu
ITENS = [
    ("Std_ViewFitAll", "Enquadrar tudo"),
    ("Std_ViewFitSelection", "Enquadrar seleção"),
    "|",
    ("Std_ViewIsometric", "Isométrica"),
    ("Std_ViewFront", "Frontal"),
    ("Std_ViewTop", "Superior"),
    ("Std_ViewRight", "Direita"),
    ("menu", "Outras vistas", "Std_ViewRear",
     [("Std_ViewRear", "Traseira"), ("Std_ViewBottom", "Inferior"), ("Std_ViewLeft", "Esquerda"),
      ("Std_AlignToSelection", "Alinhar à seleção")]),
    "|",
    ("Std_DrawStyle", "Estilo de exibição"),
    ("Usinix_Aparencia", "Aparência (cor e transparência)"),
    ("Usinix_Grade", "Grade (tela quadriculada)"),
    ("Std_ToggleClipPlane", "Plano de corte"),
    ("Usinix_Isolar", "Isolar / restaurar peça"),
]

# comandos de câmera que a própria vista sabe fazer (não dependem da janela ativa)
DIRETOS = {
    "Std_ViewFitAll": "fitAll", "Std_ViewIsometric": "viewIsometric", "Std_ViewFront": "viewFront",
    "Std_ViewTop": "viewTop", "Std_ViewRight": "viewRight", "Std_ViewRear": "viewRear",
    "Std_ViewBottom": "viewBottom", "Std_ViewLeft": "viewLeft",
}

QSS = """
QFrame#UsinixBarraVista { background: rgba(255,255,255,235); border: 1px solid #C9D3DE; border-radius: 9px; }
QFrame#UsinixBarraVista QToolButton { border: none; border-radius: 6px; padding: 2px; background: transparent; }
QFrame#UsinixBarraVista QToolButton:hover { background: #E6EEF7; }
QFrame#UsinixBarraVista QToolButton:checked { background: #FDEBB0; }
QFrame#UsinixBarraVista QToolButton::menu-indicator { image: none; width: 0; }
QFrame#UsinixBarraVista QFrame#UsinixBarraVistaSep { background: #D5DEE8; }
"""
QSS_ESCURO = """
QFrame#UsinixBarraVista { background: rgba(38,44,52,235); border: 1px solid #3A4450; border-radius: 9px; }
QFrame#UsinixBarraVista QToolButton { border: none; border-radius: 6px; padding: 2px; background: transparent; }
QFrame#UsinixBarraVista QToolButton:hover { background: #33404D; }
QFrame#UsinixBarraVista QToolButton:checked { background: #5A4A12; }
QFrame#UsinixBarraVista QToolButton::menu-indicator { image: none; width: 0; }
QFrame#UsinixBarraVista QFrame#UsinixBarraVistaSep { background: #3A4450; }
"""


POSICOES = [("inferior", "Embaixo"), ("superior", "Em cima")]


def ligada():
    return FreeCAD.ParamGet(PARAM).GetBool("BarraVista", True)


def posicao():
    """"inferior" (padrão) ou "superior"."""
    p = FreeCAD.ParamGet(PARAM).GetString("BarraVistaPosicao", "inferior")
    return p if p in dict(POSICOES) else "inferior"


def _escuro():
    try:
        import UsinixEstilo
        return UsinixEstilo.escuro()
    except Exception:
        return False


def _acao(nome):
    try:
        import UsinixRibbon
        acts = UsinixRibbon._cmd_actions(nome)
        return acts[0] if acts else None
    except Exception:
        return None


def _icone(nome):
    a = _acao(nome)
    if a is not None and not a.icon().isNull():
        return a.icon()
    try:
        return FreeCADGui.getIcon(nome)
    except Exception:
        return QtGui.QIcon()


class BarraVista(QtWidgets.QFrame):
    def __init__(self, vista_qt, parent):
        super().__init__(parent)
        self.setObjectName(NOME)
        self.setStyleSheet(QSS_ESCURO if _escuro() else QSS)
        # não guarda o objeto Python da vista: o PySide invalida esse invólucro quando outro código pega a
        # mesma vista (graphicsView(), findChildren); a vista é sempre o pai desta barra (parentWidget()).
        hl = QtWidgets.QHBoxLayout(self)
        hl.setContentsMargins(5, 3, 5, 3)
        hl.setSpacing(1)
        self.botoes = {}
        for it in ITENS:
            if it == "|":
                sep = QtWidgets.QFrame(self)
                sep.setObjectName("UsinixBarraVistaSep")
                sep.setFixedSize(1, 18)
                hl.addSpacing(3)
                hl.addWidget(sep)
                hl.addSpacing(3)
                continue
            if it[0] == "menu":
                _m, rotulo, icone, filhos = it
                b = self._botao(icone, rotulo)
                menu = QtWidgets.QMenu(b)
                for nome, dica in filhos:
                    act = menu.addAction(_icone(nome), dica)
                    act.triggered.connect(lambda _c=False, n=nome: self._rodar(n))
                b.setMenu(menu)
                b.setPopupMode(QtWidgets.QToolButton.InstantPopup)
                b.setIcon(_icone(icone))
                hl.addWidget(b)
                self.botoes["menu:" + rotulo] = b
                continue
            nome, dica = it
            if nome == "Usinix_Grade":
                hl.addWidget(self._botao_grade())
                continue
            a = _acao(nome)
            b = self._botao(nome, dica)
            if a is not None and a.menu() is not None:
                # comando de grupo (Estilo de exibição): o menu dele abre no clique
                b.setMenu(a.menu())
                b.setPopupMode(QtWidgets.QToolButton.InstantPopup)
                b.pressed.connect(self._ativar_minha_vista)
            else:
                b.clicked.connect(lambda _c=False, n=nome: self._rodar(n))
            hl.addWidget(b)
            self.botoes[nome] = b
        self.adjustSize()
        vista_qt.installEventFilter(self)
        self.reposicionar()
        self.raise_()
        self.show()

    def _botao(self, nome, dica):
        b = QtWidgets.QToolButton(self)
        b.setIcon(_icone(nome))
        b.setIconSize(QtCore.QSize(18, 18))
        b.setFixedSize(26, 26)
        b.setToolTip(dica)
        b.setAutoRaise(True)
        b.setFocusPolicy(QtCore.Qt.NoFocus)
        return b

    def _botao_grade(self):
        """Grade (tela quadriculada): chão, frontal na tela toda ou desligada; marcado enquanto ligada."""
        import UsinixGrade
        b = self._botao("Usinix_Grade", "Grade")
        b.setIcon(UsinixGrade._icone())
        b.setCheckable(True)
        b.setObjectName("UsinixBotaoGrade")
        # três estados a cada clique: no chão → frontal na tela toda → desligada
        # (dentro de um esboço: liga/desliga a grade do esboço)
        b.clicked.connect(lambda _on=False: (UsinixGrade.clicar(), UsinixGrade.ajustar_botao(b)))
        self.botoes["Usinix_Grade"] = b
        UsinixGrade.ajustar_botao(b)
        return b

    def _ativar_minha_vista(self):
        """Os comandos de vista agem na vista ativa: ativa a vista desta barra antes (com várias vistas
        abertas, o clique vale para a vista onde está a barra)."""
        w = self.parentWidget()
        while w is not None and not isinstance(w, QtWidgets.QMdiSubWindow):
            w = w.parentWidget()
        if w is not None and w.mdiArea() is not None and w.mdiArea().activeSubWindow() is not w:
            w.mdiArea().setActiveSubWindow(w)
            QtWidgets.QApplication.processEvents()

    def _minha_vista_py(self):
        """O objeto Python (View3DInventor) da vista desta barra, ou None (compara o endereço do widget)."""
        try:
            import shiboken6
            meu = shiboken6.getCppPointer(self.parentWidget())[0]
            for gd in [FreeCADGui.getDocument(n) for n in FreeCAD.listDocuments()]:
                for v in gd.mdiViewsOfType("Gui::View3DInventor"):
                    try:
                        if shiboken6.getCppPointer(v.graphicsView())[0] == meu:
                            return v
                    except Exception:
                        continue
        except Exception:
            pass
        return None

    def _rodar(self, nome):
        self._ativar_minha_vista()
        import UsinixAvisoClique as AV
        metodo = DIRETOS.get(nome)
        v = self._minha_vista_py() if metodo else None
        if v is not None:
            # câmera: age direto na vista da barra, sem depender de qual janela está ativa
            AV.executar(nome, lambda: getattr(v, metodo)())
            return
        a = _acao(nome)
        if a is not None and not a.isEnabled():
            AV.clique_inativo(nome)
            return
        AV.executar(nome, lambda: FreeCADGui.runCommand(nome, 0))

    def atualizar(self):
        """Botão da grade acompanha o estado (ligada/desligada, tamanho do quadrado)."""
        b = self.botoes.get("Usinix_Grade")
        if b is not None:
            import UsinixGrade
            UsinixGrade.ajustar_botao(b)

    def reposicionar(self):
        p = self.parentWidget()
        if p is None:
            return
        self.adjustSize()
        x = max(0, (p.width() - self.width()) // 2)
        if posicao() == "superior":
            y = MARGEM
        else:
            y = max(0, p.height() - self.height() - MARGEM)
        self.move(x, y)
        self.raise_()

    def eventFilter(self, obj, ev):
        try:
            if ev.type() in (QtCore.QEvent.Resize, QtCore.QEvent.Show):
                QtCore.QTimer.singleShot(0, self._reposicionar_se_vivo)
        except Exception:
            pass
        return False

    def _reposicionar_se_vivo(self):
        import shiboken6
        if shiboken6.isValid(self) and self.parentWidget() is not None:
            self.reposicionar()


def _vistas_qt():
    """(widget onde a barra flutua) de cada vista 3D aberta."""
    mw = FreeCADGui.getMainWindow()
    alvos = []
    for w in mw.findChildren(QtWidgets.QGraphicsView):
        if w.metaObject().className() in ("Gui::View3DInventorViewer",) or w.inherits("SIM::Coin3D::Quarter::QuarterWidget"):
            alvos.append(w)
    return alvos


def instalar_nas_vistas():
    """Põe a barra em toda vista 3D que ainda não tem (ou tira, se estiver desligada)."""
    n = 0
    import shiboken6
    for gv in _vistas_qt():
        if not shiboken6.isValid(gv) or not gv.isVisible() or gv.width() < 50:
            continue          # vista sendo fechada ou ainda não mostrada: fica para a próxima rodada
        barra = gv.findChild(QtWidgets.QFrame, NOME)
        if not ligada():
            if barra is not None:
                barra.deleteLater()
            continue
        if barra is None:
            BarraVista(gv, gv)
            n += 1
        else:
            barra.atualizar()
            barra.reposicionar()
    return n


_ESTADO = {"timer": None}


def instalar():
    """Liga a barra: vistas abertas agora e as que forem abertas depois."""
    if _ESTADO["timer"] is not None:
        return
    mw = FreeCADGui.getMainWindow()
    mdi = mw.findChild(QtWidgets.QMdiArea)
    if mdi is not None:
        mdi.subWindowActivated.connect(lambda *_a: QtCore.QTimer.singleShot(0, instalar_nas_vistas))
    t = QtCore.QTimer(mw)
    t.setInterval(1500)        # rede de segurança: vista dividida, nova janela, troca de tema
    t.timeout.connect(instalar_nas_vistas)
    t.start()
    _ESTADO["timer"] = t
    QtCore.QTimer.singleShot(0, instalar_nas_vistas)
