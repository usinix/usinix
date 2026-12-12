# SPDX-License-Identifier: LGPL-2.1-or-later
"""Mensagens de erro do FreeCAD em português.

As operações (extrusão, casca, arredondar…) devolvem o erro como texto em inglês, e o FreeCAD mostra esse
texto direto na caixa de aviso, sem passar pela tradução. Aqui fica a tradução desses textos e um filtro
que troca o texto das caixas de aviso na hora em que aparecem.
"""

import re

ERROS = {
    # Arredondar, chanfro, casca, ângulo de saída
    "A fatal error occurred when making fillets": "Não foi possível arredondar: erro grave no núcleo geométrico.",
    "Failed to make thick solid": "Não foi possível fazer a casca. Tente uma espessura menor, outro modo de "
                                  "junção ou escolha outras faces para abrir.",
    "Resulting shape is invalid": "A forma resultante ficou inválida.",
    "Resulting shape is null": "A operação não gerou forma nenhuma.",
    "Resulting shape is not a solid": "A forma resultante não é um sólido.",
    "Error: Result is not a solid": "O resultado não é um sólido.",
    "Error: Result is self intersecting": "O resultado cruza a si mesmo.",
    "No edges specified": "Nenhuma aresta escolhida.",
    "Invalid edge link": "Aresta escolhida inválida.",
    "Edge link size mismatch": "A quantidade de arestas escolhidas não confere.",
    "Neutral plane reference edge must be linear": "A aresta de referência do plano neutro precisa ser reta.",
    "Neutral plane reference face must be planar": "A face de referência do plano neutro precisa ser plana.",
    "Neutral plane reference must be a face": "A referência do plano neutro precisa ser uma face.",
    "Neutral plane reference must be face of a feature or a datum plane":
        "O plano neutro precisa ser uma face de operação ou um plano de referência.",
    "No neutral plane reference specified": "Escolha o plano neutro.",
    "No neutral plane specified and none can be guessed": "Escolha o plano neutro: não deu para deduzir um.",
    "Failed to extract neutral plane reference edge": "Não deu para usar a aresta do plano neutro.",
    "Failed to extract neutral plane reference face": "Não deu para usar a face do plano neutro.",
    "No pull direction reference specified": "Escolha a direção de saída do molde.",
    "Pull direction reference edge must be linear": "A aresta da direção de saída precisa ser reta.",
    "Pull direction reference must be an edge or a datum line":
        "A direção de saída precisa ser uma aresta ou uma linha de referência.",
    "Failed to extract pull direction reference edge": "Não deu para usar a aresta da direção de saída.",
    # Base e esboço
    "Base feature's TopoShape is invalid": "A forma da operação anterior está inválida.",
    "Base feature's shape is invalid": "A forma da operação anterior está inválida.",
    "Base feature's shape is not a solid": "A operação anterior não é um sólido.",
    "Base feature's shape is not defined": "A operação anterior não tem forma.",
    "Wire is not closed.": "O perfil do esboço está aberto: há um contorno que não fecha.",
    "Wire is not closed": "O perfil do esboço está aberto: há um contorno que não fecha.",
    "Cannot make face from profile": "Não deu para fazer face com o perfil: confira se o esboço está fechado.",
    "Creating face failed (null shape result)": "Não deu para criar a face (o resultado ficou vazio).",
    "Expect exactly one support face": "Escolha exatamente uma face de apoio.",
    "Missing container body": "A operação precisa estar dentro de um corpo.",
    "No profile linked": "Escolha o perfil (esboço ou face).",
    "No valid profile linked": "Escolha um perfil válido (esboço ou face).",
    "No support face specified": "Escolha a face de apoio.",
    "No planar support": "O apoio precisa ser plano.",
    "No support linked": "Escolha o apoio.",
    "Sketch support shape is empty!": "O apoio do esboço está vazio.",
    "Solving the sketch failed": "Não deu para resolver o esboço: confira as restrições.",
    "SketchBased: Failed to extract face": "Não deu para usar a face escolhida.",
    "SketchBased: Must be face of a feature": "Escolha uma face de operação.",
    "SketchBased: No face selected": "Nenhuma face escolhida.",
    "SketchBased: No faces found in this direction": "Nenhuma face encontrada nessa direção.",
    "SketchBased: Up to face: Failed to extract face": "\"Até a face\": não deu para usar a face escolhida.",
    "SketchBased: Up to face: Must not intersect sketch!": "\"Até a face\": a face não pode cortar o esboço.",
    "SketchBased: Up to face: No face found": "\"Até a face\": nenhuma face encontrada.",
    "Missing external geometry reference": "Falta a referência de uma geometria externa do esboço.",
    # Extrusão, revolução, ranhura
    "FeatureExtrusion: Length: Could not extrude the sketch!": "Não deu para extrudar o esboço com esse comprimento.",
    "Total length of extrusion is zero.": "O comprimento total da extrusão é zero.",
    "Extrude: Can only offset one face": "A extrusão só desloca uma face.",
    "Direction is zero-length": "A direção tem comprimento zero.",
    "Direction edge must be a straight line": "A aresta de direção precisa ser reta.",
    "Direction face must be planar": "A face de direção precisa ser plana.",
    "Direction reference must be edge or face": "A direção precisa ser uma aresta ou uma face.",
    "Failed to extract direction edge": "Não deu para usar a aresta de direção.",
    "Failed to extract direction plane": "Não deu para usar o plano de direção.",
    "No direction reference specified": "Escolha a direção.",
    "Cannot create a revolution with zero angle.": "A revolução precisa de ângulo maior que zero.",
    "Could not revolve the sketch!": "Não deu para girar o esboço.",
    "Axis must not be parallel to the sketch plane": "O eixo não pode ser paralelo ao plano do esboço.",
    "Axis must not be perpendicular to the sketch plane": "O eixo não pode ser perpendicular ao plano do esboço.",
    "Axis reference must be an edge": "O eixo precisa ser uma aresta.",
    "Axis reference must be edge of a feature or datum line":
        "O eixo precisa ser uma aresta de operação ou uma linha de referência.",
    "No axis reference specified": "Escolha o eixo.",
    "No rotation axis reference specified": "Escolha o eixo de rotação.",
    "No valid axis specified": "Escolha um eixo válido.",
    "Failed to extract axis edge": "Não deu para usar a aresta do eixo.",
    "Failed to extract rotation edge": "Não deu para usar a aresta de rotação.",
    "Rotation edge must be a straight line, circle or arc of circle":
        "A aresta de rotação precisa ser reta, círculo ou arco.",
    "Edge must be a straight line, circle or arc of circle": "A aresta precisa ser reta, círculo ou arco.",
    "Groove up to first is not yet supported": "Ranhura \"até a primeira face\" ainda não é possível.",
    "Revolve up to first is not yet supported": "Revolução \"até a primeira face\" ainda não é possível.",
    # Padrões e espelho
    "At least one occurrence required": "É preciso pelo menos uma ocorrência.",
    "At least two occurrences required": "É preciso pelo menos duas ocorrências.",
    "Pattern angle can't be null": "O ângulo do padrão não pode ser zero.",
    "Pattern length too small": "O comprimento do padrão é pequeno demais.",
    "Scaling factor too small": "O fator de escala é pequeno demais.",
    "Mirror face must be planar": "A face de espelho precisa ser plana.",
    "No mirror plane reference specified": "Escolha o plano de espelho.",
    "Failed to extract mirror plane": "Não deu para usar o plano de espelho.",
    # Varredura, loft, hélice
    "A fatal error occurred when making the sweep": "Não foi possível fazer a varredura: erro grave no núcleo "
                                                    "geométrico.",
    "Invalid spine": "Caminho da varredura inválido.",
    "Invalid spine.": "Caminho da varredura inválido.",
    "No spine": "Escolha o caminho da varredura.",
    "No spine linked": "Escolha o caminho da varredura.",
    "No sections linked.": "Escolha as seções.",
    "Invalid section link": "Seção escolhida inválida.",
    "Pipe: Invalid profile/section": "Varredura: perfil ou seção inválido.",
    "Section failed": "Não deu para usar a seção.",
    "No valid data given for linear scaling": "Faltam dados para a escala linear.",
    "No valid data given for S-shape scaling": "Faltam dados para a escala em S.",
    "Error: Thread could not be built": "Não foi possível fazer a rosca.",
    "Thread fit out of range": "Folga da rosca fora da faixa.",
    "Thread size out of range": "Tamanho da rosca fora da faixa.",
    "Thread type is invalid": "Tipo de rosca inválido.",
    "Thread type out of range": "Tipo de rosca fora da faixa.",
    # Primitivas e Part
    "Height of box too small": "A altura da caixa é pequena demais.",
    "Length of box too small": "O comprimento da caixa é pequeno demais.",
    "Width of box too small": "A largura da caixa é pequena demais.",
    "Input shape is null": "A forma de entrada está vazia.",
    "Null shape": "Forma vazia.",
    "Shape is null.": "Forma vazia.",
    "No shape linked.": "Escolha a forma.",
    "No shapes linked": "Escolha as formas.",
    "No input shapes!": "Escolha as formas.",
    "No object linked": "Escolha o objeto.",
    "No part object linked.": "Escolha a peça.",
    "No source shape linked.": "Escolha a forma de origem.",
    "Not enough shape objects linked": "Escolha mais formas.",
    "Linked object is not a Part object": "O objeto escolhido não é uma peça.",
    "Linked shape object is empty": "A forma escolhida está vazia.",
    "Linked shape object is not a wire": "A forma escolhida não é uma linha contínua.",
    "Invalid source link": "Origem escolhida inválida.",
    "Invalid source shape": "Forma de origem inválida.",
    "Source shape is not single solid.": "A forma de origem precisa ser um sólido só.",
    "No solid": "Não há sólido.",
    "MultiFusion failed": "Não deu para unir as formas.",
    "Mode 'Recto-Verso' is not supported for 2D offset.": "O modo \"frente e verso\" não vale para "
                                                          "deslocamento 2D.",
    "Body: object is not allowed": "Esse objeto não pode entrar no corpo.",
    "Invalid face selection": "Face escolhida inválida.",
    "Unable to calculate intersection points": "Não deu para calcular os pontos de interseção.",
    "User aborted": "Cancelado.",
    # Genérico do painel de operação
    "The feature could not be created with the given parameters.\nThe geometry may be invalid or the parameters "
    "may be incompatible.\nPlease adjust the parameters and try again.":
        "Não foi possível criar a operação com esses valores.\nA geometria pode estar inválida ou os valores "
        "incompatíveis.\nAjuste os valores e tente de novo.",
}

