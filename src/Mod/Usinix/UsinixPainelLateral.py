# SPDX-License-Identifier: LGPL-2.1-or-later
"""Painel lateral único do Usinix.

Um painel só à esquerda, com as abas no alto:

    Árvore | Propriedades | <comando ativo>

- Árvore e Propriedades são os painéis "Tree view" e "Property view" do FreeCAD (o Init.py liga os
  dois e desliga o "Modelo", que juntava árvore e propriedades num quadro só).
- A aba do comando (o painel "Tasks") só existe enquanto um comando está aberto: chega com o nome
  do que está sendo editado ("Esboço002", "Extrusão") e some quando ele é concluído ou cancelado,
  devolvendo a aba que estava à frente.
- Sem barra de título em cima de cada painel: a aba é o cabeçalho.

A preferência PainelLateralUnico (Mod/Usinix) desligada devolve o arranjo do FreeCAD na próxima
abertura.
"""

import time

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui, QtWidgets

PARAM_PATH = "User parameter:BaseApp/Preferences/Mod/Usinix"

ARVORE = "Tree view"
PROPRIEDADES = "Property view"
TAREFA = "Tasks"
APARENCIA = "UsinixAparencia"
ORDEM = (ARVORE, PROPRIEDADES, APARENCIA, TAREFA)
# Painéis do Usinix que viram abas do painel lateral enquanto estão abertos (com × para fechar)
EXTRAS = {
    "UsinixAssistenteEstrutura": ("Estrutura", "estrutura"),
    "UsinixAssistenteFEM": ("Simulação", "simulacao"),
    "UsinixTutorial": ("Tutorial", "tutorial"),
    "UsinixGuiaMigracao": ("Migração", "migracao"),
    "UsinixReguaHistorico": ("Histórico", "historico"),
}
TITULOS = {ARVORE: "Árvore", PROPRIEDADES: "Propriedades", APARENCIA: "Aparência", TAREFA: "Comando"}
LARGURA_TITULO = 18          # caracteres na aba do comando
# achado 63: o painel abria com uns 145 px e cortava o comando (na Extrusão sumiam a Altura e o "Remover
# material"; na escolha do plano os nomes saíam truncados). Com 340 px o painel da Extrusão aparece inteiro.
LARGURA_COMANDO = 340        # px: largura com que o painel fica quando um comando abre
LARGURA_MAXIMA_COMANDO = 460 # px: até onde ele alarga quando as opções não cabem
LARGURA_MINIMA = 250         # px: abaixo disso o painel não estreita (nem arrastando a borda)

# Ícones das abas (mesmo traço dos quadros do painel: 24 × 24, linha 1,8)
_SVG = {
    ARVORE: '<path d="M4 5h6M4 12h6M4 19h6M10 5v14M14 8h6M14 16h6"/>',
    PROPRIEDADES: '<path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/>'
                  '<circle cx="10" cy="17" r="2"/>',
    TAREFA: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13 7l4 4"/>',
    "estrutura": '<path d="M4 20V6h16v14M12 6v14M2 20h20"/>',
    "simulacao": '<path d="M3 17c3-6 6-6 9 0s6 6 9 0"/><path d="M3 7h18"/>',
    "tutorial": '<path d="M4 5c3-1 6-1 8 1 2-2 5-2 8-1v14c-3-1-6-1-8 1-2-2-5-2-8-1z"/><path d="M12 6v14"/>',
    "migracao": '<path d="M4 7h12M12 3l4 4-4 4M20 17H8M12 13l-4 4 4 4"/>',
    "historico": '<path d="M4 12a8 8 0 1 0 3-6.2"/><path d="M4 4v4h4M12 8v4l3 2"/>',
    APARENCIA: '<path d="M12 3a9 9 0 1 0 0 18c1.2 0 1.6-.9 1.2-1.8-.5-1 .2-2.2 1.3-2.2H17a4 4 0 0 0 4-4'
               'c0-5.5-4-10-9-10z"/><circle cx="7.5" cy="11" r="1.2"/><circle cx="11" cy="7" r="1.2"/>'
               '<circle cx="16" cy="8.5" r="1.2"/>',
}

_estado = {"juntou": False, "ativa": None, "antes": None, "titulo": None, "estilo": None, "reais": {},
          "compacto": None}


def _params():
    return FreeCAD.ParamGet(PARAM_PATH)


def ligado():
    return _params().GetBool("PainelLateralUnico", True)


def direita():
    """Propriedades num painel próprio, do lado direito da tela (fora das abas da árvore)."""
    return _params().GetBool("PropriedadesADireita", False)


def transparente():
    """Árvore transparente, por cima da vista 3D (modo sobreposto do FreeCAD)."""
    return _params().GetBool("ArvoreTransparente", False)


def sobreposto(d):
    """True se o painel está no modo sobreposto (por cima da vista 3D), fora da área de painéis."""
    if d is None:
        return False
    w = d.parentWidget()
    while w is not None:
        if w.metaObject().className() == "Gui::OverlayTabWidget":
            return True
        w = w.parentWidget()
    return False


def _grupo_da_tela(d):
    """O quadro sobreposto (Gui::OverlayTabWidget) que contém o painel, ou None."""
    w = d.parentWidget() if d is not None else None
    while w is not None:
        if w.metaObject().className() == "Gui::OverlayTabWidget":
            return w
        w = w.parentWidget()
    return None


def nas_abas(ds):
    """Painéis que formam as abas da esquerda, na ordem (sem a árvore sobreposta nem as propriedades à direita)."""
    saida = []
    for nome in ORDEM:
        d = ds.get(nome)
        if d is None:
            continue
        if nome == ARVORE and (transparente() or sobreposto(d)):
            continue
        if nome == PROPRIEDADES and direita():
            continue
        saida.append(d)
    return saida


def _escuro():
    try:
        import UsinixEstilo
        return UsinixEstilo.escuro()
    except Exception:
        return False


def icone(nome, cor=None):
    """Ícone de traço desenhado a partir do SVG (fica nítido em qualquer escala de tela)."""
    from PySide import QtSvg
    cor = cor or ("#C9D3DD" if _escuro() else "#003A70")
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{}" '
           'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{}</svg>').format(cor, _SVG[nome])
    r = QtSvg.QSvgRenderer(QtCore.QByteArray(svg.encode("utf-8")))
    ic = QtGui.QIcon()
    for lado in (16, 18, 24, 32, 48):
        pm = QtGui.QPixmap(lado, lado)
        pm.fill(QtCore.Qt.transparent)
        p = QtGui.QPainter(pm)
        r.render(p)
        p.end()
        ic.addPixmap(pm)
    return ic


def docks(mw=None):
    """{nome: QDockWidget} dos três painéis (os que existirem)."""
    mw = mw or FreeCADGui.getMainWindow()
    if mw is None:
        return {}
    achados = {}
    for d in mw.findChildren(QtWidgets.QDockWidget):
        if (d.objectName() in ORDEM or d.objectName() in EXTRAS) and d.objectName() not in achados:
            achados[d.objectName()] = d
    return achados


def _ptr(w):
    try:
        import shiboken6 as shiboken
    except ImportError:  # pragma: no cover
        import shiboken2 as shiboken
    return shiboken.getCppPointer(w)[0]


def _mapa(ds):
    """{endereço do painel: nome} (o Qt guarda o endereço do painel em cada aba)."""
    return {_ptr(d): n for n, d in ds.items()}


def barra_de_abas(mw=None):
    """A barra de abas (QTabBar da janela principal) que tem a aba Árvore."""
    mw = mw or FreeCADGui.getMainWindow()
    if mw is None:
        return None
    ds = docks(mw)
    mapa = _mapa(ds)
    achadas = []
    for d in nas_abas(ds):
        alvo = _ptr(d)
        for bar in mw.findChildren(QtWidgets.QTabBar):
            if bar.parent() is mw and any(bar.tabData(i) == alvo for i in range(bar.count())):
                achadas.append(bar)
        if achadas:
            # depois da árvore transparente o Qt deixa para trás uma barra antiga, escondida atrás da nova e com as
            # mesmas abas, no mesmo lugar: vale a que confere com os painéis juntos, está à vista e, entre
            # iguais, a mais nova (a que o Qt continua usando)
            juntos = {n for n, x in ds.items() if x is d or x in mw.tabifiedDockWidgets(d)}

            def nota(i_bar):
                i_ordem, bar = i_bar
                nomes = {mapa.get(bar.tabData(i)) for i in range(bar.count())} - {None}
                return (nomes <= juntos, not bar.visibleRegion().isEmpty(), i_ordem)
            return max(enumerate(achadas), key=nota)[1]
    return None


def dock_da_aba(bar, i, ds=None):
    """Nome do painel (ARVORE, PROPRIEDADES…) da aba i."""
    return _mapa(ds or docks()).get(bar.tabData(i))


