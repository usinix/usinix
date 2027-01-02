# SPDX-License-Identifier: LGPL-2.1-or-later
"""Atualização do Usinix pela página de versões do GitHub (nunca obrigatória).

- Ajuda → Sobre: botão "Verificar atualizações" e a chave "Verificar ao abrir".
- Ao abrir (no máximo uma vez por dia, desligável): se houver versão mais nova, aparece um aviso com
  "Atualizar agora", "Agora não" e "Pular esta versão". Nada acontece sem o usuário concordar.
- Atualizar agora:
  - quando a versão nova publica o complemento sozinho (Usinix_<versão>-complemento.zip) e ele serve nesta
    instalação (mesma base de FreeCAD, pacote completo a partir da versão mínima): baixa só ele (poucos MB),
    confere o SHA-256, instala na pasta do usuário e oferece reabrir o Usinix (ver UsinixComplemento);
  - Windows instalado: baixa o instalador, confere o SHA-256 publicado, pede para fechar o Usinix
    (o FreeCAD pergunta se quer salvar o que estiver aberto) e abre o instalador;
  - Linux (AppImage): baixa o AppImage novo na mesma pasta do atual e diz onde ficou;
  - outros casos (pasta portátil, compilação própria): abre a página da versão no navegador.

A consulta só lê a lista de versões públicas do projeto; nenhum dado do usuário é enviado.
"""

import hashlib
import json
import os
import sys
import tempfile
import threading
import time

import FreeCAD

REPO = "usinix/usinix"
API = "https://api.github.com/repos/{}/releases?per_page=10".format(REPO)
PAGINA = "https://github.com/{}/releases".format(REPO)
PARAM_PATH = "User parameter:BaseApp/Preferences/Mod/Usinix"
INTERVALO = 24 * 3600        # verificação automática: no máximo uma vez por dia


def _params():
    return FreeCAD.ParamGet(PARAM_PATH)


# ----------------------------------------------------------------------------------- versões
def versao_atual():
    import UsinixVersao
    return ("%s-%s" % (UsinixVersao.VERSAO, UsinixVersao.CANAL)).rstrip("-")


def compilada():
    """True numa versão gerada pelo fluxo de publicação (só nela a comparação faz sentido)."""
    try:
        from UsinixVersaoCompilada import VERSAO_COMPILADA
        return bool(VERSAO_COMPILADA)
    except Exception:
        return False


def chave(rotulo):
    """'0.6.0-beta' -> ((0, 6, 0), 0, 'beta'); a versão final vem depois da beta do mesmo número."""
    import UsinixVersao
    v, canal = UsinixVersao.separar(rotulo)
    nums = []
    for p in v.split("."):
        try:
            nums.append(int(p))
        except ValueError:
            nums.append(0)
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums), (0 if canal else 1), canal


def mais_nova(a, b):
    """a é mais nova que b?"""
    return chave(a) > chave(b)


# ----------------------------------------------------------------------------------- consulta
def escolher(releases, aceitar_beta=True):
    """A versão mais nova da lista da API (sem rascunhos; betas só se aceitas)."""
    melhor = None
    for r in releases or []:
        if r.get("draft"):
            continue
        if r.get("prerelease") and not aceitar_beta:
            continue
        tag = r.get("tag_name") or ""
        if not tag:
            continue
        if melhor is None or mais_nova(tag, melhor["tag_name"]):
            melhor = r
    if melhor is None:
        return None
    import UsinixVersao
    v, canal = UsinixVersao.separar(melhor["tag_name"])
    return {
        "tag": melhor["tag_name"],
        "versao": ("%s-%s" % (v, canal)).rstrip("-"),
        "texto": ("%s %s" % (v, canal)).strip(),
        "pagina": melhor.get("html_url") or PAGINA,
        "notas": melhor.get("body") or "",
        "ativos": [{"nome": a.get("name", ""), "tamanho": int(a.get("size") or 0),
                    "url": a.get("browser_download_url", ""), "digest": a.get("digest") or ""}
                   for a in melhor.get("assets", [])],
    }


def _abrir_url(url, timeout, aceitar="application/vnd.github+json"):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "Usinix/" + versao_atual(),
                                               "Accept": aceitar})
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except Exception as exc:
        # sem certificados do sistema (algumas instalações): tenta os do certifi, se houver
        if "CERTIFICATE" not in str(exc).upper():
            raise
        import ssl
        import certifi
        ctx = ssl.create_default_context(cafile=certifi.where())
        return urllib.request.urlopen(req, timeout=timeout, context=ctx)


class LimiteDeConsultas(Exception):
    """O GitHub recusou a consulta: 60 por hora, sem login, somando todos os computadores da mesma rede."""

    def __init__(self, libera=0.0):
        super().__init__("limite de consultas do GitHub")
        self.libera = float(libera or 0)


def _limite(exc):
    """LimiteDeConsultas se o erro HTTP for de limite (403 ou 429 com a cota zerada); senão None."""
    if getattr(exc, "code", None) not in (403, 429):
        return None
    cab = getattr(exc, "headers", None) or {}
    if cab.get("X-RateLimit-Remaining") == "0":
        return LimiteDeConsultas(cab.get("X-RateLimit-Reset"))
    if cab.get("Retry-After", "").isdigit():
        return LimiteDeConsultas(time.time() + int(cab.get("Retry-After")))
    return LimiteDeConsultas() if exc.code == 429 else None


def _ler_complemento(info, timeout):
    # o complemento.json publicado ao lado do .zip diz para que base ele serve (arquivo de poucos bytes)
    man = next((a for a in info["ativos"] if a["nome"].endswith("-complemento.json")), None)
    if man is not None:
        try:
            with _abrir_url(man["url"], timeout, aceitar="application/octet-stream") as r:
                info["complemento"] = json.loads(r.read().decode("utf-8"))
        except Exception:
            info["complemento"] = None
    return info