# títulos das caixas de aviso
TITULOS = {"Input error": "Erro de entrada", "Error": "Erro", "Warning": "Aviso", "Wrong selection": "Seleção errada",
           "Selection error": "Erro de seleção"}


# trechos que vêm no meio de uma mensagem maior: o esboço monta "Sketch with redundant constraints\n
# Remove the following redundant constraints:3, 5" com os números das restrições no meio (achado 57)
FRASES = [
    ("Remove at least one of the following conflicting constraints:",
     "Apague pelo menos uma destas restrições em conflito: "),
    ("Remove the following conflicting constraint:", "Apague esta restrição em conflito: "),
    ("Remove the following redundant constraints:", "Apague estas restrições repetidas (redundantes): "),
    ("Remove the following redundant constraint:", "Apague esta restrição repetida (redundante): "),
    ("Remove the following malformed constraints:", "Apague estas restrições malformadas: "),
    ("Remove the following malformed constraint:", "Apague esta restrição malformada: "),
    ("Over-constrained sketch", "Esboço com restrições demais"),
    ("Sketch with conflicting constraints", "Esboço com restrições em conflito"),
    ("Sketch with redundant constraints", "Esboço com restrições repetidas (redundantes)"),
    ("Sketch with malformed constraints", "Esboço com restrições malformadas"),
]


