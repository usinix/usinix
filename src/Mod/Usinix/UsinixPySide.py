# SPDX-License-Identifier: LGPL-2.1-or-later
"""Contorna defeitos do PySide 6.11 que derrubavam o programa de vez em quando, sempre no mesmo lugar
(Shiboken::BindingManager::releaseWrapper, sem nenhum código Python rodando).

1. Layouts
Juntar a um layout um sub-layout que já tem conteúdo (pai.addLayout(filho)) faz o PySide criar um invólucro Python
para cada QLayoutItem do filho. Esses itens não são QObject: quando o Qt os apaga, o PySide não fica sabendo e guarda o
endereço antigo. Um componente novo criado no mesmo endereço fica com o registro trocado, e o programa cai bem depois,
ao apagar um painel qualquer (Shiboken::BindingManager::releaseWrapper). Corrigido no PySide 6.12 (PYSIDE-3469).

Aqui o registro dos itens é descartado logo depois de juntar. Os componentes dentro deles não são afetados.

2. Apagar depois
Ao apagar um componente, o PySide solta a última referência de cada filho (Shiboken::Object::destroy) e, em alguns
casos, continua usando o objeto que acabou de liberar: leitura nula e queda. Visto nos grupos da faixa ao entrar e sair
do esboço (uma vez a cada 20 a 160 peças). Com deleteLater() dá para evitar: aqui o componente e todos os filhos ficam
seguros até o Qt terminar de apagar, e só depois são soltos."""

from PySide import QtCore, QtWidgets

try:
    import PySide6
    import shiboken6
    VERSAO = tuple(int(x) for x in PySide6.__version__.split(".")[:2])
except Exception:
    shiboken6 = None
    VERSAO = (0, 0)

_estado = {"instalado": False}
_apagando = []          # [(componente, filhos)] com deleteLater() pedido, até o Qt apagar


def precisa():
    return shiboken6 is not None and VERSAO < (6, 12)


def soltar_itens(layout):
    """Descarta os invólucros dos itens de um layout (e dos sub-layouts). Os componentes continuam válidos."""
    for i in range(layout.count()):
        item = layout.itemAt(i)
        if isinstance(item, QtWidgets.QLayout):
            soltar_itens(item)
        elif item is not None:
            shiboken6.invalidate(item)


def _corrigir(classe, nome, posicao):
    original = getattr(classe, nome)

    def juntar(self, *args, **kw):
        res = original(self, *args, **kw)
        filho = args[posicao] if len(args) > posicao else next(
            (v for v in kw.values() if isinstance(v, QtWidgets.QLayout)), None)
        if filho is not None and filho.count():
            soltar_itens(filho)
        return res
    juntar.__name__ = nome
    setattr(classe, nome, juntar)


def _segurar_ate_apagar():
    original = QtCore.QObject.deleteLater

    def deleteLater(self):
        # solta os que o Qt já apagou (são poucos: os pedidos desde a última vez)
        _apagando[:] = [par for par in _apagando if shiboken6.isValid(par[0])]
        if not any(par[0] is self for par in _apagando):
            # os filhos também: é a última referência de um deles, solta no meio da exclusão, que derruba
            _apagando.append((self, self.findChildren(QtCore.QObject)))
        original(self)
    QtCore.QObject.deleteLater = deleteLater


def instalar():
    """Uma vez por sessão, antes de montar qualquer tela."""
    if _estado["instalado"] or not precisa():
        return False
    _estado["instalado"] = True
    _corrigir(QtWidgets.QBoxLayout, "addLayout", 0)
    _corrigir(QtWidgets.QBoxLayout, "insertLayout", 1)
    _corrigir(QtWidgets.QGridLayout, "addLayout", 0)
    _segurar_ate_apagar()
    return True