def consultar(timeout=8, aceitar_beta=None):
    """Lê a página de versões. Devolve o dicionário da versão mais nova ou lança a exceção."""
    if aceitar_beta is None:
        aceitar_beta = _params().GetBool("AtualizarBetas", True)
    try:
        with _abrir_url(API, timeout) as r:
            dados = json.loads(r.read().decode("utf-8"))
    except Exception as exc:
        # consulta recusada (limite ou bloqueio só da API): a página de versões não entra no limite
        try:
            return consultar_pagina(timeout)
        except Exception as exc2:
            FreeCAD.Console.PrintLog("Usinix: atualização pela página: {}\n".format(exc2))
        raise _limite(exc) or exc
    info = escolher(dados, aceitar_beta)
    return _ler_complemento(info, timeout) if info is not None else None


def ativos_da_pagina(html):
    """Arquivos publicados, lidos da lista que a página da versão mostra (nome, endereço e SHA-256)."""
    import re
    pedacos = re.split(r'href="(/[^"]+/releases/download/[^"]+)"', html)
    ativos = []
    for caminho, resto in zip(pedacos[1::2], pedacos[2::2]):
        nome = caminho.rsplit("/", 1)[1]
        if any(a["nome"] == nome for a in ativos):
            continue
        sha = re.search(r"sha256:[0-9a-f]{64}", resto)
        ativos.append({"nome": nome, "tamanho": 0, "url": "https://github.com" + caminho,
                       "digest": sha.group(0) if sha else ""})
    return ativos


def consultar_pagina(timeout=8):
    """Versão mais nova pela página de versões, sem a API. Só a versão final mais recente (sem betas)."""
    import re
    with _abrir_url(PAGINA + "/latest", timeout, aceitar="text/html") as r:
        achou = re.search(r"/releases/tag/([^/?#]+)$", r.geturl())
    if not achou:
        raise ValueError("a página de versões não indicou a versão mais nova")
    tag = achou.group(1)
    with _abrir_url("{}/expanded_assets/{}".format(PAGINA, tag), timeout, aceitar="text/html") as r:
        ativos = ativos_da_pagina(r.read().decode("utf-8", "replace"))
    info = escolher([{"tag_name": tag, "html_url": "{}/tag/{}".format(PAGINA, tag)}])
    # sem o código de conferência o arquivo não é oferecido: a janela abre a página para baixar
    info["ativos"] = [a for a in ativos if a["digest"] or a["nome"].endswith(".json")]
    for a in info["ativos"]:
        if a["nome"].endswith(("-complemento.zip", "-installer.exe", ".AppImage")):
            try:
                with _abrir_url(a["url"], timeout, aceitar="application/octet-stream") as r:
                    a["tamanho"] = int(r.headers.get("Content-Length") or 0)     # só o cabeçalho
            except Exception:
                pass
    return _ler_complemento(info, timeout)


MEMORIA = 600                # s: nova verificação neste prazo reaproveita a resposta
_memoria = {"hora": None, "info": None}


def consultar_com_memoria():
    """consultar(), sem repetir a consulta a cada clique."""
    if _memoria["hora"] is not None and time.monotonic() - _memoria["hora"] < MEMORIA:
        return _memoria["info"]
    info = consultar()
    _memoria.update(hora=time.monotonic(), info=info)
    return info


def motivo_do_erro(erro):
    """Por que a verificação falhou, em palavras de quem usa."""
    if isinstance(erro, LimiteDeConsultas):
        quando = " Tente de novo depois das {}.".format(
            time.strftime("%H:%M", time.localtime(erro.libera + 60))) if erro.libera else \
            " Tente de novo mais tarde."
        return "O GitHub limita as consultas por hora de cada rede, e o limite desta foi atingido." + quando
    codigo = getattr(erro, "code", None)
    if codigo:
        return "O GitHub respondeu com erro ({}). Tente de novo mais tarde.".format(codigo)
    return "Não foi possível consultar a página de versões (sem internet ou bloqueado pela rede)."


def ativo_complemento(info):
    """O .zip do complemento, se esta instalação pode atualizar só com ele; senão None."""
    if info is None or not compilada() or not info.get("complemento"):
        return None
    zipa = next((a for a in info["ativos"] if a["nome"].endswith("-complemento.zip")), None)
    if zipa is None:
        return None
    try:
        import UsinixComplemento
        ok, _motivo = UsinixComplemento.compativel(info["complemento"], UsinixComplemento.versao_programa())
    except Exception:
        return None
    return zipa if ok else None


def ativo_completo(info, modo=None):
    """Tamanho do pacote completo deste sistema, para comparar (0 se não houver)."""
    modo = modo or modo_instalacao()
    fim = {"instalador": "-installer.exe", "appimage": ".AppImage"}.get(modo, "-installer.exe")
    a = next((a for a in (info or {}).get("ativos", []) if a["nome"].endswith(fim)), None)
    return a["tamanho"] if a else 0


def tem_novidade(info, atual=None):
    return info is not None and mais_nova(info["versao"], atual or versao_atual())


# ----------------------------------------------------------------------------------- instalação
def modo_instalacao():
    """'instalador' (Windows instalado), 'appimage' (Linux) ou 'manual'."""
    if sys.platform.startswith("win"):
        try:
            casa = FreeCAD.getHomePath()
            if any(n.lower().startswith("uninstall") and n.lower().endswith(".exe")
                   for n in os.listdir(casa)):
                return "instalador"
        except Exception:
            pass
        return "manual"
    if os.environ.get("APPIMAGE"):
        return "appimage"
    return "manual"


def ativo_do_sistema(info, modo=None):
    modo = modo or modo_instalacao()
    fim = {"instalador": "-installer.exe", "appimage": ".AppImage"}.get(modo)
    if not fim or info is None:
        return None
    for a in info["ativos"]:
        if a["nome"].endswith(fim):
            return a
    return None