# erros de perfil aberto: a tradução diz também onde o contorno está aberto
PERFIL_ABERTO = ("Wire is not closed.", "Wire is not closed")


def _fmt(v):
    if abs(v) < 0.05:
        return "0"
    return ("%.1f" % v).rstrip("0").rstrip(".").replace(".", ",")


def esbocos_abertos(doc=None):
    """[(esboço, [pontas soltas])] dos esboços usados como perfil (o da operação em edição primeiro) que têm
    contorno aberto. As pontas vêm nas coordenadas do esboço."""
    try:
        import FreeCAD
        doc = doc or FreeCAD.ActiveDocument
    except Exception:
        return []
    if doc is None:
        return []
    primeiro = None
    try:
        import FreeCADGui
        vp = FreeCADGui.ActiveDocument.getInEdit() if FreeCADGui.ActiveDocument else None
        if vp is not None:
            primeiro = vp.Object
    except Exception:
        pass
    ops = [o for o in doc.Objects if hasattr(o, "Profile")]
    if primeiro in ops:
        ops.remove(primeiro)
        ops.insert(0, primeiro)
    res, vistos = [], set()
    for o in ops:
        try:
            alvo = o.Profile[0] if o.Profile else None
        except Exception:
            alvo = None
        if alvo is None or alvo.Name in vistos or alvo.TypeId != "Sketcher::SketchObject":
            continue
        vistos.add(alvo.Name)
        try:
            pontas = list(alvo.OpenVertices)
        except Exception:
            pontas = []
        if pontas:
            res.append((alvo, pontas))
    return res


