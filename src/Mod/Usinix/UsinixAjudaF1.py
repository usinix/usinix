# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LGPL-2.1-or-later
"""F1 na ferramenta sob o mouse: explica o botão (da faixa, de uma barra ou de um menu) em que o mouse está.

Com o mouse parado sobre um botão, F1 abre um cartão com o nome da ferramenta, a explicação completa, o
atalho e um botão para usar; nas ferramentas que vêm do FreeCAD, também o link da página dela no wiki do
FreeCAD. Fora de um botão, o F1 continua com a ajuda normal do FreeCAD.
"""

import re

import FreeCAD

WIKI = "https://wiki.freecad.org/"

if FreeCAD.GuiUp:
    import FreeCADGui
    from PySide import QtCore, QtGui, QtWidgets

    try:
        import shiboken6 as shiboken
    except ImportError:  # pragma: no cover
        import shiboken2 as shiboken

    _ESTADO = {"filtro": None, "cartao": None}

    def _limpo(t):
        t = re.sub(r"<br\s*/?>", "\n", t or "", flags=re.I)
        t = re.sub(r"<[^>]+>", "", t)
        return " ".join(t.replace("&nbsp;", " ").split())

    def comando_da_acao(a):
        if a is None:
            return None
        nome = a.property("usinix_cmd") or a.whatsThis() or a.objectName()
        try:
            return nome if nome and nome in FreeCADGui.listCommands() else None
        except Exception:
            return None

    def acao_sob(widget, pos_global=None):
        """QAction do botão (ou item de menu) em widget."""
        w = widget
        while w is not None:
            if isinstance(w, QtWidgets.QMenu):
                p = w.mapFromGlobal(pos_global) if pos_global is not None else None
                return w.actionAt(p) if p is not None else w.activeAction()
            atual = getattr(w, "_current", None)          # botão da faixa (UsinixRibbon.RibbonButton)
            if isinstance(w, QtWidgets.QToolButton) and atual is not None:
                return atual
            if isinstance(w, QtWidgets.QToolButton) and w.defaultAction() is not None:
                return w.defaultAction()
            if isinstance(w, QtWidgets.QAbstractButton) and w.actions():
                return w.actions()[0]
            w = w.parentWidget()
        return None

    def descricao(nome, acao=None):
        """(título, texto, atalho, link do wiki ou "")."""
        info = {}
        try:
            info = dict(FreeCADGui.Command.get(nome).getInfo() or {})
        except Exception:
            pass
        titulo = (acao.text() if acao is not None else "") or info.get("menuText") or nome
        texto = (acao.toolTip() if acao is not None else "") or info.get("toolTip") or ""
        try:
            import UsinixAvisoClique
            i2 = UsinixAvisoClique._info(nome)      # já traduzidos
            titulo = titulo if acao is not None else (i2.get("menuText") or titulo)
            texto = texto or i2.get("toolTip") or ""
        except Exception:
            pass
        titulo = _limpo(titulo).replace("&", "")
        texto = _limpo(texto)
        if texto.lower() == titulo.lower():
            texto = ""
        atalho = ""
        if acao is not None:
            atalho = acao.shortcut().toString(QtGui.QKeySequence.NativeText)
        if not atalho:
            atalho = info.get("shortcut", "") or ""
        wiki = "" if nome.startswith("Usinix") else WIKI + nome
        return titulo, texto, atalho, wiki

    class Cartao(QtWidgets.QFrame):
        def __init__(self, nome, acao=None):
            super().__init__(FreeCADGui.getMainWindow(), QtCore.Qt.Tool | QtCore.Qt.FramelessWindowHint)
            self.setAttribute(QtCore.Qt.WA_ShowWithoutActivating, True)
            import UsinixUI as UI
            self.nome = nome
            self.setObjectName("UsinixUI")
            self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
            self.setAttribute(QtCore.Qt.WA_DeleteOnClose, True)
            self.setStyleSheet(UI.qss() + UI.tema("#UsinixUI { background: palette(window); border: 1px solid "
                                                  "#C9D2DC; border-left: 4px solid #F7BE00; border-radius: 8px; }"))
            titulo, texto, atalho, wiki = descricao(nome, acao)
            self.wiki = wiki
            lay = QtWidgets.QVBoxLayout(self)
            lay.setContentsMargins(14, 10, 14, 10)
            lay.setSpacing(6)
            self.lb_titulo = QtWidgets.QLabel(titulo)
            self.lb_titulo.setObjectName("UsinixCartaoTitulo")
            lay.addWidget(self.lb_titulo)
            self.lb_texto = QtWidgets.QLabel(texto or "Sem explicação para esta ferramenta.")
            self.lb_texto.setWordWrap(True)
            lay.addWidget(self.lb_texto)
            self.lb_atalho = QtWidgets.QLabel(("Atalho: " + atalho) if atalho else "")
            self.lb_atalho.setObjectName("UsinixSub")
            self.lb_atalho.setVisible(bool(atalho))
            lay.addWidget(self.lb_atalho)
            bts = QtWidgets.QHBoxLayout()
            self.bt_usar = QtWidgets.QPushButton("Usar agora")
            self.bt_usar.setObjectName("UsinixPrimario")
            self.bt_usar.clicked.connect(self.usar)
            bts.addWidget(self.bt_usar)
            self.bt_wiki = QtWidgets.QPushButton("Wiki do FreeCAD")
            self.bt_wiki.setToolTip("Página desta ferramenta no wiki do FreeCAD (em inglês)")
            self.bt_wiki.setVisible(bool(wiki))
            self.bt_wiki.clicked.connect(self.abrir_wiki)
            bts.addWidget(self.bt_wiki)
            bts.addStretch(1)
            fechar = QtWidgets.QPushButton("Fechar")
            fechar.clicked.connect(self.close)
            bts.addWidget(fechar)
            lay.addLayout(bts)
            self.setFixedWidth(420)
            m = lay.contentsMargins()
            for lb in (self.lb_titulo, self.lb_texto):
                lb.setFixedHeight(lb.heightForWidth(420 - m.left() - m.right() - 4))
            try:
                self.bt_usar.setEnabled(bool(FreeCADGui.Command.get(nome).isActive()))
            except Exception:
                pass

        def usar(self):
            self.close()
            FreeCADGui.runCommand(self.nome, 0)

        def abrir_wiki(self):
            if self.wiki:
                QtGui.QDesktopServices.openUrl(QtCore.QUrl(self.wiki))

        def mostrar_em(self, pos):
            self.adjustSize()
            tela = QtGui.QGuiApplication.screenAt(pos) or QtGui.QGuiApplication.primaryScreen()
            r = tela.availableGeometry()
            x = min(max(r.left(), pos.x() + 12), r.right() - self.width())
            y = pos.y() + 18
            if y + self.height() > r.bottom():
                y = pos.y() - self.height() - 12
            self.move(x, y)
            self.show()

        def keyPressEvent(self, ev):
            if ev.key() == QtCore.Qt.Key_Escape:
                self.close()
                return
            super().keyPressEvent(ev)

    def cartao():
        c = _ESTADO.get("cartao")
        return c if c is not None and shiboken.isValid(c) and c.isVisible() else None

    def ajuda_em(pos_global):
        """F1 nesse ponto da tela: mostra o cartão da ferramenta, se houver uma. Devolve o cartão ou None."""
        w = QtWidgets.QApplication.widgetAt(pos_global)
        a = acao_sob(w, pos_global)
        nome = comando_da_acao(a)
        if not nome:
            return None
        c = cartao()
        if c is not None:
            c.close()
        c = _ESTADO["cartao"] = Cartao(nome, a)
        c.mostrar_em(pos_global)
        return c

    class _Filtro(QtCore.QObject):
        def eventFilter(self, obj, ev):
            if ev.type() == QtCore.QEvent.ShortcutOverride and ev.key() == QtCore.Qt.Key_F1 and \
                    ev.modifiers() == QtCore.Qt.NoModifier:
                # o F1 é atalho da ajuda do FreeCAD: sobre um botão, fica com a tecla (vem o KeyPress)
                try:
                    w = QtWidgets.QApplication.widgetAt(QtGui.QCursor.pos())
                    if comando_da_acao(acao_sob(w, QtGui.QCursor.pos())):
                        ev.accept()
                        return True
                except Exception:
                    pass
                return False
            if ev.type() == QtCore.QEvent.KeyPress and ev.key() == QtCore.Qt.Key_F1 and \
                    ev.modifiers() == QtCore.Qt.NoModifier:
                try:
                    if ajuda_em(QtGui.QCursor.pos()) is not None:
                        return True
                except Exception as ex:
                    FreeCAD.Console.PrintLog("Usinix: F1: %s\n" % ex)
            elif ev.type() == QtCore.QEvent.MouseButtonPress:
                c = cartao()
                if c is not None and isinstance(obj, QtWidgets.QWidget) and obj.window() is not c:
                    c.close()
            return False

    def instalar():
        if _ESTADO.get("filtro") is None:
            _ESTADO["filtro"] = _Filtro()
            QtWidgets.QApplication.instance().installEventFilter(_ESTADO["filtro"])