def baixar(url, destino, digest="", progresso=None, cancelado=None, timeout=30):
    """Baixa em partes para destino (arquivo .parte até terminar) e confere o SHA-256 quando há.

    progresso(feito, total) é chamado a cada parte; cancelado() True interrompe. Devolve destino.
    """
    parte = destino + ".parte"
    h = hashlib.sha256()
    feito = 0
    with _abrir_url(url, timeout, aceitar="application/octet-stream") as r:
        total = int(r.headers.get("Content-Length") or 0)
        with open(parte, "wb") as f:
            while True:
                if cancelado is not None and cancelado():
                    raise InterruptedError("download cancelado")
                bloco = r.read(1024 * 256)
                if not bloco:
                    break
                f.write(bloco)
                h.update(bloco)
                feito += len(bloco)
                if progresso is not None:
                    progresso(feito, total)
    if digest.startswith("sha256:") and h.hexdigest().lower() != digest.split(":", 1)[1].lower():
        os.remove(parte)
        raise ValueError("o arquivo baixado não confere com o publicado (SHA-256 diferente)")
    if os.path.exists(destino):
        os.remove(destino)
    os.replace(parte, destino)
    return destino


def pasta_download():
    p = os.path.join(tempfile.gettempdir(), "Usinix-atualizacao")
    os.makedirs(p, exist_ok=True)
    return p


# ----------------------------------------------------------------------------------- interface
def _qt():
    from PySide import QtCore, QtGui, QtWidgets
    return QtCore, QtGui, QtWidgets


def _resumo_notas(md, limite=1400):
    """Só a parte "Novidades" das notas, em texto simples."""
    linhas = []
    for ln in (md or "").splitlines():
        s = ln.strip()
        if s.startswith("## ") and linhas:
            break
        if s.startswith("#"):
            continue
        linhas.append(ln)
    txt = "\n".join(linhas).strip()
    return txt if len(txt) <= limite else txt[:limite].rsplit("\n", 1)[0] + "\n…"


def janela_principal():
    try:
        import FreeCADGui
        return FreeCADGui.getMainWindow()
    except Exception:
        return None


class AvisoAtualizacao:
    """Janela "Usinix X disponível". Nunca atualiza sem o clique em "Atualizar agora"."""

    def __init__(self, info, automatico=False, parent=None, extras=()):
        QtCore, QtGui, QtWidgets = _qt()
        import UsinixUI as UI
        self.info = info
        self.extras = list(extras or [])
        # a janela aberta com uma versão do Usinix vale para ela, mesmo sem ser mais nova (teste, reinstalação)
        self.principal = info is not None and (tem_novidade(info) or not self.extras)
        self.d = QtWidgets.QDialog(parent or janela_principal())
        d = self.d
        d.setObjectName("UsinixUI")
        d.setWindowTitle("Atualização do Usinix")
        d.setStyleSheet(UI.qss())
        d.setMinimumWidth(460)
        v = QtWidgets.QVBoxLayout(d)
        v.setContentsMargins(18, 16, 18, 14)
        v.setSpacing(10)
        if self.principal:
            titulo = "Usinix {} disponível".format(info["texto"])
            if self.extras:
                titulo += " + " + ", ".join("{} {}".format(r["nome"], i["versao"]) for r, i in self.extras)
        else:
            titulo = ", ".join("{} {}".format(r["nome"], i["versao"]) for r, i in self.extras) + " disponível"
        t = QtWidgets.QLabel(titulo)
        t.setWordWrap(True)
        t.setStyleSheet(UI.tema("color: #003A70; font-size: 13pt; font-weight: 700;"))
        v.addWidget(t)
        atuais = ["Usinix {}".format(versao_atual().replace("-", " "))] + [
            "{} {}".format(r["nome"], i.get("atual", "")) for r, i in self.extras]
        sub = QtWidgets.QLabel("Você está usando: {}. A atualização é opcional.".format(", ".join(atuais)))
        sub.setObjectName("UsinixSub")
        sub.setWordWrap(True)
        v.addWidget(sub)
        notas = QtWidgets.QTextBrowser()
        notas.setOpenExternalLinks(True)
        md = (_resumo_notas(info["notas"]) or "Veja as novidades na página da versão.") if self.principal else ""
        for r, i in self.extras:
            md += "\n\n**{} {}**\n\n{}".format(r["nome"], i["versao"], i.get("notas") or "")
        notas.setMarkdown(md.strip())
        notas.setMinimumHeight(180)
        v.addWidget(notas, 1)
        self.modo = modo_instalacao()
        self.ativo = ativo_do_sistema(info, self.modo) if self.principal else None
        comp = ativo_complemento(info) if self.principal else None
        if comp is not None:
            completo = ativo_completo(info, self.modo)
            self.modo, self.ativo = "complemento", comp
        if not self.principal:
            self.modo = "extras"
        explica = {
            "extras": "Ao atualizar, o Usinix baixa e instala o pacote; a versão nova vale quando o Usinix for "
                      "aberto de novo.{}",
            "complemento": "Ao atualizar, o Usinix baixa só o complemento ({}" + (
                ", em vez dos {:.0f} MB do pacote completo".format(completo / 1e6)
                if comp is not None and completo else "") + "). A versão nova vale quando o Usinix for aberto "
                "de novo; os seus arquivos e preferências não mudam.",
            "instalador": "Ao atualizar, o Usinix baixa o instalador ({}), fecha (perguntando se quer salvar o "
                          "que estiver aberto) e abre o instalador.",
            "appimage": "Ao atualizar, o Usinix baixa o arquivo novo ({}) para a mesma pasta do atual.",
        }.get(self.modo, "Esta instalação não se atualiza sozinha: \"Atualizar agora\" abre a página da versão "
                         "para baixar.")
        tam = ("{:.0f} MB".format(self.ativo["tamanho"] / 1e6) if self.ativo["tamanho"] else
               "tamanho não informado") if self.ativo else ""
        texto = explica.format(tam)
        if self.principal and self.extras:
            texto = ("Primeiro o Usinix instala {} (poucos segundos). ".format(
                ", ".join(r["nome"] for r, _i in self.extras)) + texto)
        ex = QtWidgets.QLabel(texto)
        ex.setObjectName("UsinixSub")
        ex.setWordWrap(True)
        v.addWidget(ex)
        bb = QtWidgets.QHBoxLayout()
        self.pular = None
        if automatico:
            self.pular = QtWidgets.QPushButton("Pular esta versão")
            self.pular.clicked.connect(self._pular)
            bb.addWidget(self.pular)
        bb.addStretch(1)
        self.depois = QtWidgets.QPushButton("Agora não")
        self.depois.clicked.connect(d.reject)
        bb.addWidget(self.depois)
        self.atualizar = QtWidgets.QPushButton("Atualizar agora")
        self.atualizar.setObjectName("UsinixPrimario")
        self.atualizar.setDefault(True)
        self.atualizar.clicked.connect(self._atualizar)
        bb.addWidget(self.atualizar)
        v.addLayout(bb)
        # o Python precisa segurar este objeto enquanto a janela estiver aberta: sem isso ele some da
        # memória e os botões ligados aos métodos dele (Atualizar agora) deixam de responder
        _vivos.append(self)
        d.finished.connect(lambda _r: self in _vivos and _vivos.remove(self))

    def mostrar(self):
        self.d.show()
        self.d.raise_()
        return self

    def _pular(self):
        if self.principal:
            _params().SetString("PularVersao", self.info["tag"])
        for r, i in self.extras:
            _params().SetString("PularVersao_" + _chave_extra(r["nome"]), str(i["versao"]))
        self.d.reject()

    def _atualizar(self):
        pai = self.d.parentWidget()
        self.d.accept()
        ok = instalar_extras(self.extras, parent=pai) if self.extras else True
        if self.principal:
            atualizar(self.info, self.modo, self.ativo, parent=pai)
        elif ok:
            QtWidgets = _qt()[2]
            r = QtWidgets.QMessageBox.question(
                pai or _pai_para_janela(), "Atualização do Usinix",
                "Atualização instalada. Ela vale quando o Usinix abrir de novo.\n\nReabrir o Usinix agora?",
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.Yes)
            if r == QtWidgets.QMessageBox.Yes:
                reabrir()