def onde_esta_aberto(doc=None):
    """Frase que diz qual esboço tem o contorno aberto e onde ficam as pontas soltas (ou "")."""
    abertos = esbocos_abertos(doc)
    if not abertos:
        return ""
    sk, pontas = abertos[0]
    xy = [(p.x, p.y) if hasattr(p, "x") else (p[0], p[1]) for p in pontas]
    pts = "; ".join("(%s; %s)" % (_fmt(x), _fmt(y)) for x, y in xy[:4])
    mais = " e mais %d" % (len(pontas) - 4) if len(pontas) > 4 else ""
    plural = "s" if len(pontas) > 1 else ""
    return ("Em \"%s\", ponta%s solta%s em %s mm%s. Abra o esboço e ligue as pontas (ou apague a linha que "
            "sobra)." % (sk.Label, plural, plural, pts, mais))


_RE_LINK = re.compile(r"^Invalid (edge|face|vertex|vertexes|edges|faces) link\b")
_RE_LINK_TRECHO = re.compile(r"Invalid (edge|face|vertex|vertexes|edges|faces) link\b:?\s*[^\s<]*")
_LINK_PT = {"edge": "aresta", "edges": "aresta", "face": "face", "faces": "face", "vertex": "vértice",
            "vertexes": "vértice"}


def link_perdido(texto):
    """"Invalid edge link: ;#7:2;:M;CUT;…" (nome interno do FreeCAD): a referência sumiu — ver
    UsinixReferenciaPerdida, que mostra onde estava e repara."""
    m = _RE_LINK.match(texto or "")
    if not m:
        return None
    el = _LINK_PT[m.group(1)]
    art = "o" if el == "vértice" else "a"
    return ("Referência perdida: {} {} que esta operação usava não existe mais depois de uma mudança anterior. "
            "Escolha {} no lugar (o Usinix mostra onde estava).".format(art, el, "outro" if art == "o"
                                                                       else "outra"))


def traduzir(texto):
    """Texto em português, ou None se não houver tradução."""
    if not texto:
        return None
    t = texto.strip()
    if _RE_LINK_TRECHO.search(t):
        return _RE_LINK_TRECHO.sub(lambda m: link_perdido(m.group(0)), t)
    m = re.match(r"^([\w :]+?):\s+(.+)$", t, re.S)
    chave = t if t in ERROS else (m.group(2).strip() if m and m.group(2).strip() in ERROS else None)
    if chave is None and PERFIL_ABERTO[1] in t:      # vem com prefixo (data, "Exception", nome da operação)
        chave = PERFIL_ABERTO[1]
    if chave in PERFIL_ABERTO:
        onde = onde_esta_aberto()
        return ERROS[chave] + ((" " + onde) if onde else "")
    if t in ERROS:
        return ERROS[t]
    # "Prefixo: mensagem" (ex.: "Pad: Resulting shape is not a solid")
    if m and m.group(2).strip() in ERROS:
        return ERROS[m.group(2).strip()]
    novo = t
    for en, pt in FRASES:
        novo = novo.replace(en, pt)
    if novo != t:
        return re.sub(r": +\n", ":\n", re.sub(r" +", " ", novo)).strip()
    return None