def titulo_real(nome):
    if nome in EXTRAS:
        return EXTRAS[nome][0]
    return _estado["reais"].get(nome) or TITULOS.get(nome, nome)


def abas():
    """[(painel, título)] na ordem das abas (título completo, mesmo quando a aba mostra só o ícone)."""
    bar = barra_de_abas()
    if bar is None:
        return []
    ds = docks()
    out = []
    for i in range(bar.count()):
        n = dock_da_aba(bar, i, ds)
        out.append((n, titulo_real(n) if n else bar.tabText(i)))
    return out


def aba_atual():
    bar = barra_de_abas()
    if bar is None or bar.currentIndex() < 0:
        return None
    return dock_da_aba(bar, bar.currentIndex())


# ---------------------------------------------------------------- título da aba do comando
def _cabecalhos_da_tarefa(dock):
    """(texto, ícone) dos cabeçalhos dos quadros do painel de tarefas, na ordem em que aparecem."""
    saida = []
    for w in dock.findChildren(QtWidgets.QWidget, "UsinixUI"):
        t = w.property("usinix_titulo")
        if t and w.isVisibleTo(dock):
            saida.append((str(t), w.windowIcon()))        # painel em cartões que dá o próprio nome
    for w in dock.findChildren(QtWidgets.QWidget, "UsinixPainel"):
        if w.isVisibleTo(dock) and w.windowTitle():
            saida.append((w.windowTitle(), w.windowIcon()))       # painel Usinix: o título dele
    escondidos = []
    for b in dock.findChildren(QtWidgets.QToolButton):
        if b.property("class") == "header" and b.text():
            (saida if b.isVisibleTo(dock) else escondidos).append((b.text(), b.icon()))
    # quadro do FreeCAD escondido atrás dos cartões do Usinix: o título dele ainda nomeia o comando
    return saida or escondidos


def titulo_do_comando(dock=None):
    """Nome curto do que está aberto no painel de tarefas e o ícone dele."""
    if dock is not None:
        for w in dock.findChildren(QtWidgets.QWidget, "UsinixUI"):
            t = w.property("usinix_titulo")
            if t and w.isVisibleTo(dock):
                return _curto(str(t)), None
    try:
        gdoc = FreeCADGui.ActiveDocument
        vp = gdoc.getInEdit() if gdoc else None
    except Exception:
        vp = None
    if vp is not None:
        try:
            obj = vp.Object
            texto = obj.Label
            ic = vp.Icon if hasattr(vp, "Icon") else None
            return _curto(texto), ic
        except Exception:
            pass
    if dock is not None:
        cab = _cabecalhos_da_tarefa(dock)
        if cab:
            return _curto(cab[0][0]), cab[0][1]
    return TITULOS[TAREFA], None


def _curto(texto):
    texto = " ".join(str(texto).split())
    return texto if len(texto) <= LARGURA_TITULO else texto[:LARGURA_TITULO - 1].rstrip() + "…"


# ---------------------------------------------------------------- aparência
def estilo_abas():
    esc = _escuro()
    fundo = "#161A20" if esc else "#F5F8FC"
    texto = "#9AA7B4" if esc else "#5B6876"
    ativo = "#E6EEF7" if esc else "#003A70"
    hover = "#222A33" if esc else "#EAF0F6"
    linha = "#2E3742" if esc else "#DCE4EC"
    return (
        "QTabBar {{ background: {fundo}; border: 0; border-bottom: 1px solid {linha}; }}"
        "QTabBar::tab, QTabBar::tab:top {{ background: transparent; color: {texto}; border: 0;"
        " border-bottom: 3px solid transparent; padding: 7px 10px 5px 8px; margin: 0; min-width: 22px;"
        " font-weight: 500; }}"
        "QTabBar::tab:selected, QTabBar::tab:top:selected {{ color: {ativo}; border-bottom: 3px solid #F7BE00;"
        " background: transparent; font-weight: 600; }}"
        "QTabBar::tab:!selected:hover, QTabBar::tab:top:!selected:hover {{ color: {ativo}; background: {hover}; }}"
    ).format(fundo=fundo, texto=texto, ativo=ativo, hover=hover, linha=linha)


def _barra_titulo(d):
    """A barra de título do painel, ou None. (O PySide às vezes devolve um objeto de outro tipo no mesmo
    endereço de um widget já apagado; aí se trata como sem barra.)"""
    try:
        w = d.titleBarWidget()
    except Exception:
        return None
    return w if isinstance(w, QtWidgets.QWidget) else None


def _sem_titulo(d):
    """Tira a barra de título do painel (a aba já diz o que ele é)."""
    if not _params().GetBool("PainelSemTitulo", True):
        return
    atual = _barra_titulo(d)
    if atual is not None and atual.objectName() == "UsinixSemTitulo":
        return
    vazio = QtWidgets.QWidget(d)
    vazio.setObjectName("UsinixSemTitulo")
    vazio.setFixedHeight(0)
    d.setTitleBarWidget(vazio)
    if atual is not None:
        atual.hide()
        atual.deleteLater()


def _com_titulo(d, titulo):
    tb = _barra_titulo(d)
    if tb is not None and tb.objectName() in ("UsinixSemTitulo", "UsinixCabecalho"):
        d.setTitleBarWidget(None)
        tb.deleteLater()
    if titulo and d.windowTitle() != titulo:
        d.setWindowTitle(titulo)


def juntar_de_novo():
    """Volta Árvore, Propriedades, Aparência e Comando para o painel lateral, em abas, à esquerda."""
    mw = FreeCADGui.getMainWindow()
    ds = docks(mw)
    for d in ds.values():
        if d.isFloating():
            d.setFloating(False)
    _estado["juntou"] = False
    for nome in (ARVORE, PROPRIEDADES):
        if ds.get(nome) is not None:
            ds[nome].show()
    if not direita() and ds.get(PROPRIEDADES) is not None and \
            mw.dockWidgetArea(ds[PROPRIEDADES]) == QtCore.Qt.RightDockWidgetArea:
        mw.addDockWidget(QtCore.Qt.LeftDockWidgetArea, ds[PROPRIEDADES])
    _juntar(mw, ds)
    for n, d in ds.items():
        _sem_titulo(d)
    organizar()
    return True


def _nomear(ds):
    for nome in (ARVORE, PROPRIEDADES, APARENCIA):
        d = ds.get(nome)
        if d is not None and _estado["reais"].get(nome) != TITULOS[nome]:
            _estado["reais"][nome] = TITULOS[nome]
            d.setWindowIcon(icone(nome))


def _titulos(bar, ds):
    """Com espaço, todas as abas com ícone e nome; sem espaço, só a aba aberta mostra o nome
    (as outras ficam só com o ícone; o nome aparece ao parar o mouse em cima)."""
    fm = bar.fontMetrics()
    visiveis = []
    for i in range(bar.count()):
        n = dock_da_aba(bar, i, ds)
        if n:
            visiveis.append(n)
    largura = max(bar.width(), max((d.width() for d in nas_abas(ds)), default=0))
    precisa = sum(fm.horizontalAdvance(titulo_real(n)) + 18 + 34 for n in visiveis) * 1.08
    compacto = _params().GetBool("AbasCompactas", True) and precisa > largura
    _estado["compacto"] = compacto
    atual = aba_atual()
    for n, d in ds.items():
        quer = titulo_real(n) if (not compacto or n == atual or n not in visiveis) else ""
        if d.windowTitle() != quer:
            d.setWindowTitle(quer)
        act = d.toggleViewAction()
        if act is not None and act.text() != titulo_real(n):
            act.setText(titulo_real(n))       # o menu Vista → Painéis continua com o nome
    for i in range(bar.count()):
        n = dock_da_aba(bar, i, ds)
        if n and bar.tabToolTip(i) != titulo_real(n):
            bar.setTabToolTip(i, titulo_real(n))


def _icones_das_abas(bar, ds):
    for i in range(bar.count()):
        nome = dock_da_aba(bar, i, ds)
        if nome in EXTRAS:
            if bar.tabIcon(i).cacheKey() != _estado.get("ic_" + nome, -1):
                bar.setTabIcon(i, icone(EXTRAS[nome][1]))
                _estado["ic_" + nome] = bar.tabIcon(i).cacheKey()
            continue
        if nome in (ARVORE, PROPRIEDADES, APARENCIA):
            if bar.tabIcon(i).cacheKey() != _estado.get("ic_" + nome, -1):
                bar.setTabIcon(i, icone(nome))
                _estado["ic_" + nome] = bar.tabIcon(i).cacheKey()
        elif nome == TAREFA and _estado.get("ic_tarefa") is not None:
            if bar.tabIcon(i).cacheKey() != _estado.get("ic_tarefa_key", -1):
                bar.setTabIcon(i, _estado["ic_tarefa"])
                _estado["ic_tarefa_key"] = bar.tabIcon(i).cacheKey()