def _chave_extra(nome):
    return "".join(c for c in nome if c.isalnum())


def instalar_extras(extras, parent=None):
    """Instala os pacotes que se atualizam junto (UsinixExtensoes.registrar_atualizacao). Devolve True se todos
    deram certo; o erro de cada um aparece numa mensagem."""
    QtCore, QtGui, QtWidgets = _qt()
    espera = QtWidgets.QProgressDialog("Atualizando…", None, 0, 0, parent or _pai_para_janela())
    espera.setWindowTitle("Atualização do Usinix")
    espera.setMinimumDuration(0)
    espera.setCancelButton(None)
    espera.show()
    erros = []

    def progresso(texto):
        espera.setLabelText(texto)
        QtWidgets.QApplication.processEvents()
    for reg, info in extras:
        progresso("Atualizando {} para a versão {}…".format(reg["nome"], info["versao"]))
        try:
            reg["instalar"](info, progresso)
        except Exception as exc:
            erros.append("{}: {}".format(reg["nome"], exc))
    espera.close()
    if erros:
        QtWidgets.QMessageBox.warning(parent or _pai_para_janela(), "Atualização do Usinix",
                                      "Não foi possível atualizar:\n\n" + "\n".join(erros))
    return not erros


def atualizar(info, modo=None, ativo=None, parent=None):
    QtCore, QtGui, QtWidgets = _qt()
    modo = modo or modo_instalacao()
    ativo = ativo or ativo_do_sistema(info, modo)
    if modo == "manual" or ativo is None:
        QtGui.QDesktopServices.openUrl(QtCore.QUrl(info["pagina"]))
        QtWidgets.QMessageBox.information(
            parent or _pai_para_janela(), "Atualização do Usinix",
            "Esta instalação não se atualiza sozinha. A página da versão {} foi aberta no navegador: baixe "
            "o arquivo do seu sistema por lá.".format(info["texto"]))
        return "pagina"
    if modo == "appimage":
        pasta = os.path.dirname(os.environ.get("APPIMAGE", "")) or os.path.expanduser("~")
    elif modo == "complemento":
        pasta = pasta_download()
    else:
        pasta = pasta_download()
    destino = os.path.join(pasta, ativo["nome"])
    JanelaDownload(ativo, destino, modo, info.get("texto", ""), parent=parent).iniciar()
    return "baixando"


def _pai_para_janela():
    """Janela modal aberta (ex.: Sobre) ou a principal: uma janela filha da principal ficaria travada
    atrás de um diálogo modal."""
    QtCore, QtGui, QtWidgets = _qt()
    return QtWidgets.QApplication.activeModalWidget() or janela_principal()


def _mb(n):
    return "{:.1f}".format(n / 1e6).replace(".", ",")


def _tempo(seg):
    seg = int(max(0, seg))
    if seg < 60:
        return "menos de 1 min"
    return "cerca de {} min".format(int(round(seg / 60.0)))