def traduzir_trechos(texto, html=False):
    """Troca, dentro de um texto maior (a lista de avisos do FreeCAD, o balão de aviso no canto), cada mensagem
    conhecida pela tradução. Devolve o texto novo (igual, se não havia o que trocar)."""
    if not texto:
        return texto
    novo = texto
    if _RE_LINK_TRECHO.search(novo):     # antes do "Invalid edge link" do dicionário: o nome interno vai junto
        novo = _RE_LINK_TRECHO.sub(lambda m: link_perdido(m.group(0)), novo)
    if PERFIL_ABERTO[1] in novo:
        onde = onde_esta_aberto()
        pt = ERROS[PERFIL_ABERTO[0]] + ((" " + onde) if onde else "")
        if html:
            import html as _h
            pt = _h.escape(pt, quote=False)
        novo = novo.replace(PERFIL_ABERTO[0], pt) if PERFIL_ABERTO[0] in novo else novo.replace(PERFIL_ABERTO[1], pt)
    for en in sorted(ERROS, key=len, reverse=True):
        if len(en) < 12 or en in PERFIL_ABERTO or en not in novo:
            continue
        pt = ERROS[en]
        if html:
            import html as _h
            pt = _h.escape(pt, quote=False)
        novo = novo.replace(en, pt)
    for en, pt in FRASES:
        if en in novo:
            novo = novo.replace(en, pt)
    return novo


try:
    from PySide import QtCore, QtGui, QtWidgets

    class DelegadoAvisos(QtWidgets.QStyledItemDelegate):
        """Lista de avisos do FreeCAD (o sino da barra de status): a coluna da mensagem em português."""

        def initStyleOption(self, option, index):
            super().initStyleOption(option, index)
            try:
                if index.column() == 2 and option.text:
                    option.text = traduzir_trechos(option.text)
            except Exception:
                pass

    class FiltroAvisos(QtCore.QObject):
        """Troca o texto das caixas de aviso do FreeCAD (erros das operações) pelo português."""

        _balao = None

        def _traduzir_balao(self, obj):
            """Balão de aviso que o FreeCAD mostra no canto (NotificationLabel): troca o texto pelo português."""
            t = obj.text()
            novo = traduzir_trechos(t, html=True)
            if novo != t:
                obj.setText(novo)
                obj.resize(obj.sizeHint() + QtCore.QSize(1, 0))

        def _ligar_lista(self, obj):
            try:
                cab = obj.headerItem()
                if obj.columnCount() != 3 or cab is None:
                    return
                if cab.text(1) not in ("Notifier", "Notificador") or obj.property("usinix_avisos"):
                    return
                obj.setProperty("usinix_avisos", True)
                obj.setItemDelegate(DelegadoAvisos(obj))
            except Exception:
                pass

        def ligar_listas(self):
            """A lista do sino já existe (escondida) desde o começo: liga o delegado sem esperar ela aparecer."""
            for w in QtWidgets.QApplication.allWidgets():
                if isinstance(w, QtWidgets.QTreeWidget):
                    self._ligar_lista(w)

        def eventFilter(self, obj, ev):
            try:
                tipo = ev.type()
                if tipo == QtCore.QEvent.Paint:
                    if obj is self._balao:
                        self._traduzir_balao(obj)
                    return False
                if tipo == QtCore.QEvent.Show and isinstance(obj, QtWidgets.QWidget):
                    nome = obj.metaObject().className()
                    if nome == "Gui::NotificationLabel":
                        self._balao = obj
                        self._traduzir_balao(obj)
                        self.ligar_listas()
                    elif isinstance(obj, QtWidgets.QTreeWidget):
                        self._ligar_lista(obj)
                if ev.type() == QtCore.QEvent.Show and isinstance(obj, QtWidgets.QMessageBox):
                    pt = traduzir(obj.text())
                    if pt:
                        obj.setText(pt)
                    tt = TITULOS.get(obj.windowTitle())
                    if tt:
                        obj.setWindowTitle(tt)
            except Exception:
                pass
            return False
