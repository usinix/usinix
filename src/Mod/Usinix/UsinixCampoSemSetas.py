# SPDX-License-Identifier: LGPL-2.1-or-later
# Usinix - campo numérico sem setas volta a mostrar o número (defeito do Qt 6.11).
"""No Qt 6.11 (base FreeCAD 26.3), um campo numérico sem setas (QAbstractSpinBox.NoButtons) com folha de estilo
fica com a caixa de texto de 1 pixel de largura: o valor está lá, mas não aparece. Na 1.33.0 a Espessura da Casca
saiu em branco, e o mesmo vale para todos os campos dos painéis do Usinix e para os campos de medida que o
FreeCAD põe na vista do esboço. Sem folha de estilo o Qt calcula certo; com qualquer regra de spin box, não.

Com setas, a largura sai certa. Por isso o campo sem setas passa a ter setas, escondidas pela folha de estilo
(largura zero): fica igual ao que era, com o número visível. As setas do teclado continuam funcionando."""

from PySide import QtCore, QtWidgets

PROPRIEDADE = "usinixSemSetas"
QSS = """
QAbstractSpinBox[usinixSemSetas="true"]::up-button, QAbstractSpinBox[usinixSemSetas="true"]::down-button {
    subcontrol-origin: padding; width: 0px; height: 0px; border: none; margin: 0px; padding: 0px;
    background: transparent; }
QAbstractSpinBox[usinixSemSetas="true"]::up-arrow, QAbstractSpinBox[usinixSemSetas="true"]::down-arrow {
    image: none; width: 0px; height: 0px; }
"""

_ESTADO = {"filtro": None}


def corrigir(campo):
    """Troca "sem setas" por setas escondidas. Devolve True se mudou o campo."""
    if not isinstance(campo, QtWidgets.QAbstractSpinBox):
        return False
    if campo.buttonSymbols() != QtWidgets.QAbstractSpinBox.NoButtons:
        return False
    campo.setProperty(PROPRIEDADE, True)
    campo.setButtonSymbols(QtWidgets.QAbstractSpinBox.UpDownArrows)
    # a folha de estilo própria do campo (se houver) também esconde as setas
    proprio = campo.styleSheet() or ""
    if PROPRIEDADE not in proprio:
        campo.setStyleSheet(proprio + "\n" + QSS)
    estilo = campo.style()
    estilo.unpolish(campo)
    estilo.polish(campo)
    campo.updateGeometry()
    return True


class _Filtro(QtCore.QObject):
    def eventFilter(self, obj, ev):
        tipo = ev.type()
        if tipo in (QtCore.QEvent.Polish, QtCore.QEvent.Show):
            try:
                if isinstance(obj, QtWidgets.QAbstractSpinBox):
                    corrigir(obj)
            except Exception:
                pass
        return False


def instalar():
    if _ESTADO["filtro"] is not None:
        return
    app = QtWidgets.QApplication.instance()
    if app is None:
        return
    f = _Filtro(app)
    app.installEventFilter(f)
    _ESTADO["filtro"] = f
    for w in app.allWidgets():
        try:
            corrigir(w)
        except Exception:
            pass