class JanelaDownload:
    """Janela de atualização no padrão do Usinix: barra de progresso, MB, velocidade, tempo que falta e
    Cancelar; no fim, o próximo passo (instalar agora ou onde ficou o arquivo) ou o erro, na mesma janela."""

    def __init__(self, ativo, destino, modo, texto_versao="", parent=None):
        QtCore, QtGui, QtWidgets = _qt()
        import UsinixUI as UI
        self.ativo, self.destino, self.modo = ativo, destino, modo
        self.estado = {"feito": 0, "total": ativo.get("tamanho", 0), "erro": None, "fim": False, "cancelar": False}
        self.inicio = None
        self.d = QtWidgets.QDialog(parent or _pai_para_janela())
        d = self.d
        d.setObjectName("UsinixUI")
        d.setWindowTitle("Atualização do Usinix")
        d.setStyleSheet(UI.qss() + UI.tema(
            "QProgressBar { border: 1px solid #DCE4EC; border-radius: 6px; background: #EEF2F6; height: 14px;"
            " text-align: center; color: transparent; }"
            "QProgressBar::chunk { background: #003A70; border-radius: 6px; }"
            "QLabel#UsinixErro { color: #A33A2B; font-weight: 600; }"
            "QLabel#UsinixOk { color: #1E7A4C; font-weight: 600; }"))
        d.setMinimumWidth(480)
        v = QtWidgets.QVBoxLayout(d)
        v.setContentsMargins(18, 16, 18, 14)
        v.setSpacing(10)
        self.texto_versao = texto_versao
        self.titulo = QtWidgets.QLabel("Baixando o Usinix {}".format(texto_versao).strip())
        self.titulo.setStyleSheet(UI.tema("color: #003A70; font-size: 13pt; font-weight: 700;"))
        v.addWidget(self.titulo)
        self.situacao = QtWidgets.QLabel("Preparando o download…")
        self.situacao.setWordWrap(True)
        v.addWidget(self.situacao)
        self.barra = QtWidgets.QProgressBar()
        self.barra.setRange(0, 0)          # até saber o tamanho: barra "andando"
        self.barra.setTextVisible(False)
        v.addWidget(self.barra)
        self.detalhe = QtWidgets.QLabel(ativo.get("nome", ""))
        self.detalhe.setObjectName("UsinixSub")
        self.detalhe.setWordWrap(True)
        v.addWidget(self.detalhe)
        bb = QtWidgets.QHBoxLayout()
        bb.addStretch(1)
        self.secundario = QtWidgets.QPushButton("Cancelar")
        self.secundario.setAutoDefault(False)
        self.secundario.setDefault(False)
        self.secundario.clicked.connect(self._cancelar)
        bb.addWidget(self.secundario)
        self.principal = QtWidgets.QPushButton("")
        self.principal.setObjectName("UsinixPrimario")
        self.principal.setAutoDefault(False)
        self.principal.setVisible(False)
        self.principal.clicked.connect(self._principal)
        bb.addWidget(self.principal)
        v.addLayout(bb)
        self.acao = None
        d.rejected.connect(self._fechou)
        self.t = QtCore.QTimer()
        self.t.setInterval(200)
        self.t.timeout.connect(self._tick)

    # ---------------------------------------------------------------- download em segundo plano
    def _trabalho(self):
        try:
            baixar(self.ativo["url"], self.destino, self.ativo.get("digest", ""),
                   progresso=lambda f, t: self.estado.update(feito=f, total=t or self.estado["total"]),
                   cancelado=lambda: self.estado["cancelar"])
            if self.modo == "complemento":
                import UsinixComplemento
                self.estado["instalada"] = UsinixComplemento.instalar_zip(self.destino)
                # a splash e o reabrir da versão que acabou de entrar (correções chegam já nesta atualização)
                novo = do_complemento_novo("UsinixComplemento")
                if novo is not None and hasattr(novo, "instalar_splash"):
                    novo.instalar_splash(UsinixComplemento.pasta_usuario())
        except Exception as exc:
            self.estado["erro"] = exc
        self.estado["fim"] = True

    def iniciar(self):
        self.inicio = time.time()
        self.estado.update(feito=0, erro=None, fim=False, cancelar=False)
        threading.Thread(target=self._trabalho, daemon=True).start()
        self.t.start()
        if self not in _vivos:
            _vivos.append(self)
        self.d.show()
        self.d.raise_()
        self.d.activateWindow()
        return self

    def _tick(self):
        e = self.estado
        if e["total"] and e["feito"]:
            frac = min(1.0, e["feito"] / float(e["total"]))
            if self.barra.maximum() == 0:
                self.barra.setRange(0, 1000)
            self.barra.setValue(int(1000 * frac))
            dt = max(0.001, time.time() - (self.inicio or time.time()))
            vel = e["feito"] / dt
            falta = (e["total"] - e["feito"]) / vel if vel > 0 else 0
            self.situacao.setText("Baixando… {:.0f}%".format(100 * frac))
            self.detalhe.setText("{} de {} MB · {} MB/s · falta {}".format(
                _mb(e["feito"]), _mb(e["total"]), _mb(vel), _tempo(falta)))
        elif e["feito"]:
            self.situacao.setText("Baixando… {} MB".format(_mb(e["feito"])))
        if not e["fim"]:
            return
        self.t.stop()
        if e["erro"] is not None:
            if isinstance(e["erro"], InterruptedError):
                self._fim_do_objeto()
                self.d.close()
                return
            self._erro(e["erro"])
            return
        self._pronto()

    # ---------------------------------------------------------------- estados finais
    def _erro(self, exc):
        self.barra.setRange(0, 1000)
        self.barra.setValue(0)
        self.situacao.setObjectName("UsinixErro")
        self.situacao.style().unpolish(self.situacao)
        self.situacao.style().polish(self.situacao)
        self.situacao.setText("Não foi possível baixar a atualização.")
        self.detalhe.setText("{}\n\nVerifique a internet e tente de novo, ou baixe pela página de versões:\n{}"
                             .format(exc, PAGINA))
        self.acao = "tentar"
        self.principal.setText("Tentar de novo")
        self.principal.setVisible(True)
        self.secundario.setText("Fechar")
        self._ajustar()

    def _pronto(self):
        self.barra.setRange(0, 1000)
        self.barra.setValue(1000)
        self.situacao.setObjectName("UsinixOk")
        self.situacao.style().unpolish(self.situacao)
        self.situacao.style().polish(self.situacao)
        if self.modo == "complemento":
            self.situacao.setText("Pronto: a atualização foi baixada, conferida e instalada.")
            self.titulo.setText("Usinix {} instalado".format(self.texto_versao).replace("  ", " "))
            self.detalhe.setText("A versão nova vale quando o Usinix for aberto de novo. Reabrir agora fecha o "
                                 "Usinix (ele pergunta se quer salvar o que estiver aberto) e abre de novo.")
            self.acao = "reabrir"
            self.principal.setText("Reabrir agora")
            self.principal.setVisible(True)
            self.secundario.setText("Depois")
            self._ajustar()
            return
        if self.modo == "appimage":
            try:
                os.chmod(self.destino, 0o755)
            except OSError:
                pass
            self.situacao.setText("Pronto: a versão nova foi baixada e conferida.")
            self.titulo.setText("Usinix {} baixado".format(self.texto_versao).replace("  ", " "))
            self.detalhe.setText("Arquivo: {}\nPasta: {}\n\nFeche o Usinix e abra esse arquivo. O arquivo antigo "
                                 "pode ser apagado depois.".format(os.path.basename(self.destino),
                                                                   os.path.dirname(self.destino)))
            self.acao = None
            self.principal.setVisible(False)
            self.secundario.setText("Fechar")
            self._ajustar()
            return
        self.situacao.setText("Pronto: o instalador foi baixado e conferido.")
        self.titulo.setText("Usinix {} pronto para instalar".format(self.texto_versao).replace("  ", " "))
        self.detalhe.setText("Para instalar, o Usinix precisa fechar (ele pergunta se quer salvar o que estiver "
                             "aberto).\n\nSe preferir depois, o instalador fica na pasta:\n{}".format(
                                 os.path.dirname(self.destino)))
        self.acao = "instalar"
        self.principal.setText("Fechar o Usinix e instalar")
        self.principal.setVisible(True)
        self.secundario.setText("Depois")
        self._ajustar()

    def _ajustar(self):
        """Texto com quebra de linha não faz a janela crescer sozinha: calcula a altura e reajusta."""
        QtCore, QtGui, QtWidgets = _qt()
        for lb in (self.situacao, self.detalhe):
            w = max(lb.width(), self.d.width() - 36)
            lb.setMinimumHeight(lb.heightForWidth(w) if lb.hasHeightForWidth() else lb.sizeHint().height())
        self.d.adjustSize()

    # ---------------------------------------------------------------- botões
    def _principal(self):
        if self.acao == "tentar":
            self.situacao.setObjectName("")
            self.situacao.style().unpolish(self.situacao)
            self.situacao.style().polish(self.situacao)
            self.situacao.setText("Preparando o download…")
            self.detalhe.setText(self.ativo.get("nome", ""))
            self.barra.setRange(0, 0)
            self.principal.setVisible(False)
            self.secundario.setText("Cancelar")
            self.iniciar()
        elif self.acao == "instalar":
            self.d.accept()
            self._fim_do_objeto()
            instalar_ao_fechar(self.destino)
        elif self.acao == "reabrir":
            self.d.accept()
            self._fim_do_objeto()
            novo = do_complemento_novo("UsinixAtualizar")
            try:
                if novo is not None and hasattr(novo, "reabrir"):
                    novo.reabrir()
                    return
            except Exception as exc:
                _registrar("reabrir da versão nova falhou: %r" % (exc,))
            reabrir()

    def _cancelar(self):
        if not self.estado["fim"]:
            self.estado["cancelar"] = True
            self.situacao.setText("Cancelando…")
            self.secundario.setEnabled(False)
            return
        self.d.reject()

    def _fechou(self):
        if not self.estado["fim"]:
            self.estado["cancelar"] = True      # fechou a janela no X durante o download
        self._fim_do_objeto()

    def _fim_do_objeto(self):
        if self.estado["fim"] and self in _vivos:
            _vivos.remove(self)