class _ComCabecalho(QtWidgets.QWidget):
    """Cabeçalho + conteúdo original; o que não for do cabeçalho vai para o conteúdo
    (quem fazia dock.widget().atualizar() continua funcionando)."""

    def __getattr__(self, nome):
        conteudo = self.__dict__.get("conteudo")
        if conteudo is None:
            raise AttributeError(nome)
        return getattr(conteudo, nome)


def _cabecalho(dock, nome):
    """Faixa no topo do painel extra: ícone, nome e × para fechar (a aba não tem barra de título).

    (Botões dentro da própria aba derrubam o Qt: a barra de abas dos painéis é interna da janela.)"""
    atual = dock.widget()
    if not isinstance(atual, QtWidgets.QWidget) or atual.objectName() == "UsinixComCabecalho":
        return
    caixa = _ComCabecalho()
    caixa.setObjectName("UsinixComCabecalho")
    v = QtWidgets.QVBoxLayout(caixa)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(0)
    faixa = QtWidgets.QFrame()
    faixa.setObjectName("UsinixCabecalhoExtra")
    faixa.setAttribute(QtCore.Qt.WA_StyledBackground, True)
    esc = _escuro()
    faixa.setStyleSheet("#UsinixCabecalhoExtra {{ background: {}; border-bottom: 1px solid {}; }}"
                        "#UsinixCabecalhoExtra QLabel {{ background: transparent; color: {}; font-weight: 600; }}"
                        "#UsinixCabecalhoExtra QToolButton {{ border: 0; background: transparent; color: #9AA7B4;"
                        " font-weight: 700; font-size: 12pt; padding: 0 4px; }}"
                        "#UsinixCabecalhoExtra QToolButton:hover {{ color: #A33A2B; }}".format(
                            "#1F252D" if esc else "#FFFFFF", "#2E3742" if esc else "#DCE4EC",
                            "#E6EEF7" if esc else "#003A70"))
    h = QtWidgets.QHBoxLayout(faixa)
    h.setContentsMargins(12, 6, 6, 6)
    h.setSpacing(8)
    ic = QtWidgets.QLabel()
    ic.setPixmap(icone(EXTRAS[nome][1]).pixmap(18, 18))
    h.addWidget(ic)
    tt = QtWidgets.QLabel(dock.windowTitle() or EXTRAS[nome][0])
    tt.setObjectName("UsinixCabecalhoTitulo")
    h.addWidget(tt, 1)
    x = QtWidgets.QToolButton()
    x.setText("×")
    x.setToolTip("Fechar")
    x.setCursor(QtCore.Qt.PointingHandCursor)
    x.clicked.connect(dock.close)
    h.addWidget(x)
    v.addWidget(faixa)
    atual.setParent(caixa)
    v.addWidget(atual, 1)
    dock.setWidget(caixa)
    caixa.fechar = x
    caixa.conteudo = atual


def conteudo(dock):
    """O widget original de um painel extra (por dentro do cabeçalho, se houver)."""
    w = dock.widget()
    return getattr(w, "conteudo", w)


def acomodar(dock):
    """Painel do Usinix (assistente, tutorial, guia, histórico) vira aba do painel lateral, à frente."""
    if not ligado() or dock is None:
        return False
    mw = FreeCADGui.getMainWindow()
    ds = docks(mw)
    if ARVORE not in ds or dock.isFloating():
        return False
    area = QtCore.Qt.LeftDockWidgetArea
    if mw.dockWidgetArea(dock) != area:
        mw.addDockWidget(area, dock)
    grupo = [d for d in nas_abas(ds) if d is not dock and not d.isFloating()
             and mw.dockWidgetArea(d) == area and (d.isVisible() or d is not ds.get(TAREFA))]
    if grupo and dock not in mw.tabifiedDockWidgets(grupo[0]):
        mw.tabifyDockWidget(grupo[-1], dock)
    nome = dock.objectName()
    if nome in EXTRAS:
        _cabecalho(dock, nome)
    _sem_titulo(dock)
    if dock.minimumWidth() > 300:
        dock.setMinimumWidth(300)
    dock.show()
    dock.raise_()
    _estado.setdefault("acomodados", set()).add(dock.objectName())
    return True


def _acomodar_extras(ds):
    for nome in EXTRAS:
        d = ds.get(nome)
        if d is None or d.isFloating() or not d.isVisible():
            continue
        tb = _barra_titulo(d)
        if tb is None or tb.objectName() != "UsinixSemTitulo":
            acomodar(d)


def _estilizar(bar):
    css = estilo_abas()
    if bar.styleSheet() != css:
        bar.setStyleSheet(css)
    if bar.iconSize() != QtCore.QSize(18, 18):
        bar.setIconSize(QtCore.QSize(18, 18))
    if bar.elideMode() != QtCore.Qt.ElideRight:
        bar.setElideMode(QtCore.Qt.ElideRight)


# ---------------------------------------------------------------- arranjo
def _juntar(mw, ds):
    """Uma vez por sessão: os painéis em abas, à esquerda, na ordem Árvore | Propriedades | comando.
    Com as propriedades à direita elas ficam num painel próprio desse lado; com a árvore transparente ela fica
    por cima da vista 3D (o FreeCAD guarda esse modo e o refaz ao abrir)."""
    arv, prop, apar, tar = ds.get(ARVORE), ds.get(PROPRIEDADES), ds.get(APARENCIA), ds.get(TAREFA)
    if arv is None or prop is None:
        return
    if any(d is not None and d.isFloating() for d in (arv, prop, apar, tar)):
        _estado["juntou"] = True      # o usuário soltou um painel: respeita
        return
    _estado["juntou"] = True
    area = QtCore.Qt.LeftDockWidgetArea
    mw.setTabPosition(area, QtWidgets.QTabWidget.North)
    grupo = nas_abas(ds)
    for d in grupo:
        if mw.dockWidgetArea(d) != area:
            mw.addDockWidget(area, d)
    if direita() and not sobreposto(prop):
        _para_direita(mw, prop)
    if grupo:
        primeiro = grupo[0]
        anterior = primeiro
        for d in grupo[1:]:
            if d not in mw.tabifiedDockWidgets(primeiro):
                mw.tabifyDockWidget(anterior, d)
            anterior = d
        if tar in grupo and tar.isVisible() and _comando_aberto():
            tar.raise_()           # trocou o arranjo com uma ferramenta aberta: as opções dela continuam na frente
        elif primeiro.isVisible() and primeiro is not tar:
            primeiro.raise_()      # começa pela árvore
    if transparente() and not sobreposto(arv) and _estado.get("tentativas_transp", 0) < 3:
        QtCore.QTimer.singleShot(0, lambda: ligar_transparencia(True))
    garantir_largura(mw, ds, LARGURA_MINIMA)


def _comando_aberto():
    try:
        return bool(FreeCADGui.Control.activeDialog())
    except Exception:
        return False


def _refazer_abas(mw, ds):
    """Painel da esquerda que perdeu o encaixe volta para as abas. Antes isso só era feito uma vez por sessão: se o
    encaixe se desfazia, a ferramenta abria espremida embaixo da Árvore até reiniciar. (O lugar dos painéis se
    escolhe nas preferências; painel solto da janela continua solto.)"""
    if QtWidgets.QApplication.mouseButtons():
        return False
    esq = [d for d in nas_abas(ds) if d.isVisible() and not d.isFloating() and not sobreposto(d)
           and mw.dockWidgetArea(d) == QtCore.Qt.LeftDockWidgetArea]
    if len(esq) < 2:
        return False
    juntos = mw.tabifiedDockWidgets(esq[0])
    fora = [d for d in esq[1:] if d not in juntos]
    if not fora:
        return False
    for d in fora:
        mw.tabifyDockWidget(esq[0], d)
    tar = ds.get(TAREFA)
    (tar if tar in esq and _comando_aberto() else esq[0]).raise_()
    return True


def largura_do_comando(tar):
    """Largura para as opções da ferramenta caberem sem cortar os textos (até LARGURA_MAXIMA_COMANDO)."""
    alvo = LARGURA_COMANDO
    for sa in tar.findChildren(QtWidgets.QScrollArea):
        w = sa.widget()
        if w is not None and sa.isVisible():
            alvo = max(alvo, w.minimumSizeHint().width() + sa.verticalScrollBar().sizeHint().width() + 6)
    return min(alvo, LARGURA_MAXIMA_COMANDO)