except ImportError:  # pragma: no cover
    FiltroAvisos = None

_estado = {"filtro": None, "relatorio": None, "ocupado": False, "desde": None}


def foi_traduzida(linha):
    """A linha (do Relatório) já traz uma das mensagens de erro em português?"""
    return bool(linha) and any(pt in linha for pt in set(ERROS.values()))


def _relatorio():
    try:
        import FreeCADGui
        mw = FreeCADGui.getMainWindow()
    except Exception:
        return None
    if mw is None:
        return None
    for w in mw.findChildren(QtWidgets.QTextEdit):
        if w.metaObject().className() == "Gui::DockWnd::ReportOutput" or w.objectName() == "ReportOutput":
            return w
    return None


def _traduzir_relatorio():
    """Troca, nas linhas novas do Relatório, as mensagens de erro conhecidas pelo português (mantém a cor)."""
    rel, desde = _estado["relatorio"], _estado["desde"]
    _estado["desde"] = None
    if rel is None or desde is None:
        return
    try:
        import shiboken6
        if not shiboken6.isValid(rel):
            _estado["relatorio"] = None
            return
    except ImportError:
        pass
    chaves = [en for en in sorted(ERROS, key=len, reverse=True) if len(en) >= 12]
    doc = rel.document()
    _estado["ocupado"] = True
    try:
        bloco = doc.findBlock(max(0, desde))
        while bloco.isValid():
            texto = bloco.text()
            m = _RE_LINK_TRECHO.search(texto)     # "Invalid edge link: <nome interno>": referência perdida
            while m:
                cur = QtGui.QTextCursor(doc)
                cur.setPosition(bloco.position() + m.start())
                cur.setPosition(bloco.position() + m.end(), QtGui.QTextCursor.KeepAnchor)
                cur.insertText(link_perdido(m.group(0)), cur.charFormat())
                texto = bloco.text()
                m = _RE_LINK_TRECHO.search(texto)
            for en in chaves:
                i = texto.find(en)
                while i >= 0:
                    if en in PERFIL_ABERTO:
                        onde = onde_esta_aberto()
                        pt = ERROS[en] + ((" " + onde) if onde else "")
                    else:
                        pt = ERROS[en]
                    cur = QtGui.QTextCursor(doc)
                    cur.setPosition(bloco.position() + i)
                    cur.setPosition(bloco.position() + i + len(en), QtGui.QTextCursor.KeepAnchor)
                    fmt = cur.charFormat()
                    cur.insertText(pt, fmt)
                    texto = bloco.text()
                    i = texto.find(en)
            bloco = bloco.next()
    finally:
        _estado["ocupado"] = False


def ligar_relatorio():
    """Relatório (Report view): as mensagens de erro das operações chegam em inglês direto do FreeCAD; troca
    pelo português assim que entram (66: "Extrusao: Wire is not closed.")."""
    rel = _relatorio()
    if rel is None:
        return None
    if rel.property("usinix_pt"):
        return rel
    rel.setProperty("usinix_pt", True)
    _estado["relatorio"] = rel

    def mudou(pos, _removidos, adicionados):
        if _estado["ocupado"] or adicionados <= 0:
            return
        if _estado["desde"] is None:
            _estado["desde"] = pos
            QtCore.QTimer.singleShot(0, _traduzir_relatorio)
        else:
            _estado["desde"] = min(_estado["desde"], pos)
    rel.document().contentsChange.connect(mudou)
    # o que já estava escrito antes de ligar
    _estado["desde"] = 0
    _traduzir_relatorio()
    return rel


def instalar():
    if FiltroAvisos is None or _estado["filtro"] is not None:
        return _estado["filtro"]
    app = QtWidgets.QApplication.instance()
    if app is None:
        return None
    f = FiltroAvisos(app)
    app.installEventFilter(f)
    _estado["filtro"] = f
    try:
        f.ligar_listas()
    except Exception:
        pass
    try:
        if ligar_relatorio() is None:
            QtCore.QTimer.singleShot(3000, ligar_relatorio)   # o Relatório ainda não foi criado
    except Exception:
        pass
    return f