Baixador = JanelaDownload      # nome antigo


_vivos = []


def comando_instalar_depois(caminho, pid, maximizada=False):
    """Comando que espera o Usinix (pid) terminar de fechar e então abre o instalador.

    maximizada: reabre o Usinix já maximizado. O PowerShell de espera roda escondido e o Start-Process
    abria o Usinix como janela normal (o Windows usa o modo de abertura pedido por quem lança no primeiro
    ShowWindow do programa): depois de cada atualização a janela voltava pequena.

    No Windows o instalador pede administrador: subprocess.Popen direto falha (WinError 740, "requer
    elevação") e o Usinix fechava sem instalar nada. Start-Process usa o ShellExecute, que mostra o pedido
    de permissão do Windows (UAC) normalmente."""
    if sys.platform.startswith("win"):
        import ntpath
        import re
        # o getHomePath termina em barra e o caminho saía com barra dupla antes de "bin": tira a repetida,
        # mas mantém as duas do começo de um caminho de rede
        caminho = caminho[:2] + re.sub(r"[\\/]{2,}", lambda m: m.group(0)[0], caminho[2:])
        q = lambda t: t.replace("'", "''")
        log = q(os.path.join(pasta_download(), "atualizacao.log"))
        # espera no máximo 90 s: se o processo antigo demorar a sumir, abre assim mesmo. O resultado vai
        # para atualizacao.log (antes, se o Start-Process falhasse, não ficava rastro nenhum).
        script = ("Wait-Process -Id {pid} -Timeout 90 -ErrorAction SilentlyContinue; "
                  "Start-Sleep -Milliseconds 500; "
                  "try {{ Start-Process -FilePath '{alvo}' -WorkingDirectory '{pasta}'{estilo} -ErrorAction Stop; "
                  "$r = 'aberto' }} catch {{ $r = 'falhou: ' + $_.Exception.Message }}; "
                  "try {{ Add-Content -LiteralPath '{log}' -Encoding UTF8 -Value "
                  "((Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + '  espera (pid {pid}): ' + $r) }} catch {{}}").format(
                      pid=int(pid), alvo=q(caminho), pasta=q(ntpath.dirname(caminho)), log=log,
                      estilo=" -WindowStyle Maximized" if maximizada else "")
        return ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                "-WindowStyle", "Hidden", "-Command", script]
    return ["/bin/sh", "-c", 'while kill -0 {pid} 2>/dev/null; do sleep 0.5; done; exec "$0"'.format(pid=int(pid)),
            caminho]