def garantir_largura(mw=None, ds=None, alvo=LARGURA_COMANDO):
    """Painel lateral (à esquerda, em abas) com largura mínima e, se estiver mais estreito que `alvo`, alargado
    até ele. Devolve a largura final (ou None se não há painel na lateral)."""
    mw = mw or FreeCADGui.getMainWindow()
    if mw is None:
        return None
    ds = ds if ds is not None else docks(mw)
    area = QtCore.Qt.LeftDockWidgetArea
    grupo = [d for d in nas_abas(ds) if not d.isFloating() and mw.dockWidgetArea(d) == area
             and not sobreposto(d)]
    if not grupo:
        return None
    for d in grupo:
        if d.minimumWidth() < LARGURA_MINIMA:
            d.setMinimumWidth(LARGURA_MINIMA)
    visiveis = [d for d in grupo if d.isVisible()] or grupo
    # a aba da frente (as de trás contam como "visíveis" para o Qt, mas o resizeDocks nelas não pega)
    frente = next((d for d in visiveis if not d.visibleRegion().isEmpty()), visiveis[0])
    if frente.width() < alvo and mw.width() >= 2.5 * alvo:
        try:
            mw.resizeDocks([frente], [alvo], QtCore.Qt.Horizontal)
        except Exception:
            pass
    return frente.width()


def _para_direita(mw, prop):
    if mw.dockWidgetArea(prop) != QtCore.Qt.RightDockWidgetArea or prop in mw.tabifiedDockWidgets(prop):
        mw.addDockWidget(QtCore.Qt.RightDockWidgetArea, prop)
    prop.show()
    try:
        mw.resizeDocks([prop], [max(300, prop.width())], QtCore.Qt.Horizontal)
    except Exception:
        pass


def _ponto_livre(w):
    """Um ponto (global) em cima do painel w que não esteja coberto por outra janela (as preferências, por
    exemplo), ou None."""
    r = w.rect()
    for fy in (0.5, 0.3, 0.7, 0.15, 0.85):
        for fx in (0.5, 0.25, 0.75, 0.1, 0.9):
            pt = w.mapToGlobal(QtCore.QPoint(int(r.width() * fx), int(r.height() * fy)))
            achado = QtWidgets.QApplication.widgetAt(pt)
            if achado is not None and (achado is w or w.isAncestorOf(achado)):
                return pt
    return None


def _apertar_cursor_em(w, comando):
    """Os comandos de painel sobreposto do FreeCAD agem no painel debaixo do cursor (ou no que tem o foco):
    leva o cursor até um ponto livre do painel por um instante, roda o comando e devolve o cursor.
    Devolve False se não achou como apontar para o painel."""
    QtWidgets.QApplication.processEvents()
    antes = QtGui.QCursor.pos()
    pt = _ponto_livre(w)
    if pt is None:
        return False
    try:
        QtGui.QCursor.setPos(pt)
        for _i in range(20):
            if (QtGui.QCursor.pos() - pt).manhattanLength() <= 2:
                break
            QtWidgets.QApplication.processEvents()
            time.sleep(0.01)
        else:
            return False
        FreeCADGui.runCommand(comando, 0)
        return True
    finally:
        QtGui.QCursor.setPos(antes)


def _acao_transparente(grupo):
    for a in grupo.findChildren(QtGui.QAction):
        if a.data() == "OBTN Transparent":
            return a
    return None


def ligar_transparencia(ligar):
    """Árvore por cima da vista 3D com fundo transparente (ligar) ou de volta às abas do painel (desligar)."""
    mw = FreeCADGui.getMainWindow()
    ds = docks(mw)
    arv = ds.get(ARVORE)
    if mw is None or arv is None:
        return False
    if ligar:
        if not sobreposto(arv):
            if not arv.isVisible() and not arv.isFloating() and not arv.toggleViewAction().isChecked():
                return False
            if not arv.isVisible():
                # escondida (tela inicial na frente): faz quando o painel voltar
                _estado["juntou"] = False
                return False
            _estado["tentativas_transp"] = _estado.get("tentativas_transp", 0) + 1
            if arv.isFloating():
                arv.setFloating(False)
            # sozinha (fora das abas), senão o FreeCAD leva junto o grupo todo de abas, até o Comando escondido
            outros = [d for d in mw.tabifiedDockWidgets(arv) if d is not arv]
            mw.addDockWidget(QtCore.Qt.LeftDockWidgetArea, arv)
            for d in outros:
                if d in mw.tabifiedDockWidgets(arv):
                    mw.addDockWidget(mw.dockWidgetArea(d) or QtCore.Qt.LeftDockWidgetArea, d)
            arv.show()
            QtWidgets.QApplication.processEvents()
            _apertar_cursor_em(arv, "Std_DockOverlayToggle")
        grupo = _grupo_da_tela(arv)
        if grupo is None:
            return False
        a = _acao_transparente(grupo)
        if a is not None and not a.isChecked():
            a.trigger()
        _uma_barra_so(arv, grupo)
        return sobreposto(arv)
    if sobreposto(arv):
        _apertar_cursor_em(arv, "Std_DockOverlayToggle")
        QtWidgets.QApplication.processEvents()
    return not sobreposto(arv)


class VeuDaArvore(QtCore.QObject):
    """Véu claro (escuro no tema escuro) atrás das linhas da árvore transparente: os nomes continuam legíveis com a
    peça passando por baixo. Só vai até a última linha; o resto do painel deixa a vista 3D livre."""

    def eventFilter(self, vp, ev):
        if ev.type() == QtCore.QEvent.Paint and vp.testAttribute(QtCore.Qt.WA_NoSystemBackground):
            try:
                t = vp.parentWidget()
                fim, it = 0, t.itemAt(4, vp.height() - 1)
                if it is not None:
                    fim = vp.height()
                else:
                    it = t.topLevelItem(t.topLevelItemCount() - 1)
                    while it is not None:
                        if not it.isHidden():
                            fim = max(fim, t.visualItemRect(it).bottom() + 4)
                        filhos = [it.child(i) for i in range(it.childCount())] if it.isExpanded() else []
                        filhos = [f for f in filhos if not f.isHidden()]
                        it = filhos[-1] if filhos else None
                if fim > 0:
                    p = QtGui.QPainter(vp)
                    p.setClipRegion(ev.region())
                    p.setRenderHint(QtGui.QPainter.Antialiasing)
                    p.setPen(QtCore.Qt.NoPen)
                    p.setBrush(QtGui.QColor(22, 26, 32, 175) if _escuro() else QtGui.QColor(255, 255, 255, 185))
                    p.drawRoundedRect(QtCore.QRect(0, -8, vp.width(), fim + 8), 6, 6)
                    p.end()
            except Exception:
                pass
        return False