def _registrar(msg):
    """Anota o que aconteceu na pasta da atualização (atualizacao.log), para achar o motivo se falhar."""
    try:
        import time
        with open(os.path.join(pasta_download(), "atualizacao.log"), "a", encoding="utf-8") as f:
            f.write("%s  %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def _disparar(caminho, popen=None, abrir=None):
    """Abre o instalador. No Windows, pelo ShellExecute (os.startfile), que mostra o pedido de permissão do
    Windows; o Usinix já aceitou fechar e termina logo em seguida, antes de o instalador copiar os arquivos.
    Se o ShellExecute falhar, tenta pelo PowerShell esperando o Usinix fechar."""
    import subprocess
    _registrar("abrir instalador: %s (existe=%s)" % (caminho, os.path.isfile(caminho)))
    if sys.platform.startswith("win"):
        # o instalador herda a pasta de trabalho do Usinix (o atalho abre em ...\bin): sai dela antes, senão o
        # Windows não deixa o instalador trocar a pasta da versão antiga
        try:
            os.chdir(os.path.dirname(caminho) or pasta_download())
        except OSError as exc:
            _registrar("não trocou a pasta de trabalho: %r" % (exc,))
        abrir = abrir or getattr(os, "startfile", None)
        try:
            abrir(caminho)
            _registrar("ShellExecute ok")
            return True
        except Exception as exc:
            _registrar("ShellExecute falhou: %r" % (exc,))
    popen = popen or subprocess.Popen
    cmd = comando_instalar_depois(caminho, os.getpid())
    try:
        flags = 0
        if sys.platform.startswith("win"):
            flags = 0x00000010 | 0x00000200   # NEW_CONSOLE | NEW_PROCESS_GROUP (sem console o PowerShell falhava)
        popen(cmd, close_fds=True, creationflags=flags, stdin=subprocess.DEVNULL,
              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _registrar("processo de espera iniciado: %s" % cmd[0])
        return True
    except Exception as exc:
        _registrar("processo de espera falhou: %r" % (exc,))
        FreeCAD.Console.PrintError("Usinix: não abriu o instalador: {}\n".format(exc))
        return False


def do_complemento_novo(nome):
    """Carrega o módulo `nome` do complemento recém-instalado (pasta do usuário), com outro nome para não
    trocar o que está rodando. Assim a correção que vem na atualização já vale para a própria atualização
    (splash, reabrir). None se não houver ou der erro."""
    try:
        import importlib.util
        import UsinixComplemento
        arq = os.path.join(UsinixComplemento.pasta_usuario(), nome + ".py")
        if not os.path.isfile(arq) or os.path.normcase(os.path.abspath(arq)) == os.path.normcase(
                os.path.abspath(sys.modules[nome].__file__ if nome in sys.modules else "")):
            return None
        spec = importlib.util.spec_from_file_location("_usinix_novo_" + nome, arq)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception as exc:
        _registrar("módulo novo %s não carregou: %r" % (nome, exc))
        return None


def executavel():
    """O programa a abrir de novo: o AppImage, o Usinix.exe ou o executável do FreeCAD da instalação."""
    if os.environ.get("APPIMAGE"):
        return os.environ["APPIMAGE"]
    casa = FreeCAD.getHomePath()
    for nome in ("Usinix.exe", "Prumo3D.exe", "FreeCAD.exe", "usinix", "prumo3d", "FreeCAD", "freecad"):
        p = os.path.join(casa, "bin", nome)
        if os.path.isfile(p):
            return p
    return sys.executable


def janela_maximizada(mw=None):
    """A janela principal está (ou estava, pelas preferências do FreeCAD) maximizada?"""
    try:
        if mw is not None and mw.isVisible():
            return bool(mw.isMaximized() or mw.isFullScreen())
    except Exception:
        pass
    return FreeCAD.ParamGet("User parameter:BaseApp/Preferences/MainWindow").GetBool("Maximized", False)


def reabrir(popen=None, fechar=True, iniciar_destacado=None):
    """Fecha o Usinix (ele pergunta se quer salvar) e, se fechou, abre de novo assim que o processo terminar.

    1.4.2: no Windows o PowerShell lançado pelo subprocess (DETACHED_PROCESS, sem console) não abria o
    programa de novo — o mesmo defeito que já tinha aparecido com o instalador na 0.9.3. Agora vai pelo
    QProcess.startDetached, o mesmo caminho da troca de tema, que funciona; o subprocess fica de reserva,
    com um console próprio (escondido pelo -WindowStyle Hidden)."""
    import subprocess
    mw = janela_principal() if fechar else None
    maximizada = janela_maximizada(mw)
    if mw is not None and not mw.close():
        _registrar("reabrir: fechamento cancelado pelo usuário")
        return False
    cmd = comando_instalar_depois(os.path.normpath(executavel()), os.getpid(), maximizada=maximizada)
    _registrar("reabrir: %s" % cmd[-1])
    if popen is None:
        if iniciar_destacado is None:
            try:
                QtCore = _qt()[0]
                iniciar_destacado = QtCore.QProcess.startDetached
            except Exception:
                iniciar_destacado = None
        if iniciar_destacado is not None:
            try:
                r = iniciar_destacado(cmd[0], list(cmd[1:]))
                ok = r[0] if isinstance(r, tuple) else bool(r)
                _registrar("reabrir: QProcess.startDetached %s" % ("ok" if ok else "falhou"))
                if ok:
                    return True
            except Exception as exc:
                _registrar("reabrir: QProcess.startDetached falhou: %r" % (exc,))
    popen = popen or subprocess.Popen
    try:
        flags = 0
        if sys.platform.startswith("win"):
            flags = 0x00000010 | 0x00000200   # CREATE_NEW_CONSOLE | CREATE_NEW_PROCESS_GROUP
        popen(cmd, close_fds=True, creationflags=flags, stdin=subprocess.DEVNULL,
              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _registrar("reabrir: processo de espera iniciado (subprocess)")
        return True
    except Exception as exc:
        _registrar("reabrir falhou: %r" % (exc,))
        return False


def instalar_ao_fechar(caminho, popen=None, abrir=None):
    """Fecha o Usinix (ele pergunta se quer salvar) e, se fechou, abre o instalador logo depois.
    Se o usuário desistir de fechar, nada acontece."""
    mw = janela_principal()
    if mw is not None and not mw.close():
        _registrar("fechamento cancelado pelo usuário")
        return False
    return _disparar(caminho, popen, abrir)


# ----------------------------------------------------------------------------------- verificação
class Verificacao:
    """Consulta em segundo plano; ao_terminar(info, erro) roda na interface."""

    def __init__(self, ao_terminar):
        QtCore, QtGui, QtWidgets = _qt()
        self.ao_terminar = ao_terminar
        self.res = {"fim": False, "info": None, "erro": None}
        self.t = QtCore.QTimer()
        self.t.setInterval(250)
        self.t.timeout.connect(self._tick)

    def _trabalho(self):
        try:
            self.res["info"] = consultar_com_memoria()
        except Exception as exc:
            self.res["erro"] = exc
        try:
            import UsinixExtensoes
            self.res["extras"] = UsinixExtensoes.consultar_atualizacoes()
        except Exception:
            self.res["extras"] = []
        self.res["fim"] = True

    def iniciar(self):
        threading.Thread(target=self._trabalho, daemon=True).start()
        self.t.start()
        _vivos.append(self)
        return self

    def _tick(self):
        if not self.res["fim"]:
            return
        self.t.stop()
        if self in _vivos:
            _vivos.remove(self)
        try:
            try:
                self.ao_terminar(self.res["info"], self.res["erro"], self.res.get("extras") or [])
            except TypeError as exc:
                if "positional" not in str(exc):
                    raise
                self.ao_terminar(self.res["info"], self.res["erro"])
        except Exception as exc:
            FreeCAD.Console.PrintWarning("Usinix: atualização: {}\n".format(exc))


def verificar_agora(parent=None):
    """Botão "Verificar atualizações" (Sobre): sempre mostra o resultado (e "Procurando…" enquanto isso)."""
    QtCore, QtGui, QtWidgets = _qt()
    espera = QtWidgets.QProgressDialog("Procurando atualizações…", None, 0, 0, parent or _pai_para_janela())
    espera.setWindowTitle("Atualização do Usinix")
    espera.setMinimumDuration(0)
    espera.setCancelButton(None)
    espera.show()

    def fim(info, erro, extras=()):
        espera.close()
        _params().SetFloat("UltimaVerificacao", time.time())
        if extras and (erro is not None or not tem_novidade(info)):
            AvisoAtualizacao(None if erro is not None else info, automatico=False, parent=parent,
                             extras=extras).mostrar()
            return
        if erro is not None:
            QtWidgets.QMessageBox.information(
                parent or janela_principal(), "Atualização do Usinix",
                "{}\n\nEndereço: {}".format(motivo_do_erro(erro), PAGINA))
            return
        if tem_novidade(info):
            AvisoAtualizacao(info, automatico=False, parent=parent, extras=extras).mostrar()
        else:
            QtWidgets.QMessageBox.information(parent or janela_principal(), "Atualização do Usinix",
                                              "Você já está com a versão mais nova ({}).".format(
                                                  versao_atual().replace("-", " ")))

    return Verificacao(fim).iniciar()


def deve_verificar_ao_abrir(agora=None):
    p = _params()
    if not p.GetBool("VerificarAtualizacoes", True) or not compilada():
        return False
    agora = agora or time.time()
    return agora - p.GetFloat("UltimaVerificacao", 0.0) >= INTERVALO


def verificar_ao_abrir():
    """Chamado alguns segundos depois de abrir. Silencioso se não houver novidade ou sem internet."""
    if not deve_verificar_ao_abrir():
        return None

    def fim(info, erro, extras=()):
        _params().SetFloat("UltimaVerificacao", time.time())
        extras = [(r, i) for r, i in extras
                  if str(i["versao"]) != _params().GetString("PularVersao_" + _chave_extra(r["nome"]), "")]
        principal = erro is None and tem_novidade(info) and info["tag"] != _params().GetString("PularVersao", "")
        if not principal and not extras:
            return
        _estado["aviso"] = AvisoAtualizacao(info if principal else None, automatico=True, extras=extras).mostrar()

    return Verificacao(fim).iniciar()


_estado = {"aviso": None}


class CmdVerificarAtualizacoes:
    """Botão da aba Usinix: a mesma verificação do Sobre (Usinix e os pacotes que se atualizam junto)."""

    def GetResources(self):
        import UsinixUtil
        return {"Pixmap": UsinixUtil.icone("usinix_atualizar.svg"), "MenuText": "Verificar atualizações",
                "ToolTip": "Procura versão nova do Usinix (e dos pacotes instalados que se atualizam junto) e "
                           "mostra o que mudou. Nada é instalado sem você clicar em \"Atualizar agora\"."}

    def IsActive(self):
        return True

    def Activated(self):
        verificar_agora()