class Cabecalho(QtWidgets.QWidget):
    """Cabeçalho de um painel que está fora das abas (árvore transparente, propriedades à direita): o mesmo visual das
    abas do painel lateral, com ícone, nome, traço amarelo e um botão de fechar. Não arrasta nem solta o painel: o
    lugar dele se escolhe nas preferências."""

    ALTURA = 34

    def __init__(self, dock, nome, fechar):
        super().__init__(dock)
        self.setObjectName("UsinixCabecalho")
        self.setFixedHeight(self.ALTURA)
        self.nome = nome
        self.titulo = titulo_real(nome) or ""
        self.fechar = QtWidgets.QToolButton(self)
        self.fechar.setObjectName("UsinixFechar")
        self.fechar.setFixedSize(22, 22)
        self.fechar.setToolTip("Fechar " + self.titulo)
        self.fechar.setCursor(QtCore.Qt.ArrowCursor)
        self.fechar.setStyleSheet("QToolButton { border: 0; padding: 0; background: transparent; }")
        self.fechar.installEventFilter(self)
        self.fechar.clicked.connect(lambda *_a: QtCore.QTimer.singleShot(0, fechar))

    def sizeHint(self):
        return QtCore.QSize(120, self.ALTURA)

    def minimumSizeHint(self):
        return QtCore.QSize(80, self.ALTURA)

    def resizeEvent(self, ev):
        self.fechar.move(self.width() - 28, (self.ALTURA - 22) // 2)

    def eventFilter(self, w, ev):
        if ev.type() == QtCore.QEvent.Paint:
            esc = _escuro()
            p = QtGui.QPainter(w)
            p.setRenderHint(QtGui.QPainter.Antialiasing)
            if w.underMouse():
                p.setPen(QtCore.Qt.NoPen)
                p.setBrush(QtGui.QColor("#222A33" if esc else "#DCE8F5"))
                p.drawRoundedRect(QtCore.QRectF(w.rect()), 5, 5)
            caneta = QtGui.QPen(QtGui.QColor("#9AA7B4" if esc else "#5B6876"), 1.5)
            caneta.setCapStyle(QtCore.Qt.RoundCap)
            p.setPen(caneta)
            p.drawLine(QtCore.QPointF(7, 7), QtCore.QPointF(15, 15))
            p.drawLine(QtCore.QPointF(15, 7), QtCore.QPointF(7, 15))
            p.end()
            return True
        if ev.type() in (QtCore.QEvent.Enter, QtCore.QEvent.Leave):
            w.update()
        return False

    def paintEvent(self, ev):
        esc = _escuro()
        r = QtCore.QRectF(self.rect())
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(QtGui.QColor("#161A20" if esc else "#F5F8FC"))
        solto = sobreposto(self.parentWidget())
        if solto:        # cantos de cima arredondados, como um cartão por cima da vista
            p.drawRoundedRect(r, 6, 6)
            p.drawRect(r.adjusted(0, 8, 0, 0))
        else:
            p.drawRect(r)
        p.fillRect(QtCore.QRectF(0, r.height() - 1, r.width(), 1), QtGui.QColor("#2E3742" if esc else "#DCE4EC"))
        icone(self.nome).paint(p, QtCore.QRect(9, (self.ALTURA - 18) // 2, 18, 18))
        f = QtGui.QFont(self.font())
        f.setWeight(QtGui.QFont.DemiBold)
        p.setFont(f)
        p.setPen(QtGui.QColor("#E6EEF7" if esc else "#003A70"))
        larg = int(r.width()) - 33 - 34
        texto = QtGui.QFontMetrics(f).elidedText(self.titulo, QtCore.Qt.ElideRight, max(larg, 0))
        p.drawText(QtCore.QRect(33, 0, max(larg, 0), self.ALTURA - 2), QtCore.Qt.AlignVCenter | QtCore.Qt.AlignLeft,
                   texto)
        p.fillRect(QtCore.QRectF(6, r.height() - 3, 31 + QtGui.QFontMetrics(f).horizontalAdvance(texto) + 4, 3),
                   QtGui.QColor("#F7BE00"))
        p.end()

    def mousePressEvent(self, ev):
        ev.accept()

    def mouseMoveEvent(self, ev):
        ev.accept()

    def mouseReleaseEvent(self, ev):
        ev.accept()

    def mouseDoubleClickEvent(self, ev):
        ev.accept()


def _cabecalho_proprio(d, nome, fechar):
    """Põe o cabeçalho do Usinix no painel (uma vez)."""
    atual = _barra_titulo(d)
    if atual is not None and atual.objectName() == "UsinixCabecalho":
        return
    novo = Cabecalho(d, nome, fechar)
    d.setTitleBarWidget(novo)
    novo.show()
    if atual is not None:
        atual.hide()
        atual.deleteLater()


def _fechar_propriedades():
    d = docks().get(PROPRIEDADES)
    if d is not None and d.isVisible():
        d.toggleViewAction().trigger()


class BordaDaArvore(QtWidgets.QWidget):
    """Borda da árvore transparente: arrastar muda a largura, como nos outros painéis (a alça pontilhada do FreeCAD
    ficava na barra de título e parecia servir para mover o painel). O FreeCAD é quem muda a largura: os movimentos
    vão para a alça dele, escondida."""

    LARGURA = 5
    FOLGA = 6

    def __init__(self, grupo, alca):
        super().__init__(grupo)
        self.setObjectName("UsinixBordaArvore")
        self.alca = alca
        self.setCursor(QtCore.Qt.SizeHorCursor)
        self.setToolTip("Arraste para mudar a largura")
        self.divisor = grupo.findChild(QtWidgets.QSplitter)
        grupo.installEventFilter(self)
        if self.divisor is not None:
            self.divisor.installEventFilter(self)
        self._encostar()

    def _encostar(self):
        g = self.parentWidget()
        x = 0 if g.objectName() == "OverlayRight" else g.width() - self.LARGURA
        self.setGeometry(x, 0, self.LARGURA, g.height())
        self.raise_()
        if self.divisor is not None and self.divisor.y() != self.FOLGA and self.divisor.x() == 0:
            # sobe para o lugar do cabeçalho do FreeCAD, que ficou com altura zero
            self.divisor.setGeometry(0, self.FOLGA, self.divisor.width(), g.height() - self.FOLGA)

    def eventFilter(self, w, ev):
        if ev.type() in (QtCore.QEvent.Resize, QtCore.QEvent.Move):
            self._encostar()
            if w is self.parentWidget():
                _prender_na_esquerda(w)
        return False

    def paintEvent(self, ev):
        p = QtGui.QPainter(self)
        # quase invisível, mas não de todo: no que é transparente de verdade o FreeCAD passa o clique à vista 3D
        p.fillRect(self.rect(), QtGui.QColor(0, 58, 112, 60 if self.underMouse() else 3))

    def enterEvent(self, ev):
        self.update()

    def leaveEvent(self, ev):
        self.update()

    def mousePressEvent(self, ev):
        ev.accept()

    def mouseReleaseEvent(self, ev):
        ev.accept()

    def mouseMoveEvent(self, ev):
        if ev.buttons() & QtCore.Qt.LeftButton:
            pos = ev.globalPosition()
            g = self.parentWidget()
            mdi = FreeCADGui.getMainWindow().findChild(QtWidgets.QMdiArea)
            if mdi is not None and g.objectName() != "OverlayRight":
                # o FreeCAD mede a largura a partir da borda da vista 3D; com um painel aberto a árvore não está nela
                pos = pos + QtCore.QPointF(mdi.x() - g.x(), 0)
            QtWidgets.QApplication.sendEvent(self.alca, QtGui.QMouseEvent(
                QtCore.QEvent.MouseMove, QtCore.QPointF(self.alca.mapFromGlobal(pos.toPoint())), pos,
                QtCore.Qt.NoButton, QtCore.Qt.LeftButton, ev.modifiers()))
        ev.accept()


class _Faixa(QtCore.QObject):
    """Prende a árvore quando a faixa reservada muda de lugar ou de tamanho."""

    def eventFilter(self, w, ev):
        if ev.type() in (QtCore.QEvent.Resize, QtCore.QEvent.Move, QtCore.QEvent.Show):
            g = _grupo_da_tela(docks().get(ARVORE))
            if g is not None:
                _prender_na_esquerda(g)
        return False


def _faixa_da_arvore(criar=False):
    """Faixa vazia na borda esquerda da janela, da largura da árvore transparente (uma barra de ferramentas sem
    nada: fica por fora de todos os painéis encaixados)."""
    mw = FreeCADGui.getMainWindow()
    fx = mw.findChild(QtWidgets.QToolBar, "UsinixFaixaDaArvore", QtCore.Qt.FindDirectChildrenOnly)
    if fx is None and criar:
        fx = QtWidgets.QToolBar(mw)
        fx.setObjectName("UsinixFaixaDaArvore")
        fx.setMovable(False)
        fx.setFloatable(False)
        fx.setContextMenuPolicy(QtCore.Qt.PreventContextMenu)
        fx.toggleViewAction().setVisible(False)      # não aparece no menu de barras
        fx.setStyleSheet("QToolBar { border: 0; padding: 0; margin: 0; background: %s; }"
                         % ("#161A20" if _escuro() else "#F5F8FC"))
        fx.hide()
        _estado["filtro_faixa"] = _Faixa(mw)
        fx.installEventFilter(_estado["filtro_faixa"])
        mw.addToolBar(QtCore.Qt.LeftToolBarArea, fx)
        fx.hide()
    return fx


def _prender_na_esquerda(grupo):
    """Com a faixa à mostra, a árvore fica em cima dela (o FreeCAD a põe na borda da vista 3D, que anda quando um
    painel abre à esquerda)."""
    fx = _faixa_da_arvore()
    if fx is None or not fx.isVisible() or grupo.objectName() == "OverlayRight":
        return
    if fx.width() != grupo.width():
        fx.setFixedWidth(grupo.width())
    if grupo.x() != fx.x():
        grupo.move(fx.x(), grupo.y())


def arvore_na_esquerda(ds=None):
    """A árvore transparente fica sempre encostada à esquerda; as opções da ferramenta (e Propriedades, quando
    estão desse lado) abrem à direita dela. Sem painel aberto à esquerda a faixa some e a árvore volta a ficar por
    cima da vista 3D."""
    mw = FreeCADGui.getMainWindow()
    ds = ds or docks(mw)
    arv = ds.get(ARVORE)
    grupo = _grupo_da_tela(arv) if arv is not None else None
    vizinho = grupo is not None and grupo.isVisible() and arv.isVisible() and any(
        d is not arv and d.isVisible() and not d.isFloating() and not sobreposto(d) and
        mw.dockWidgetArea(d) == QtCore.Qt.LeftDockWidgetArea for d in mw.findChildren(QtWidgets.QDockWidget))
    fx = _faixa_da_arvore(criar=vizinho)
    if fx is None:
        return
    if vizinho:
        if not fx.isVisible():
            fx.setFixedWidth(grupo.width())
            fx.show()
        _prender_na_esquerda(grupo)
        grupo.raise_()
    elif fx.isVisible():
        fx.hide()
        if grupo is not None:
            mdi = mw.findChild(QtWidgets.QMdiArea)
            mw.layout().activate()
            if mdi is not None and grupo.x() != mdi.x():
                grupo.move(mdi.x(), grupo.y())


def _uma_barra_so(arv, grupo):
    """Árvore transparente com um cabeçalho só, o do Usinix. O FreeCAD punha dois: o do painel e o do quadro, que
    aparecia com o mouse em cima, com botões (transparência, sobrepor, alça) que mudavam o que se escolhe nas
    preferências. O do quadro fica com altura zero."""
    _cabecalho_proprio(arv, ARVORE, fechar_arvore)
    for t in arv.findChildren(QtWidgets.QTreeWidget):
        if t.metaObject().className() == "Gui::TreeWidget" and not t.property("usinix_veu"):
            t.setProperty("usinix_veu", True)
            if _estado.get("veu") is None:
                _estado["veu"] = VeuDaArvore(FreeCADGui.getMainWindow())
            t.viewport().installEventFilter(_estado["veu"])
            t.viewport().update()
    for barra in grupo.findChildren(QtWidgets.QWidget, "OverlayTitle", QtCore.Qt.FindDirectChildrenOnly):
        if barra.maximumHeight() != 0:
            barra.setMaximumHeight(0)
        if grupo.findChild(QtWidgets.QWidget, "UsinixBordaArvore") is None:
            for alca in barra.findChildren(QtWidgets.QWidget):
                if alca.metaObject().className() == "Gui::OverlaySizeGrip":
                    BordaDaArvore(grupo, alca).show()
    # "ocultar automaticamente" do FreeCAD, ligado antes pelo botão que saiu: sem ele não haveria como desligar
    g = FreeCAD.ParamGet("User parameter:BaseApp/MainWindow/DockWindows/" + grupo.objectName())
    for k in ("AutoHide", "EditHide", "EditShow", "TaskShow"):
        if g.GetBool(k, False):
            g.SetBool(k, False)


def fechar_arvore():
    """Fecha a árvore. Sozinha no quadro sobreposto o FreeCAD a reabria em meio segundo: sai do quadro antes de
    fechar, e volta transparente quando for reaberta (_juntar)."""
    arv = docks().get(ARVORE)
    if arv is None:
        return False
    _estado["fechando"] = True       # sair do quadro processa eventos: o ciclo não pode devolvê-la ao quadro no meio
    try:
        for _i in range(3):
            if not sobreposto(arv):
                break
            ligar_transparencia(False)
        act = arv.toggleViewAction()
        if arv.isVisible() and act is not None and act.isChecked():
            act.trigger()
        if arv.isVisible():
            arv.hide()
    finally:
        _estado["fechando"] = False
    _estado["juntou"] = False
    _estado["tentativas_transp"] = 0
    return not arv.isVisible()


def abrir_arvore():
    """Árvore aberta e na frente das outras abas. Chamada ao sair da tela inicial e ao criar uma peça: antes os
    painéis só voltavam na ordem em que o Qt os guardava (numa vez vinha a Árvore, na outra Propriedades, com a
    árvore escondida atrás), e um painel fechado uma vez não voltava nunca mais. Com um comando aberto a aba dele
    continua na frente. Devolve True se a árvore ficou aberta."""
    arv = docks().get(ARVORE)
    if arv is None:
        # painel do FreeCAD ("Modelo"): a árvore está dentro dele
        import UsinixGui
        return UsinixGui.mostrar_arvore(True)
    if not arv.isVisible():
        act = arv.toggleViewAction()
        if act is not None and not act.isChecked():
            act.trigger()          # pela ação do menu, o FreeCAD grava que o painel está aberto
        if not arv.isVisible():
            arv.show()
    try:
        comando = bool(FreeCADGui.Control.activeDialog())
    except Exception:
        comando = False
    _estado["antes"] = ARVORE
    if not comando:
        arv.raise_()
    return arv.isVisible()


# Arranjos do painel lateral: um só vale por vez (chave, texto, {parâmetro: valor}). Antes eram três chaves
# soltas, e dava para ligar juntas "tudo em abas" e "propriedades à direita", que se contradizem.
ARRANJOS = [
    ("abas", "Tudo em abas, à esquerda", {"PainelLateralUnico": True, "PropriedadesADireita": False,
                                          "ArvoreTransparente": False}),
    ("direita", "Propriedades à direita", {"PainelLateralUnico": True, "PropriedadesADireita": True,
                                           "ArvoreTransparente": False}),
    ("transparente", "Árvore transparente sobre a vista 3D", {
        "PainelLateralUnico": True, "PropriedadesADireita": False, "ArvoreTransparente": True}),
    ("transparente_direita", "Árvore transparente e propriedades à direita", {
        "PainelLateralUnico": True, "PropriedadesADireita": True, "ArvoreTransparente": True}),
    ("freecad", "Painéis do FreeCAD", {"PainelLateralUnico": False, "PropriedadesADireita": False,
                                       "ArvoreTransparente": False}),
]


def arranjo():
    """Chave do arranjo em uso, lida dos parâmetros (configuração antiga com chaves que se contradizem cai no
    arranjo que ela de fato produzia)."""
    if not ligado():
        return "freecad"
    return {(False, False): "abas", (True, False): "direita", (False, True): "transparente",
            (True, True): "transparente_direita"}[(direita(), transparente())]


def escolher_arranjo(chave):
    """Grava o arranjo e o aplica na hora. Devolve True se falta reabrir o Usinix (ida e volta do painel do
    FreeCAD: ele só cria os painéis ao montar a janela)."""
    valores = {k: v for k, _t, v in ARRANJOS}[chave]
    for nome, valor in valores.items():
        _params().SetBool(nome, valor)
    if not precisa_reabrir() and chave != "freecad":
        aplicar_arranjo()
    return precisa_reabrir()


def precisa_reabrir():
    """True se o arranjo escolhido só passa a valer quando o Usinix for reaberto."""
    ds = docks()
    return ligado() != (ARVORE in ds and PROPRIEDADES in ds)


def aplicar_arranjo():
    """Depois de mudar Propriedades à direita ou Árvore transparente nas preferências: arruma na hora."""
    mw = FreeCADGui.getMainWindow()
    ds = docks(mw)
    prop, arv = ds.get(PROPRIEDADES), ds.get(ARVORE)
    if mw is None or prop is None or arv is None:
        return False
    _estado["tentativas_transp"] = 0
    if not arv.isVisible() and not sobreposto(arv):
        _estado["juntou"] = False         # painel escondido (tela inicial): arruma quando ele voltar
        return True
    if not transparente() and sobreposto(arv):
        ligar_transparencia(False)
    if direita():
        if prop.isFloating():
            prop.setFloating(False)
        _para_direita(mw, prop)
    elif mw.dockWidgetArea(prop) == QtCore.Qt.RightDockWidgetArea:
        mw.addDockWidget(QtCore.Qt.LeftDockWidgetArea, prop)
    _estado["juntou"] = False
    _juntar(mw, docks(mw))
    if transparente() and not sobreposto(arv):
        ligar_transparencia(True)
    organizar()
    return True


def _comando(ds, no_inicio):
    """Aba do comando: aparece com o comando, some quando ele fecha."""
    tar = ds.get(TAREFA)
    if tar is None:
        return
    try:
        ativa = bool(FreeCADGui.Control.activeDialog())
    except Exception:
        ativa = False
    if ativa:
        titulo, ic = titulo_do_comando(tar)
        _estado["reais"][TAREFA] = titulo
        if ic is None or ic.isNull():
            ic = icone(TAREFA)
        if titulo != _estado["titulo"]:
            _estado["titulo"] = titulo
            _estado["ic_tarefa"] = ic
            _estado["ic_tarefa_key"] = -1
    if not ativa and not no_inicio:
        # lembra a aba em uso antes do comando (o FreeCAD já troca de aba ao abrir o comando,
        # antes desta função ver a mudança)
        atual = aba_atual()
        if atual in (ARVORE, PROPRIEDADES, APARENCIA) and not _saida_do_comando():
            _estado["antes"] = atual
    if not ativa and tar.isVisible():
        # sem comando não há painel de comando: nem a aba que o FreeCAD deixa aberta ao montar, nem o painel
        # que ele reabre sozinho com a tela inicial na frente (ao terminar de carregar a bancada, às vezes
        # depois de muitos segundos), nem um painel solto vazio
        tar.hide()
    if ativa == _estado["ativa"]:
        return
    if no_inicio:
        return            # decide quando a tela inicial sair da frente
    _estado["ativa"] = ativa
    if ativa:
        if not tar.isVisible():
            tar.show()
        tar.raise_()
        try:
            garantir_largura(FreeCADGui.getMainWindow(), ds, largura_do_comando(tar))
        except Exception:
            pass
    else:
        _estado["titulo"] = None
        _estado["ic_tarefa"] = None
        if tar.isVisible() and not tar.isFloating():
            tar.hide()
        antes = _estado.get("antes")
        if antes == PROPRIEDADES:
            # depois do OK, Propriedades voltava vazia (só com "‹ Voltar aos cartões"); a árvore mostra o que
            # acabou de ser feito. Aparência continua voltando para ela mesma.
            antes = ARVORE
        volta = ds.get(antes) or ds.get(ARVORE)
        _voltar_para(volta)
        # o Qt mostra sozinho a aba vizinha (Propriedades) quando a do comando some, às vezes depois deste tique
        QtCore.QTimer.singleShot(300, lambda d=volta: _voltar_para(d))
        _estado["reais"][TAREFA] = TITULOS[TAREFA]


def _voltar_para(dock):
    """Traz a aba para a frente depois de um comando. A aba atrás de outra não conta como "visível" para o Qt,
    então vale a aba aberta no painel (não fechada pelo usuário). Sai também do modo Avançado das Propriedades
    ("‹ Voltar aos cartões"), que ficava preso e mostrava a tabela vazia."""
    try:
        ins = inspetor()
        if ins is not None and ins.botao_avancado.isChecked():
            ins.botao_avancado.setChecked(False)
    except Exception:
        pass
    if dock is None or dock.isFloating() or not dock.toggleViewAction().isChecked():
        return False
    if _estado.get("ativa"):
        return False                   # um novo comando já abriu: não tira a aba dele da frente
    dock.raise_()
    return True


def _tirar_do_sobreposto(mw, d):
    """Tira um painel do modo sobreposto. O comando do FreeCAD (Std_DockOverlayToggle) age no painel sob o cursor
    ou, se o cursor não está sobre painel nenhum, no que tem o foco: põe o cursor na barra de status, o foco no
    painel e roda o comando. Quadro recolhido (só a barrinha de botões aparecendo) é aberto antes."""
    g = _grupo_da_tela(d)
    if g is None:
        return False
    if not g.isVisible() or not d.isVisible():
        lado = {"OverlayLeft": "Left", "OverlayRight": "Right", "OverlayTop": "Top",
                "OverlayBottom": "Bottom"}.get(g.objectName())
        if lado:
            FreeCADGui.runCommand("Std_DockOverlayToggle" + lado, 0)
            QtWidgets.QApplication.processEvents()
        d.show()
        QtWidgets.QApplication.processEvents()
    alvo = d.widget() or d
    foco = alvo if alvo.focusPolicy() != QtCore.Qt.NoFocus else None
    if foco is None:
        for w in alvo.findChildren(QtWidgets.QWidget):
            if w.isVisible() and w.focusPolicy() != QtCore.Qt.NoFocus:
                foco = w
                break
    if foco is None:
        alvo.setFocusPolicy(QtCore.Qt.StrongFocus)
        foco = alvo
    sb = mw.statusBar()
    antes = QtGui.QCursor.pos()
    try:
        # 1º: cursor sobre o próprio painel (não depende de a janela estar ativa para ter foco)
        if d.isVisible() and d.width() > 4 and d.height() > 4:
            pt = d.mapToGlobal(QtCore.QPoint(d.width() // 2, d.height() // 2))
            w = QtWidgets.QApplication.widgetAt(pt)
            dono = w
            while dono is not None and dono is not d:
                dono = dono.parentWidget()
            if dono is d:
                QtGui.QCursor.setPos(pt)
                QtWidgets.QApplication.processEvents()
                FreeCADGui.runCommand("Std_DockOverlayToggle", 0)
                QtWidgets.QApplication.processEvents()
                if not sobreposto(d):
                    return True
        # 2º: cursor fora de qualquer painel (barra de status) e o foco no painel
        if sb is not None and sb.isVisible():
            QtGui.QCursor.setPos(sb.mapToGlobal(QtCore.QPoint(sb.width() // 2, sb.height() // 2)))
            QtWidgets.QApplication.processEvents()
        try:
            mw.activateWindow()
        except Exception:
            pass
        foco.setFocus(QtCore.Qt.OtherFocusReason)
        QtWidgets.QApplication.processEvents()
        f = QtWidgets.QApplication.focusWidget()
        while f is not None and f is not d:
            f = f.parentWidget()
        if f is d:
            FreeCADGui.runCommand("Std_DockOverlayToggle", 0)
            QtWidgets.QApplication.processEvents()
    finally:
        QtGui.QCursor.setPos(antes)
    return not sobreposto(d)


def devolver_sobrepostos(mw=None, ds=None):
    """O painel lateral do Usinix não fica no modo sobreposto do FreeCAD (salvo a Árvore transparente das
    Preferências). Atalho sem querer ou botão do FreeCAD punham Árvore e Propriedades por cima da vista: a árvore
    sumia das abas e, recolhido, o quadro deixava só uma barrinha de botões solta na vista. Devolve esses
    painéis às abas. Retorna quantos voltaram."""
    mw = mw or FreeCADGui.getMainWindow()
    if mw is None:
        return 0
    ds = ds if ds is not None else docks(mw)
    voltaram = 0
    for n in (ARVORE, PROPRIEDADES, APARENCIA, TAREFA):
        d = ds.get(n)
        if d is None or not sobreposto(d):
            continue
        if n == ARVORE and transparente():
            continue
        tent = _estado.setdefault("tentou_sobreposto", {})
        vezes, quando = tent.get(n, (0, 0.0))
        agora = time.monotonic()
        if vezes >= 3 and agora - quando < 10.0:
            continue            # não deu três vezes: espera 10 s antes de tentar de novo (não a cada ciclo)
        if vezes >= 3:
            vezes = 0
        tent[n] = (vezes + 1, agora)
        if _tirar_do_sobreposto(mw, d):
            tent[n] = (0, 0.0)
            voltaram += 1
    if voltaram:
        _estado["juntou"] = False        # refaz as abas no próximo ciclo
    return voltaram


def organizar(no_inicio=False):
    """Chamada a cada 400 ms (UsinixInicio): mantém o painel arrumado. Barata quando nada mudou."""
    if not ligado() or _estado.get("fechando"):
        return False
    mw = FreeCADGui.getMainWindow()
    if mw is None:
        return False
    ds = docks(mw)
    if ARVORE not in ds or PROPRIEDADES not in ds:
        return False       # o FreeCAD subiu com o painel "Modelo" (preferência mudou nesta sessão)
    if _params().GetBool("PropriedadesEmCartoes", True):
        try:
            _instalar_abas_novas(mw, ds, no_inicio)
            ds = docks(mw)
        except Exception as exc:
            if not _estado.get("aviso_cartoes"):
                _estado["aviso_cartoes"] = True
                FreeCAD.Console.PrintWarning("Usinix: propriedades em cartões: {}\n".format(exc))
    try:
        if devolver_sobrepostos(mw, ds):
            ds = docks(mw)
    except Exception as exc:
        if not _estado.get("aviso_sobreposto"):
            _estado["aviso_sobreposto"] = True
            FreeCAD.Console.PrintWarning("Usinix: painel sobreposto: {}\n".format(exc))
    _nomear(ds)
    grupo = nas_abas(ds)
    ancora = grupo[0] if grupo else None
    juntos = set(mw.tabifiedDockWidgets(ancora)) | {ancora} if ancora is not None else set()
    for n, d in ds.items():
        if n == ARVORE and sobreposto(d):
            if d.windowTitle() != titulo_real(n):     # a barra única é cuidada em _uma_barra_so
                d.setWindowTitle(titulo_real(n))
            continue
        if n == PROPRIEDADES and direita() and not d.isFloating() and \
                mw.dockWidgetArea(d) == QtCore.Qt.RightDockWidgetArea:
            so_fecha = QtWidgets.QDockWidget.DockWidgetClosable      # sem arrastar nem soltar da janela
            if d.features() != so_fecha:
                d.setFeatures(so_fecha)
            if d.windowTitle() != titulo_real(n):
                d.setWindowTitle(titulo_real(n))
            _cabecalho_proprio(d, n, _fechar_propriedades)      # sozinha à direita: o cabeçalho diz o que é
            continue
        if n == TAREFA and transparente() and not d.isFloating() and not sobreposto(d):
            # as opções da ferramenta ficam sempre à direita da árvore e sem a barra de título do FreeCAD
            if mw.dockWidgetArea(d) != QtCore.Qt.LeftDockWidgetArea:
                visivel = d.isVisible()
                mw.addDockWidget(QtCore.Qt.LeftDockWidgetArea, d)
                d.setVisible(visivel)
            _sem_titulo(d)
            continue
        separado = d.isFloating() or mw.dockWidgetArea(d) != QtCore.Qt.LeftDockWidgetArea or \
            (n in (ARVORE, PROPRIEDADES, APARENCIA, TAREFA) and d is not ancora and d.isVisible() and
             d not in juntos)
        if separado:
            # solto ou em outro lado: com barra de título (e nome) para poder arrastar de volta
            _com_titulo(d, titulo_real(n))
            continue
        _sem_titulo(d)
    if transparente():
        arv = ds[ARVORE]
        grupo_tela = _grupo_da_tela(arv)
        if grupo_tela is not None:
            _estado["tentativas_transp"] = 0
            _uma_barra_so(arv, grupo_tela)
        elif (not no_inicio and _estado["juntou"] and arv.isVisible() and not arv.isFloating()
              and _estado.get("tentativas_transp", 0) < 5
              and not QtWidgets.QApplication.mouseButtons()):
            # recém-reaberta, o painel ainda não tinha tamanho na primeira tentativa: tenta de novo no ciclo seguinte
            ligar_transparencia(True)
    if not _estado["juntou"] and not no_inicio:
        _juntar(mw, ds)
    elif not no_inicio:
        _refazer_abas(mw, ds)
    _comando(ds, no_inicio)
    if transparente() or _faixa_da_arvore() is not None:
        arvore_na_esquerda(ds)
        for d in (ds.get(TAREFA), ds.get(PROPRIEDADES), ds.get(ARVORE)):
            if d is not None and not d.property("usinix_faixa"):
                d.setProperty("usinix_faixa", True)
                # na hora em que o painel abre ou fecha, sem esperar o próximo ciclo
                d.visibilityChanged.connect(lambda _v: QtCore.QTimer.singleShot(0, _faixa_agora))
    if not no_inicio:
        _acomodar_extras(ds)
    bar = barra_de_abas(mw)
    if bar is None:
        # sem abas (a pessoa fechou a Árvore, por exemplo): o painel que sobra mostra o nome em português
        for n, d in ds.items():
            t = titulo_real(n)
            if t and d.windowTitle() != t:
                d.setWindowTitle(t)
    if bar is not None:
        _estilizar(bar)
        _titulos(bar, ds)
        _icones_das_abas(bar, ds)
        if not bar.property("usinix_troca"):
            bar.setProperty("usinix_troca", True)
            # troca de aba: o nome passa para a aba aberta na hora (sem esperar o próximo ciclo)
            bar.currentChanged.connect(lambda _i: _titulos_agora())
    return True


def _faixa_agora():
    try:
        if ligado() and not _estado.get("fechando"):
            arvore_na_esquerda()
    except Exception:
        pass


def _titulos_agora():
    try:
        bar = barra_de_abas()
        if bar is not None:
            _titulos(bar, docks())
    except Exception:
        pass


# ---------------------------------------------------------------- Propriedades em cartões e Aparência
def inspetor():
    """O widget da aba Propriedades (UsinixInspetor.Propriedades), se instalado."""
    d = docks().get(PROPRIEDADES)
    w = d.widget() if d is not None else None
    import UsinixInspetor
    return w if isinstance(w, UsinixInspetor.Propriedades) else None


def aparencia():
    d = docks().get(APARENCIA)
    w = d.widget() if d is not None else None
    import UsinixInspetor
    return w if isinstance(w, UsinixInspetor.Aparencia) else None


def _instalar_abas_novas(mw, ds, no_inicio=False):
    import UsinixInspetor
    prop = ds.get(PROPRIEDADES)
    if prop is not None and not isinstance(prop.widget(), UsinixInspetor.Propriedades):
        original = prop.widget()          # o PropertyView do FreeCAD vira o "Avançado"
        novo = UsinixInspetor.Propriedades(avancado=original)
        prop.setWidget(novo)
        prop.visibilityChanged.connect(lambda vis: vis and atualizar(forcar=True))
    if False and APARENCIA not in ds and not no_inicio:   # Aparência saiu do painel: fica na barra de vistas
        # com a tela inicial na frente os painéis estão escondidos: cria depois, para não reabri-los
        d = QtWidgets.QDockWidget(TITULOS[APARENCIA], mw)
        d.setObjectName(APARENCIA)
        d.setWindowIcon(icone(APARENCIA))
        d.setWidget(UsinixInspetor.Aparencia())
        d.setMinimumWidth(210)
        mw.addDockWidget(QtCore.Qt.LeftDockWidgetArea, d)
        if prop is not None and not prop.isFloating():
            mw.tabifyDockWidget(prop, d)
            tar = ds.get(TAREFA)
            if tar is not None and not tar.isFloating() and tar.isVisible():
                mw.tabifyDockWidget(d, tar)    # comando aberto continua por último
            if prop.isVisible():
                prop.raise_()
        d.visibilityChanged.connect(lambda vis: vis and atualizar(forcar=True))
    # lembra, na hora em que muda, a aba em uso fora de comando (o tique de 400 ms podia perder uma troca
    # feita logo antes de abrir um comando, e ao fechar o comando voltava para a aba errada)
    for nome in (ARVORE, PROPRIEDADES, APARENCIA):
        d = ds.get(nome)
        if d is not None and not d.property("usinix_lembra_aba"):
            d.setProperty("usinix_lembra_aba", True)
            d.visibilityChanged.connect(lambda vis, n=nome: vis and _lembrar_aba(n))
    tar = ds.get(TAREFA)
    if tar is not None and not tar.property("usinix_marca_saida"):
        tar.setProperty("usinix_marca_saida", True)
        tar.visibilityChanged.connect(lambda vis: vis or _estado.__setitem__("tarefa_saiu", time.monotonic()))
    if not _estado.get("observando"):
        _estado["observando"] = True
        obs = UsinixInspetor.Observador(lambda: atualizar())
        _estado["observador"] = obs
        FreeCADGui.Selection.addObserver(obs)
        FreeCAD.addDocumentObserver(obs)
        atualizar(forcar=True)


def _saida_do_comando():
    """True logo depois que a aba do comando sumiu: nesse instante o Qt põe à vista a aba vizinha sozinho,
    e isso não é escolha do usuário."""
    return _estado.get("ativa") and time.monotonic() - _estado.get("tarefa_saiu", -10.0) < 0.6


def comando_fechou_agora():
    """True no instante em que a ferramenta fecha (a aba dela acabou de sumir ou ainda vai sumir)."""
    return time.monotonic() - _estado.get("tarefa_saiu", -10.0) < 0.6 or \
        bool(_estado.get("ativa") and not _comando_aberto())


def _lembrar_aba(nome):
    # a última aba (Árvore, Propriedades ou Aparência) que o usuário pôs à vista é a de voltar quando o
    # comando fechar; vale também logo depois de fechar um comando anterior
    if _saida_do_comando():
        return
    _estado["antes"] = nome


def _visivel(d):
    return d is not None and d.isVisible() and not d.visibleRegion().isEmpty()


def atualizar(forcar=False):
    """Remonta Propriedades e Aparência com a seleção atual (só as que estão à vista)."""
    import UsinixInspetor
    sel = UsinixInspetor.selecionados()
    ds = docks()
    ins = inspetor()
    if ins is not None and (forcar or _visivel(ds.get(PROPRIEDADES))):
        alvo = sel[0] if sel else None
        if forcar or alvo is not ins.obj or not ins.foco_aqui():
            ins.montar(alvo, len(sel))
    ap = aparencia()
    if ap is not None and (forcar or _visivel(ds.get(APARENCIA))):
        ap.montar(sel)


def abrir_avancado(aba_vista=False):
    d = mostrar_propriedades()
    ins = inspetor()
    if ins is not None:
        ins.abrir_avancado(aba_vista)
    return d


def mostrar_propriedades():
    """Leva a aba Propriedades para a frente (usado pelo cartão da seleção e por atalhos)."""
    d = docks().get(PROPRIEDADES)
    if d is not None:
        d.show()
        d.raise_()
    return d


class CmdJuntarPainel:
    def GetResources(self):
        import UsinixUtil
        return {"Pixmap": UsinixUtil.icone("juntar_painel.svg"), "MenuText": "Juntar o painel lateral",
                "ToolTip": "Volta Árvore, Propriedades e Comando para o painel lateral (se algum foi arrastado para "
                           "outro lado ou ficou solto)."}

    def IsActive(self):
        return True

    def Activated(self):
        juntar_de_novo()


def registrar_comandos():
    FreeCADGui.addCommand("Usinix_JuntarPainel", CmdJuntarPainel())
