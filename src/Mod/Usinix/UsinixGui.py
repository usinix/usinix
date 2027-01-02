# SPDX-License-Identifier: LGPL-2.1-or-later
# Usinix - identidade visual para o FreeCAD.
"""Branding Usinix: título e ícone da janela, splash e aplicação do tema."""

import filecmp
import os
import shutil
import xml.etree.ElementTree as ET

import FreeCAD
import FreeCADGui

try:
    from PySide import QtCore, QtGui, QtWidgets  # FreeCAD 1.x (shim PySide)
except ImportError:  # pragma: no cover
    from PySide2 import QtCore, QtGui, QtWidgets

APP_NAME = "Usinix"
PARAM_PATH = "User parameter:BaseApp/Preferences/Mod/Usinix"
ADDON_DIR = os.path.dirname(os.path.abspath(__file__))
RES_DIR = os.path.join(ADDON_DIR, "Resources")
ICON_PATH = os.path.join(RES_DIR, "icons", "usinix.png")
# Ícone da janela e da barra de tarefas: o mesmo do .exe (quadrado azul cheio; cubo colorido nos tamanhos
# pequenos). Até a 1.31.4 a janela usava o usinix.png, um cubo com muita margem transparente, e na barra de
# tarefas ficava menor que os ícones dos outros programas.
TAMANHOS_ICONE_APP = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def icone_do_app():
    ic = QtGui.QIcon()
    for t in TAMANHOS_ICONE_APP:
        f = os.path.join(RES_DIR, "icons", "usinix_app_%d.png" % t)
        if os.path.isfile(f):
            ic.addFile(f, QtCore.QSize(t, t))
    return ic if not ic.isNull() else QtGui.QIcon(ICON_PATH)
SPLASH_SRC = os.path.join(RES_DIR, "splash_image.png")
# Tema "Usinix Claro": pacote de preferências embutido (share/Gui/PreferencePacks). Até a 1.4.1 o pacote do
# programa se chamava "Prumo Claro" e a 1.4.0 procurava só "Usinix Claro": a abertura parava com "falha ao
# carregar o branding". Os dois nomes valem (o complemento novo pode rodar num programa antigo). A cópia ao lado
# do módulo é aceita para quem roda o módulo solto, fora do programa compilado.
def _caminhos_do_tema():
    for pasta in (os.path.join(FreeCAD.getResourceDir(), "Gui", "PreferencePacks"), ADDON_DIR):
        for nome in ("Usinix Claro", "Prumo Claro"):
            yield os.path.join(pasta, nome, nome + ".cfg")


PACK_CFG = next((c for c in _caminhos_do_tema() if os.path.isfile(c)), next(_caminhos_do_tema()))


def _params():
    return FreeCAD.ParamGet(PARAM_PATH)


def _version_text():
    v = FreeCAD.Version()
    txt = "{}.{}".format(v[0], v[1])
    if len(v) > 2 and v[2]:
        txt += "." + str(v[2])
    return txt


def _addon_version():
    try:
        import re
        txt = open(os.path.join(ADDON_DIR, "package.xml"), encoding="utf-8").read()
        return re.search(r"<version>([^<]+)</version>", txt).group(1)
    except Exception:
        return "?"


# --------------------------------------------------------------------- branding
def apply_window_branding():
    """Troca nome da aplicação, título e ícone da janela principal."""
    if not _params().GetBool("RenameWindow", True):
        return
    app = QtWidgets.QApplication.instance()
    if app is None:
        return
    # O MainWindow do FreeCAD monta o título a partir do applicationName,
    # então os títulos gerados depois (troca de documento) já saem "Usinix".
    app.setApplicationName(APP_NAME)
    icone = icone_do_app()
    app.setWindowIcon(icone)
    mw = FreeCADGui.getMainWindow()
    if mw is not None:
        mw.setWindowIcon(icone)
        doc = FreeCAD.ActiveDocument
        try:
            import UsinixVersao
            base = "{} {}".format(APP_NAME, UsinixVersao.texto())
        except Exception:
            base = APP_NAME
        mw.setWindowTitle("[*] {} - {}".format(doc.Label, base) if doc else base)


# Versões anteriores da splash Usinix (podem ser substituídas sem perguntar)
OLD_SPLASH_MD5 = {"abaffad5496ffefc6199d1d0254842e1", "61d0f7d3152991b3dac6b8989051b9f8",
                  "773d048c6127e686e4f238cdb80a3856"}  # a da 1.20.0 a 1.32.4 (com "1.20.0" fixo)


def _is_old_usinix_splash(path):
    import hashlib
    try:
        return hashlib.md5(open(path, "rb").read()).hexdigest() in OLD_SPLASH_MD5
    except OSError:
        return False


def _rodando_do_complemento():
    """O módulo carregado é o do complemento (atualização só do Usinix, em <dados do usuário>/Mod), e não o
    da instalação. Aí a splash da instalação é a da versão antiga: a do complemento vai para os dados do
    usuário, que o FreeCAD lê antes."""
    try:
        dados = os.path.normcase(os.path.abspath(FreeCAD.getUserAppDataDir()))
        return os.path.normcase(os.path.abspath(ADDON_DIR)).startswith(dados)
    except Exception:
        return False


def install_splash():
    """Copia a splash para <dados do usuário>/Gui/images/splash_image.png.

    O FreeCAD procura esse arquivo antes da splash padrão, então a troca
    aparece a partir da próxima abertura do programa.
    """
    if not _params().GetBool("InstallSplash", True) or not os.path.isfile(SPLASH_SRC):
        return
    dest_dir = os.path.join(FreeCAD.getUserAppDataDir(), "Gui", "images")
    dest = os.path.join(dest_dir, "splash_image.png")
    if "Usinix" in (FreeCAD.ConfigGet("SplashScreen") or "") and not _rodando_do_complemento():
        # programa do Usinix (branding.xml): a splash já vem da instalação. Uma cópia nos dados do
        # usuário teria prioridade e ficaria velha a cada versão — então tira a cópia nossa.
        try:
            if os.path.isfile(dest) and (_params().GetBool("SplashIsOurs", False) or _is_old_usinix_splash(dest)):
                os.remove(dest)
                _params().SetBool("SplashIsOurs", False)
        except OSError as exc:
            FreeCAD.Console.PrintLog("Usinix: splash antiga não removida: {}\n".format(exc))
        return
    try:
        if os.path.isfile(dest) and filecmp.cmp(SPLASH_SRC, dest, shallow=False):
            return
        if os.path.isfile(dest) and not _params().GetBool("SplashIsOurs", False) and not _is_old_usinix_splash(dest):
            # Já existe uma splash personalizada que não é nossa: não sobrescrever.
            FreeCAD.Console.PrintWarning(
                "Usinix: já existe {} — splash Usinix não instalada.\n".format(dest)
            )
            return
        os.makedirs(dest_dir, exist_ok=True)
        shutil.copyfile(SPLASH_SRC, dest)
        _params().SetBool("SplashIsOurs", True)
        FreeCAD.Console.PrintMessage("Usinix: splash instalada (vale na próxima abertura).\n")
    except OSError as exc:
        FreeCAD.Console.PrintWarning("Usinix: não foi possível instalar a splash: {}\n".format(exc))


def remove_splash():
    dest = os.path.join(FreeCAD.getUserAppDataDir(), "Gui", "images", "splash_image.png")
    if os.path.isfile(dest) and _params().GetBool("SplashIsOurs", False):
        os.remove(dest)
    _params().SetBool("SplashIsOurs", False)
    _params().SetBool("InstallSplash", False)


# ------------------------------------------------------------- tema de ícones
ICON_ZIP = os.path.join(RES_DIR, "tema-icones-usinix.zip")
ICON_DIR_PACOTE = os.path.join(RES_DIR, "icones-tema")   # descompactado na instalação (CMake)
BITMAPS = "User parameter:BaseApp/Preferences/Bitmaps"
ICON_PATH_KEY = "CustomPathUsinix"  # lido por BitmapFactory::restoreCustomPaths (prefixo "CustomPath")


def _icon_dir():
    return os.path.join(FreeCAD.getUserAppDataDir(), "UsinixIcones")


def install_icon_theme():
    """Descompacta o tema "Usinix Sóbrio" e o registra antes dos ícones embutidos.

    O FreeCAD lê os caminhos de ícones ao iniciar, então a troca aparece na
    próxima abertura do programa.
    """
    bitmaps = FreeCAD.ParamGet(BITMAPS)
    if not _params().GetBool("IconTheme", True) or not os.path.isfile(ICON_ZIP):
        bitmaps.RemString(ICON_PATH_KEY)
        return
    import zipfile
    # Instalador: o tema já vem descompactado e o branding.xml o registra (ProgramIcons), lido pelo
    # FreeCAD antes de criar qualquer ícone. No tema claro não precisa de mais nada; no escuro, a
    # cópia recolorida vai na frente pelo caminho personalizado.
    if os.path.isdir(ICON_DIR_PACOTE):
        try:
            import UsinixEstilo
            escuro = UsinixEstilo.escuro()
        except Exception:
            escuro = False
        if not escuro:
            bitmaps.RemString(ICON_PATH_KEY)
            return
        stamp = "pacote-{}".format(int(os.path.getmtime(ICON_DIR_PACOTE)))
        try:
            esc = _icon_dir_escuro(ICON_DIR_PACOTE, stamp, os.path.join(FreeCAD.getUserAppDataDir(),
                                                                        "UsinixIconesEscuro"))
            if bitmaps.GetString(ICON_PATH_KEY, "") != esc:
                bitmaps.SetString(ICON_PATH_KEY, esc)
        except OSError as exc:
            FreeCAD.Console.PrintWarning("Usinix: ícones do tema escuro não gerados: {}\n".format(exc))
        return

    dest = _icon_dir()
    stamp = "{}-{}".format(os.path.getsize(ICON_ZIP), int(os.path.getmtime(ICON_ZIP)))
    try:
        if _params().GetString("IconThemeStamp", "") != stamp or not os.path.isdir(dest):
            if os.path.isdir(dest):
                shutil.rmtree(dest, ignore_errors=True)
            os.makedirs(dest, exist_ok=True)
            with zipfile.ZipFile(ICON_ZIP) as z:
                z.extractall(dest)
            _params().SetString("IconThemeStamp", stamp)
            FreeCAD.Console.PrintMessage("Usinix: tema de ícones instalado (vale na próxima abertura).\n")
        try:
            import UsinixEstilo
            if UsinixEstilo.escuro():
                dest = _icon_dir_escuro(dest, stamp)
        except Exception as exc:  # pragma: no cover
            FreeCAD.Console.PrintWarning("Usinix: ícones do tema escuro não gerados: {}\n".format(exc))
        if bitmaps.GetString(ICON_PATH_KEY, "") != dest:
            bitmaps.SetString(ICON_PATH_KEY, dest)
    except (OSError, zipfile.BadZipFile) as exc:
        FreeCAD.Console.PrintWarning("Usinix: tema de ícones não instalado: {}\n".format(exc))


# Contornos azul-marinho/grafite somem no fundo escuro: viram claros nos ícones.
ICONES_ESCURO = {"#1e2a38": "#c9d6e3", "#003a70": "#8cbceb", "#9fb1c4": "#6f8296"}


def _icon_dir_escuro(dest, stamp, esc=None):
    """Cópia recolorida do tema de ícones para o modo escuro."""
    import re
    esc = esc or dest.rstrip("/\\") + "Escuro"
    if _params().GetString("IconThemeStampEscuro", "") == stamp and os.path.isdir(esc):
        return esc
    shutil.rmtree(esc, ignore_errors=True)
    pat = re.compile("|".join(ICONES_ESCURO), re.I)
    for raiz, _dirs, arqs in os.walk(dest):
        alvo = os.path.join(esc, os.path.relpath(raiz, dest))
        os.makedirs(alvo, exist_ok=True)
        for a in arqs:
            src = os.path.join(raiz, a)
            if a.lower().endswith(".svg"):
                with open(src, encoding="utf-8", errors="ignore") as f:
                    txt = f.read()
                with open(os.path.join(alvo, a), "w", encoding="utf-8") as f:
                    f.write(pat.sub(lambda m: ICONES_ESCURO[m.group(0).lower()], txt))
            else:
                shutil.copy2(src, os.path.join(alvo, a))
    _params().SetString("IconThemeStampEscuro", stamp)
    return esc


class CmdTemaEscuro:
    def GetResources(self):
        return {
            "Pixmap": os.path.join(ADDON_DIR, "Resources", "icons", "tema_escuro.svg"),
            "MenuText": "Tema escuro",
            "ToolTip": "Alterna entre o tema claro e o tema escuro (reabre o Usinix)",
        }

    def IsActive(self):
        return True

    def Activated(self):
        import UsinixEstilo
        novo = not UsinixEstilo.escuro()
        mw = FreeCADGui.getMainWindow()
        texto = ("Mudar para o tema {}?\n\nO Usinix será fechado e aberto de novo para aplicar cores e ícones. "
                 "Se houver documentos com alterações, ele pergunta se quer salvar.").format(
                     "escuro" if novo else "claro")
        r = QtWidgets.QMessageBox.question(mw, APP_NAME, texto,
                                           QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No)
        if r != QtWidgets.QMessageBox.Yes:
            return
        aplicar_tema(novo)
        reabrir_freecad()


def aplicar_tema(escuro):
    """Grava a escolha e prepara cores, parâmetros e ícones para a próxima abertura."""
    import UsinixEstilo
    _params().SetBool("TemaEscuro", bool(escuro))
    UsinixEstilo.apply_base_theme_params()
    UsinixEstilo.apply_background(force=True)
    UsinixEstilo.apply_view_colors(force=True)
    install_icon_theme()
    salvar_parametros()


def salvar_parametros():
    """Grava o user.cfg agora: senão a nova janela pode ler a configuração antiga."""
    try:
        FreeCAD.saveParameter()
        return True
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: não foi possível gravar as preferências: {}\n".format(exc))
        return False


def comando_reabrir(pid, exe):
    """Programa e argumentos que esperam este FreeCAD terminar e só então abrem outro."""
    if os.name == "nt":
        ps = ("Wait-Process -Id {pid} -ErrorAction SilentlyContinue; Start-Sleep -Milliseconds 500; "
              "Start-Process -FilePath '{exe}'").format(pid=int(pid), exe=exe.replace("'", "''"))
        return "powershell.exe", ["-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", ps]
    sh = "while kill -0 {pid} 2>/dev/null; do sleep 0.3; done; sleep 0.5; \"{exe}\" >/dev/null 2>&1 &".format(
        pid=int(pid), exe=exe.replace('"', '\\"'))
    return "/bin/sh", ["-c", sh]


def reabrir_freecad():
    """Fecha o FreeCAD (com as perguntas de salvar) e, se fechou mesmo, abre de novo depois que ele sair.

    Antes, a nova janela era aberta antes da antiga fechar: às vezes ela lia o user.cfg antigo e o tema
    não mudava. Agora a nova só abre depois que este processo termina.
    """
    mw = FreeCADGui.getMainWindow()

    def fechar():
        salvar_parametros()
        if not mw.close():          # usuário cancelou ao ser perguntado sobre salvar
            QtWidgets.QMessageBox.information(
                mw, APP_NAME, "Tema gravado. Ele será aplicado na próxima vez que o Usinix abrir.")
            return
        prog, args = comando_reabrir(QtCore.QCoreApplication.applicationPid(),
                                     QtCore.QCoreApplication.applicationFilePath())
        QtCore.QProcess.startDetached(prog, args)

    QtCore.QTimer.singleShot(100, fechar)


class CmdTemaIcones:
    def GetResources(self):
        return {
            "Pixmap": ICON_PATH,
            "MenuText": "Alternar tema de ícones Usinix",
            "ToolTip": "Liga ou desliga o tema de ícones Usinix Sóbrio (vale ao reabrir o Usinix)",
        }

    def Activated(self):
        on = not _params().GetBool("IconTheme", True)
        _params().SetBool("IconTheme", on)
        install_icon_theme()
        QtWidgets.QMessageBox.information(
            FreeCADGui.getMainWindow(), APP_NAME,
            "Tema de ícones Usinix {}.\nFeche e abra o Usinix para ver a mudança.".format(
                "ligado" if on else "desligado"))

    def IsActive(self):
        return True


# ------------------------------------------------------------------------ tema
_SETTERS = {
    "FCUInt": lambda g, n, v: g.SetUnsigned(n, int(v)),
    "FCInt": lambda g, n, v: g.SetInt(n, int(v)),
    "FCFloat": lambda g, n, v: g.SetFloat(n, float(v)),
    "FCBool": lambda g, n, v: g.SetBool(n, v == "1"),
}


def _apply_group(node, path):
    grp = FreeCAD.ParamGet(path)
    for child in node:
        name = child.get("Name")
        if child.tag == "FCParamGroup":
            _apply_group(child, path + "/" + name)
        elif child.tag == "FCText":
            grp.SetString(name, child.text or "")
        elif child.tag in _SETTERS:
            _SETTERS[child.tag](grp, name, child.get("Value"))


OVERLAY_QSS = "Freecad Overlay.qss"


def garantir_overlay_qss():
    """Painel de tarefas sobreposto à vista 3D precisa da folha de estilo do overlay.

    No FreeCAD 27 o painel Tasks fica sobreposto à vista 3D em perfis novos. Sem
    OverlayActiveStyleSheet, o FreeCAD procura "Dark Theme + Dark Background.qss", que
    não existe mais; o painel fica opaco e branco e cobre a peça. Só grava se o valor
    estiver vazio e o arquivo existir na instalação (no 1.1.4 não muda nada visível).
    """
    mw = FreeCAD.ParamGet("User parameter:BaseApp/Preferences/MainWindow")
    caminho = os.path.join(FreeCAD.getResourceDir(), "Gui", "Stylesheets", "overlay", OVERLAY_QSS)
    nosso = os.path.join(FreeCAD.getUserAppDataDir(), "UsinixOverlay.qss").replace("\\", "/")
    atual = mw.GetString("OverlayActiveStyleSheet", "")
    if atual not in ("", OVERLAY_QSS, nosso) or not os.path.isfile(caminho):
        return False
    try:
        with open(caminho, encoding="utf-8") as f:
            css = estilo_sobreposto(f.read())
        antigo = None
        if os.path.isfile(nosso):
            with open(nosso, encoding="utf-8") as f:
                antigo = f.read()
        if antigo != css:
            with open(nosso, "w", encoding="utf-8") as f:
                f.write(css)
        valor = nosso
    except OSError:
        css = antigo = None
        valor = OVERLAY_QSS
    if atual == valor and antigo == css:
        return False
    if atual == valor:
        mw.SetString("OverlayActiveStyleSheet", OVERLAY_QSS)   # mesmo nome, conteúdo novo: força a releitura
    mw.SetString("OverlayActiveStyleSheet", valor)
    return True


def estilo_sobreposto(css):
    """Folha do FreeCAD para os painéis por cima da vista 3D, sem o contorno em volta das letras: ele redesenhava o
    painel como imagem, e com a tela em 125% ou 150% o texto saía borrado. (A legibilidade sobre a peça vem do véu
    atrás das linhas: UsinixPainelLateral.VeuDaArvore.)"""
    return css.replace("qproperty-enableEffect: 1;", "qproperty-enableEffect: 0;") + (
        "\n/* Usinix: linhas encostadas no cabeçalho */\nGui--OverlayTabWidget Gui--TreeWidget { padding: 0; }\n")


def linha_inteira_na_arvore():
    """Seleção da árvore na linha toda. Com só a coluna do nome à mostra o FreeCAD corta o fundo no fim do texto; a
    folga do fundo (ItemBackgroundPadding) maior que o painel tira o corte. Quem já pôs um valor fica com ele."""
    p = FreeCAD.ParamGet("User parameter:BaseApp/Preferences/TreeView")
    if p.GetInt("ItemBackgroundPadding", 0) > 0 and p.GetInt("ItemBackgroundPadding", 0) != 10000:
        return False
    if p.GetInt("ItemBackgroundPadding", 0) != 10000:
        p.SetInt("ItemBackgroundPadding", 10000)
    return True


def _set_light_stylesheet():
    """Escolhe o stylesheet claro que existe na versão instalada."""
    sheets = os.path.join(FreeCAD.getResourceDir(), "Gui", "Stylesheets")
    mw = FreeCAD.ParamGet("User parameter:BaseApp/Preferences/MainWindow")
    for sheet in ("FreeCAD.qss", "FreeCAD Light.qss"):
        if os.path.isfile(os.path.join(sheets, sheet)):
            mw.SetString("StyleSheet", sheet)
            mw.SetString("Theme", "FreeCAD Light")
            mw.SetString("QtStyle", "FreeCAD")
            garantir_overlay_qss()
            return True
    return False


QUALITY = {
    # Anti-aliasing da vista 3D: 0 nenhum, 1 suavização de linha, 2 MSAA 2x,
    # 3 MSAA 4x, 5 MSAA 6x, 4 MSAA 8x (enum Gui::AntiAliasing). Vale para vistas novas.
    "AntiAliasing": 4,
    # Tesselação das peças (Mod/Part): desvio em % do tamanho e ângulo em graus.
    # Padrão do FreeCAD: 0,2 % e 28,65°. Menor = curvas mais lisas, arquivo mais pesado na tela.
    "MeshDeviation": 0.1,
    "MeshAngularDeflection": 12.0,
}


def apply_quality():
    """Linhas suaves (MSAA 8x) e curvas mais lisas. Vale para vistas abertas depois."""
    FreeCAD.ParamGet("User parameter:BaseApp/Preferences/View").SetInt(
        "AntiAliasing", QUALITY["AntiAliasing"])
    part = FreeCAD.ParamGet("User parameter:BaseApp/Preferences/Mod/Part")
    part.SetFloat("MeshDeviation", QUALITY["MeshDeviation"])
    part.SetFloat("MeshAngularDeflection", QUALITY["MeshAngularDeflection"])


def apply_theme():
    root = ET.parse(PACK_CFG).getroot()
    base = root.find("FCParamGroup[@Name='Root']/FCParamGroup[@Name='BaseApp']")
    _apply_group(base, "User parameter:BaseApp")
    _set_light_stylesheet()
    apply_quality()


# -------------------------------------------------------------------- comandos
class CmdAplicarTema:
    def GetResources(self):
        return {
            "Pixmap": ICON_PATH,
            "MenuText": "Aplicar tema Usinix",
            "ToolTip": "Aplica as cores Usinix na interface e na vista 3D",
        }

    def Activated(self):
        apply_theme()
        QtWidgets.QMessageBox.information(
            FreeCADGui.getMainWindow(),
            APP_NAME,
            "Tema Usinix aplicado.\nFeche e abra o Usinix para ver todas as cores.",
        )

    def IsActive(self):
        return True


PAINEIS_ARVORE = ("Combo View", "ComboView", "Tree view", "TreeView", "Model")


def painel_arvore():
    """O painel da árvore do modelo (Visão combinada; ou Árvore, se o usuário separou os painéis)."""
    from PySide import QtWidgets
    mw = FreeCADGui.getMainWindow()
    docks = {d.objectName(): d for d in mw.findChildren(QtWidgets.QDockWidget)}
    for nome in PAINEIS_ARVORE:
        if nome in docks:
            return docks[nome]
    return None


def mostrar_arvore(mostrar=None):
    """Abre (ou fecha, se já estiver à vista) o painel da árvore. Retorna se ficou visível."""
    d = painel_arvore()
    if d is None:
        return False
    if mostrar is None:
        mostrar = not (d.isVisible() and not d.visibleRegion().isEmpty())
    import UsinixPainelLateral
    if not mostrar and UsinixPainelLateral.sobreposto(d):
        UsinixPainelLateral.fechar_arvore()
        return d.isVisible()
    # Pela ação do menu Exibir → Painéis: o FreeCAD grava o estado do painel quando ela é usada
    # (sem disparar a reaplicação do estado de todos os painéis, o que mexeria nos outros).
    act = d.toggleViewAction()
    if act is not None and d.isVisible() != bool(mostrar):
        act.trigger()
    if bool(mostrar) != d.isVisible():
        d.setVisible(bool(mostrar))
    if mostrar:
        d.raise_()
    return d.isVisible()


class CmdArvore:
    def GetResources(self):
        return {
            "Pixmap": "tree-doc-single",
            "MenuText": "Árvore do modelo",
            "ToolTip": "Mostra ou esconde o painel da árvore do modelo (à esquerda). "
                       "Use se o painel foi fechado sem querer.",
        }

    def Activated(self):
        mostrar_arvore()

    def IsActive(self):
        return True


URL_SUGESTAO = "https://usinix.com.br/sugestao.html"


def url_sugestao():
    """Endereço do formulário de sugestões com a versão e o sistema já preenchidos."""
    import sys
    from urllib.parse import urlencode
    try:
        import UsinixVersao
        versao = UsinixVersao.VERSAO
    except Exception:
        versao = ""
    so = "Windows" if sys.platform.startswith("win") else "Linux" if sys.platform.startswith("linux") else "Outro"
    return URL_SUGESTAO + "?" + urlencode({"versao": versao, "so": so})


class CmdSugestao:
    def GetResources(self):
        return {
            "Pixmap": os.path.join(RES_DIR, "icons", "usinix_sugestao.svg"),
            "MenuText": "Enviar sugestão…",
            "ToolTip": "Abre no navegador o formulário para mandar uma ideia, melhoria ou problema",
        }

    def Activated(self):
        from PySide import QtCore, QtGui
        QtGui.QDesktopServices.openUrl(QtCore.QUrl(url_sugestao()))

    def IsActive(self):
        return True


class CmdSobre:
    def GetResources(self):
        return {
            "Pixmap": ICON_PATH,
            "MenuText": "Sobre o Usinix",
            "ToolTip": "Informações sobre esta distribuição",
        }

    def Activated(self):
        import UsinixSobre
        import UsinixVersao
        UsinixSobre.mostrar("{} · base FreeCAD {}".format(UsinixVersao.texto(), _version_text()),
                            "FreeCAD {} (freecad.org)".format(_version_text()),
                            FreeCADGui.getMainWindow())

    def IsActive(self):
        return True


# ------------------------------------------------------------- documentos: backups e modelos
DOC_PREFS = {
    # grupo BaseApp/Preferences/Document
    "bool": {"CreateBackupFiles": True, "UseFCBakExtension": True, "AutoSaveEnabled": True,
             "RecoveryEnabled": True, "SaveThumbnail": True},
    "int": {"CountBackupFiles": 5, "AutoSaveTimeout": 5, "MaxUndoSize": 50},
    "str": {},
}
DOC_PREFS_VERSION = 1


def apply_document_prefs():
    """Backups com data, recuperação a cada 5 min e 50 passos de desfazer (uma vez por versão)."""
    if _params().GetInt("DocPrefsVersao", 0) >= DOC_PREFS_VERSION:
        return
    d = FreeCAD.ParamGet("User parameter:BaseApp/Preferences/Document")
    for k, v in DOC_PREFS["bool"].items():
        d.SetBool(k, v)
    for k, v in DOC_PREFS["int"].items():
        d.SetInt(k, v)
    for k, v in DOC_PREFS["str"].items():
        if not d.GetString(k, ""):
            d.SetString(k, v)
    _params().SetInt("DocPrefsVersao", DOC_PREFS_VERSION)


def apply_template_prefs():
    """Folhas ABNT do Usinix (Resources/folhas) como padrão do Desenho técnico.

    Versões anteriores apontavam para modelos que foram removidos: se a preferência aponta para
    um arquivo que não existe mais, passa a usar a folha ABNT A3. Depois da primeira vez, a
    escolha do usuário é respeitada (ver UsinixFolhas.aplicar_preferencias).
    """
    f = FreeCAD.ParamGet("User parameter:BaseApp/Preferences/Mod/TechDraw/Files")
    for chave in ("TemplateDir", "TemplateFile"):
        cur = f.GetString(chave, "")
        # modelos de versões anteriores (pasta "templates", Sework, Prumo3D/Prumo_*): se o arquivo não existe
        # mais, volta para a folha ABNT do Usinix
        antigo = ("Prumo" in cur or "Sework" in cur or "templates" in cur.replace("\\", "/"))
        if cur and antigo and not os.path.exists(cur):
            f.RemString(chave)
    import UsinixFolhas
    UsinixFolhas.aplicar_preferencias()


class _FolhaObserver:
    """Ao criar uma folha com modelo Usinix, grava a data em dd/mm/aaaa.

    O preenchimento automático do FreeCAD usa o formato do sistema em inglês ("17 Oct 2026").
    """

    def slotCreatedObject(self, obj):
        try:
            if obj.TypeId == "TechDraw::DrawSVGTemplate":
                QtCore.QTimer.singleShot(700, lambda o=obj: _fix_folha_date(o))
            elif obj.TypeId in ("App::Plane", "App::Line"):
                if obj.Document.Restoring:
                    return          # abrindo arquivo: as visíveis são pintadas no fim, as outras ao aparecer
                ref = (obj.Document.Name, obj.Name)
                # a vista do plano pode ainda não existir no instante da criação: tenta de novo
                for atraso in (0, 250, 1000):
                    QtCore.QTimer.singleShot(atraso, lambda r=ref: pintar_origem(*r))
        except Exception:
            pass

    def slotChangedObject(self, obj, prop):
        """Escala automática do TechDraw fora da série normalizada (0,075 = 1:13,3) vira a normalizada logo
        abaixo, e a ESCALA da legenda acompanha as vistas da folha do Usinix."""
        if prop == "Visibility":
            # plano/eixo da origem que aparece: pinta agora (ao abrir, só os visíveis são pintados)
            try:
                if obj.TypeId in ("App::Plane", "App::Line") and obj.Visibility and \
                        getattr(obj, "Role", "") in ORIGEM_PAPEIS and not obj.Document.Restoring:
                    ref = (obj.Document.Name, obj.Name)
                    QtCore.QTimer.singleShot(0, lambda r=ref: pintar_origem(*r))
            except Exception:
                pass
            return
        if prop not in ("Scale", "ScaleType", "Views"):
            return
        try:
            t = obj.TypeId
            if not (t.startswith("TechDraw::DrawView") or t in ("TechDraw::DrawProjGroup", "TechDraw::DrawPage")):
                return
            if prop in ("Scale", "ScaleType") and t != "TechDraw::DrawProjGroupItem" and \
                    getattr(obj, "ScaleType", "") == "Automatic":
                # a escala automática é calculada no recálculo e não avisa os observadores (só a troca do tipo
                # chega): confere depois do recálculo, mais de uma vez
                ref = (obj.Document.Name, obj.Name)
                for ms in (0, 400, 1500):
                    QtCore.QTimer.singleShot(ms, lambda r=ref: _normalizar_escala(*r))
            page = obj if t == "TechDraw::DrawPage" else _pagina_da_vista(obj)
            if page is not None:
                chave = (page.Document.Name, page.Name)
                if chave not in _escala_pendente:
                    _escala_pendente.add(chave)
                    QtCore.QTimer.singleShot(300, lambda c=chave: _escala_da_legenda(*c))
        except Exception:
            pass

    def slotCreatedDocument(self, doc):
        import UsinixUtil
        UsinixUtil.depois_de_abrir(self, doc, self._ao_abrir)

    def slotFinishRestoreDocument(self, doc):
        import UsinixUtil
        UsinixUtil.depois_de_abrir(self, doc, self._ao_abrir)

    def _ao_abrir(self, doc):
        try:
            import UsinixNomeAntigo
            UsinixNomeAntigo.migrar_documento(doc)      # arquivos de até a 1.20.0 (nome antigo)
        except Exception as exc:
            FreeCAD.Console.PrintWarning("Usinix: nome antigo no documento: {}\n".format(exc))
        try:
            nome = doc.Name
            QtCore.QTimer.singleShot(300, lambda n=nome: _pintar_origens_se_aberto(n))
        except Exception:
            pass


def _pintar_origens_se_aberto(nome):
    """O documento pode ter sido fechado antes do timer (ex.: aberto e fechado em seguida)."""
    if nome in FreeCAD.listDocuments():
        pintar_origens(FreeCAD.getDocument(nome), so_visiveis=True)


# Planos e eixos da origem no azul Usinix; ao passar o mouse ficam no amarelo de destaque
# (HighlightColor, definido no tema). O padrão do FreeCAD é vermelho/verde/azul por eixo.
ORIGEM_PAPEIS = ("XY_Plane", "XZ_Plane", "YZ_Plane", "X_Axis", "Y_Axis", "Z_Axis")


def cor_origem():
    import UsinixEstilo
    return "#8CBCEB" if UsinixEstilo.escuro() else UsinixEstilo.NAVY


def pintar_origem(doc_name, obj_name):
    """Pinta um plano/eixo da origem no azul Usinix.

    O FreeCAD 1.1 fixa a cor dos planos da origem ao criar a vista, a partir das cores
    dos eixos X/Y/Z (vermelho, verde, azul), e ignora mudanças em ShapeColor. Trocar as
    cores dos eixos mudaria também o indicador de eixos do canto. Por isso a Usinix pinta
    o material do próprio plano na cena 3D (nada é gravado no arquivo). O destaque ao
    passar o mouse continua no amarelo de HighlightColor.
    """
    if not _params().GetBool("CoresOrigemUsinix", True):
        return False
    try:
        from pivy import coin
        doc = FreeCAD.getDocument(doc_name)
        obj = doc.getObject(obj_name) if doc else None
        if obj is None or getattr(obj, "Role", "") not in ORIGEM_PAPEIS:
            return False
        vo = obj.ViewObject
        if vo is None:
            return False
        c = QtGui.QColor(cor_origem())
        rgb = (c.redF(), c.greenF(), c.blueF())
        materiais = _materiais_coin(vo.RootNode, coin, [])
        n = 0
        for mat in materiais:
            mat.diffuseColor.setValue(*rgb)
            mat.ambientColor.setValue(*rgb)
            if mat.transparency.getNum() and mat.transparency[0] > 0.8:
                mat.transparency.setValue(0.72)  # 0,85 do FreeCAD some no fundo claro
            n += 1
        return n > 0
    except Exception as exc:
        FreeCAD.Console.PrintLog("Usinix: cor da origem: {}\n".format(exc))
        return False


IGNORAR_NOS = ("PlacementIndicator", "3DAnnotation")


def _materiais_coin(no, coin, acc):
    """Materiais da cena do plano, entrando nos nodekits (SoShapeScale) e pulando o
    indicador de posicionamento, que tem cores próprias."""
    nome = no.getTypeId().getName().getString()
    if any(k in nome for k in IGNORAR_NOS):
        return acc
    if no.isOfType(coin.SoMaterial.getClassTypeId()):
        acc.append(no)
    filhos = no.getChildren()
    if filhos is not None:
        for i in range(filhos.getLength()):
            _materiais_coin(filhos[i], coin, acc)
    return acc


def pintar_origens(doc, so_visiveis=False):
    """Pinta os planos e eixos da origem do documento. so_visiveis: só os que aparecem (ao abrir um arquivo
    com 200 corpos eram 1.200 objetos de origem, 15 s); os outros são pintados quando aparecem."""
    for o in doc.Objects:
        if getattr(o, "Role", "") in ORIGEM_PAPEIS:
            if so_visiveis and not getattr(o, "Visibility", True):
                continue
            pintar_origem(doc.Name, o.Name)


def _fix_folha_date(obj):
    import re
    import time
    try:
        if not any(n in (obj.Template or "") for n in ("Usinix", "Prumo")):
            return
        et = dict(obj.EditableTexts)
        if "data" in et and not re.match(r"^\d{2}/\d{2}/\d{4}$", et["data"].strip()):
            et["data"] = time.strftime("%d/%m/%Y")
            obj.EditableTexts = et
    except Exception as exc:
        if "deleted" in str(exc):
            return  # a folha (ou o documento) foi fechada antes do ajuste adiado
        FreeCAD.Console.PrintWarning("Usinix: data da folha: {}\n".format(exc))


_escala_pendente = set()


def _pagina_da_vista(v):
    for o in getattr(v, "InList", []) or []:
        if o.TypeId == "TechDraw::DrawPage":
            return o
        if o.TypeId == "TechDraw::DrawProjGroup":
            for p in o.InList:
                if p.TypeId == "TechDraw::DrawPage":
                    return p
    return None


def _modelo_usinix(page):
    try:
        return any(n in (page.Template.Template or "") for n in ("Usinix", "Prumo"))
    except Exception:
        return False


def _normalizar_escala(doc_name, obj_name):
    try:
        import UsinixFolhas
        o = FreeCAD.getDocument(doc_name).getObject(obj_name)
        if o is None or getattr(o, "ScaleType", "") != "Automatic":
            return
        try:
            if "Touched" in o.State:
                o.Document.recompute()
        except Exception:
            pass
        e = float(o.Scale)
        n = UsinixFolhas.escala_normal(e)
        if abs(n - e) > 1e-9 * max(1.0, e):
            o.ScaleType = "Custom"
            o.Scale = n
            o.Document.recompute()
    except Exception as exc:
        if "deleted" not in str(exc):
            FreeCAD.Console.PrintLog("Usinix: escala normalizada: %s\n" % exc)


def _escala_da_legenda(doc_name, page_name):
    _escala_pendente.discard((doc_name, page_name))
    try:
        import UsinixFolhas
        page = FreeCAD.getDocument(doc_name).getObject(page_name)
        if page is not None and _modelo_usinix(page):
            UsinixFolhas.escrever_escala(page)
    except Exception as exc:
        if "deleted" not in str(exc) and "not exist" not in str(exc):
            FreeCAD.Console.PrintLog("Usinix: escala da legenda: %s\n" % exc)


_folha_obs = {"obj": None}


def install_folha_observer():
    if _folha_obs["obj"] is None:
        _folha_obs["obj"] = _FolhaObserver()
        FreeCAD.addDocumentObserver(_folha_obs["obj"])
    _pdf_com_folha_aberta()


def _pdf_com_folha_aberta():
    """TechDrawGui.exportPageAsPdf de folha nunca aberta (macro, conexão de IA) gravava o PDF sem as vistas no lugar
    e sem a legenda: abre a folha e espera as vistas antes de exportar."""
    try:
        import TechDrawGui
    except Exception:
        return
    original = TechDrawGui.exportPageAsPdf
    if getattr(original, "_usinix", False):
        return

    def exportar(page, caminho, *args, **kw):
        try:
            import UsinixVistas
            UsinixVistas.folha_desenhada(page)
        except Exception as exc:
            FreeCAD.Console.PrintLog("Usinix: abrir a folha antes do PDF: %s\n" % exc)
        return original(page, caminho, *args, **kw)
    exportar._usinix = True
    exportar._original = original
    exportar.__doc__ = original.__doc__
    TechDrawGui.exportPageAsPdf = exportar


# ------------------------------------------------------------- splash por tempo mínimo
def _process_start():
    """Hora (epoch) em que o FreeCAD foi aberto; no Windows lê do próprio processo."""
    import time
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.windll.kernel32
        c, e, kt, u = (wintypes.FILETIME() for _ in range(4))
        if k.GetProcessTimes(k.GetCurrentProcess(), ctypes.byref(c), ctypes.byref(e), ctypes.byref(kt), ctypes.byref(u)):
            val = (c.dwHighDateTime << 32) | c.dwLowDateTime
            return val / 1e7 - 11644473600.0
    except Exception:
        pass
    return time.time()


_splash_hold = {"obj": None, "copy": None}


def _splash_copy_close():
    cp = _splash_hold.get("copy")
    _splash_hold["copy"] = None
    if cp is not None:
        try:
            cp.close()
            cp.deleteLater()
        except RuntimeError:
            pass


class _SplashHold(QtCore.QObject):
    """Quando o FreeCAD fecha a splash, mostra uma cópia no mesmo lugar até o tempo mínimo.

    O objeto e a cópia ficam presos à aplicação, não à splash: o FreeCAD apaga a splash
    original logo depois de fechá-la, e levaria junto o cronômetro.
    """

    def __init__(self, splash, until):
        super().__init__(QtWidgets.QApplication.instance())
        self.splash = splash
        self.until = until
        self.done = False
        splash.installEventFilter(self)

    def eventFilter(self, obj, ev):
        if not self.done and obj is self.splash and ev.type() in (QtCore.QEvent.Hide, QtCore.QEvent.Close):
            self.done = True
            import time
            rest = self.until - time.time()
            if rest > 0.1:
                cp = QtWidgets.QSplashScreen(self.splash.pixmap(), QtCore.Qt.WindowStaysOnTopHint)
                cp.setGeometry(self.splash.geometry())
                cp.show()
                cp.raise_()
                cp.repaint()
                _splash_hold["copy"] = cp
                QtCore.QTimer.singleShot(int(rest * 1000), _splash_copy_close)
            # rede de segurança: nunca deixar a cópia presa
            QtCore.QTimer.singleShot(int(max(rest, 0) * 1000) + 3000, _splash_copy_close)
        return False


def hold_splash():
    secs = min(_params().GetFloat("SplashSegundos", 3.0), 10.0)
    if secs <= 0:
        return
    app = QtWidgets.QApplication.instance()
    splash = next((w for w in app.topLevelWidgets()
                   if isinstance(w, QtWidgets.QSplashScreen) and w.isVisible()), None)
    if splash is None:
        return
    _splash_hold["obj"] = _SplashHold(splash, _process_start() + secs)


# ------------------------------------------------------------- modo distribuição
DEV_DOCKS = ("Python console", "Report view")


def apply_modo_distribuicao(on=None):
    """Esconde (ou mostra) console Python e Relatório, que o usuário final não usa.

    Sem escolha do usuário (menu Usinix → Modo distribuição, ou Preferências → "Mostrar Relatório e
    console Python"): os dois começam fechados. Com o modo distribuição desligado de propósito, os dois
    aparecem (uso de quem programa)."""
    mw = FreeCADGui.getMainWindow()
    if mw is None:
        return
    if on is None:
        on = _params().GetBool("ModoDistribuicao", True)
    esconder = {n: bool(on) for n in DEV_DOCKS}
    for dock in mw.findChildren(QtWidgets.QDockWidget):
        if dock.objectName() in esconder:
            dock.setVisible(not esconder[dock.objectName()])


class CmdModoDistribuicao:
    def GetResources(self):
        return {
            "Pixmap": ICON_PATH,
            "MenuText": "Modo distribuição",
            "ToolTip": "Liga/desliga o modo para usuário final: esconde o console Python e o Relatório",
            "Checkable": _params().GetBool("ModoDistribuicao", True),
        }

    def Activated(self, checked=None):
        on = bool(checked) if checked is not None else not _params().GetBool("ModoDistribuicao", True)
        _params().SetBool("ModoDistribuicao", on)
        apply_modo_distribuicao(on)

    def IsActive(self):
        return True


class CmdRemoverSplash:
    def GetResources(self):
        return {
            "Pixmap": ICON_PATH,
            "MenuText": "Voltar à splash original",
            "ToolTip": "Remove a splash Usinix e restaura a do FreeCAD",
        }

    def Activated(self):
        remove_splash()
        FreeCAD.Console.PrintMessage("Usinix: splash original restaurada.\n")

    def IsActive(self):
        return True


class CmdBarrasClassicas:
    def GetResources(self):
        return {
            "Pixmap": ICON_PATH,
            "MenuText": "Alternar faixa Usinix / barras clássicas",
            "ToolTip": "Liga ou desliga a faixa de ferramentas Usinix",
        }

    def Activated(self):
        import UsinixRibbon

        if UsinixRibbon._state["ribbon"] is not None:
            UsinixRibbon.uninstall(restore_toolbars=True)
            _params().SetBool("RibbonEnabled", False)
        else:
            UsinixRibbon.install()
            _params().SetBool("RibbonEnabled", True)

    def IsActive(self):
        return True


COMMANDS = ["Usinix_AplicarTema", "Usinix_Sobre", "Usinix_Sugestao"]
MENU_EXTRA = ["Usinix_TemaIcones", "Usinix_BarrasClassicas", "Usinix_RemoverSplash"]


def register_commands():
    FreeCADGui.addCommand("Usinix_AplicarTema", CmdAplicarTema())
    FreeCADGui.addCommand("Usinix_Sobre", CmdSobre())
    FreeCADGui.addCommand("Usinix_Sugestao", CmdSugestao())
    try:
        import UsinixAtualizar
        FreeCADGui.addCommand("Usinix_VerificarAtualizacoes", UsinixAtualizar.CmdVerificarAtualizacoes())
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: atualizações: {}\n".format(exc))
    try:
        import UsinixPreferencias
        UsinixPreferencias.registrar()
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: preferências: {}\n".format(exc))
    FreeCADGui.addCommand("Usinix_Arvore", CmdArvore())
    FreeCADGui.addCommand("Usinix_RemoverSplash", CmdRemoverSplash())
    FreeCADGui.addCommand("Usinix_BarrasClassicas", CmdBarrasClassicas())
    FreeCADGui.addCommand("Usinix_TemaIcones", CmdTemaIcones())
    FreeCADGui.addCommand("Usinix_ModoDistribuicao", CmdModoDistribuicao())
    FreeCADGui.addCommand("Usinix_TemaEscuro", CmdTemaEscuro())
    try:
        import UsinixInicio
        FreeCADGui.addCommand("Usinix_Inicio", UsinixInicio.CmdInicio())
        UsinixInicio.registrar_comecar()
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: tela inicial indisponível: {}\n".format(exc))
    for modulo, registro in (("UsinixCotas", lambda m: FreeCADGui.addCommand("Usinix_Cotas", m.CmdCotas())),
                             ("UsinixMassa", lambda m: FreeCADGui.addCommand("Usinix_Massa", m.CmdMassa())),
                             ("UsinixModelos", lambda m: FreeCADGui.addCommand("Usinix_Modelo", m.CmdModelo())),
                             ("UsinixInterferencia", lambda m: FreeCADGui.addCommand("Usinix_Interferencia",
                                                                                    m.CmdInterferencia())),
                             ("UsinixCopiarProjeto", lambda m: FreeCADGui.addCommand("Usinix_CopiarProjeto",
                                                                                    m.CmdCopiarProjeto())),
                             ("UsinixVariantes", lambda m: FreeCADGui.addCommand("Usinix_Variantes",
                                                                                m.CmdVariantes())),
                             ("UsinixChapa", lambda m: (FreeCADGui.addCommand("Usinix_ChapaDXF", m.CmdChapaDXF()),
                                                       FreeCADGui.addCommand("Usinix_TabelaK", m.CmdTabelaK()))),
                             ("UsinixPropriedades", lambda m: (FreeCADGui.addCommand("Usinix_Propriedades",
                                                                                    m.CmdPropriedades()),
                                                              m.install())),
                             ("UsinixBOM", lambda m: FreeCADGui.addCommand("Usinix_ListaMateriais",
                                                                          m.CmdListaMateriais())),
                             ("UsinixFolhas", lambda m: (FreeCADGui.addCommand("Usinix_NovaFolha", m.CmdNovaFolha()),
                                                        FreeCADGui.addCommand("Usinix_EditarLegenda",
                                                                              m.CmdEditarLegenda()))),
                             ("UsinixInserirDesenho", lambda m: m.registrar_comandos()),
                             ("UsinixLinhaDupla", lambda m: m.registrar_comandos()),
                             ("UsinixVistas", lambda m: m.registrar_comandos()),
                             ("UsinixBaloes", lambda m: m.registrar_comandos()),
                             ("UsinixFolhaPeca", lambda m: m.registrar_comandos()),
                             ("UsinixFabrica", lambda m: m.registrar_comandos()),
                             ("UsinixAnotacao", lambda m: m.registrar_comandos()),
                             ("UsinixArredondar", lambda m: m.registrar_comandos()),
                             ("UsinixBarraVarredura", lambda m: m.registrar_comandos()),
                             ("UsinixMangueiraGui", lambda m: m.registrar_comandos()),
                             ("UsinixComponentes", lambda m: m.registrar_comandos()),
                             ("UsinixDutos", lambda m: m.registrar_comandos()),
                             ("UsinixDireto", lambda m: m.registrar_comandos()),
                             ("UsinixExplosao", lambda m: m.registrar_comandos()),
                             ("UsinixPainelLateral", lambda m: m.registrar_comandos()),
                             ("UsinixInspetor", lambda m: m.registrar_comandos()),
                             ("UsinixMedir", lambda m: m.registrar_comandos()),
                             ("UsinixPiso", lambda m: m.registrar_comandos()),
                             ("UsinixCorteEstrutura", lambda m: m.registrar_comandos()),
                             ("UsinixPecaNaFace", lambda m: m.registrar_comandos()),
                             ("UsinixBuscaComandos", lambda m: m.registrar_comandos()),
                             ("UsinixAnotacoes", lambda m: m.registrar_comandos()),
                             ("UsinixAjustes", lambda m: m.registrar_comandos()),
                             ("UsinixEstrutura", lambda m: (
                                 FreeCADGui.addCommand("Usinix_Estrutura", m.CmdEstrutura()),
                                 FreeCADGui.addCommand("Usinix_TrocarPerfil", m.CmdTrocarPerfil()),
                                 FreeCADGui.addCommand("Usinix_ListaDeCorte", m.CmdListaDeCorte()),
                                 FreeCADGui.addCommand("Usinix_AtualizarEstrutura", m.CmdAtualizarEstrutura()),
                                 FreeCADGui.addCommand("Usinix_EditarEstrutura", m.CmdEditarEstrutura()),
                                 FreeCADGui.addCommand("Usinix_Cantos", m.CmdCantos()))),
                             ("UsinixEstruturaExtras", lambda m: m.registrar_comandos()),
                             ("UsinixPadraoEstrutura", lambda m: m.registrar_comandos()),
                             ("UsinixTrabalhosBarra", lambda m: m.registrar_comandos()),
                             ("UsinixIA", lambda m: m.registrar_comandos()),
                             ("UsinixSecaoPersonalizada", lambda m: FreeCADGui.addCommand(
                                 "Usinix_SecaoPersonalizada", m.CmdSecaoPersonalizada())),
                             ("UsinixAnaliseVista", lambda m: FreeCADGui.addCommand("Usinix_AnaliseEstrutura",
                                                                                  m.CmdAnaliseEstrutura())),
                             ("UsinixFEMBancada", lambda m: m.registrar_comandos()),
                             ("UsinixValidacao", lambda m: m.registrar_comandos()),
                             ("UsinixDetalhe", lambda m: m.registrar_comandos()),
                             ("UsinixEsqueletoMEF", lambda m: m.registrar_comandos()),
                             ("UsinixIsolarSolido", lambda m: m.registrar_comandos()),
                             ("UsinixSimplificar", lambda m: m.registrar_comandos()),
                             ("UsinixVersoes", lambda m: m.registrar_comandos()),
                             ("UsinixRegua", lambda m: (
                                 FreeCADGui.addCommand("Usinix_ReguaHistorico", m.CmdRegua()),
                                 FreeCADGui.getMainWindow().workbenchActivated.connect(m.ao_trocar_bancada),
                                 m.instalar_na_arvore())),
                             ("UsinixReferencias", lambda m: FreeCADGui.addCommand("Usinix_ReferenciasAuto",
                                                                                 m.CmdReferenciasAuto())),
                             ("UsinixEsboco3D", lambda m: FreeCADGui.addCommand("Usinix_Esboco3D",
                                                                              m.CmdEsboco3D())),
                             ("UsinixTubulacao", lambda m: FreeCADGui.addCommand("Usinix_Tubulacao",
                                                                               m.CmdTubulacao())),
                             ("UsinixIsometrico", lambda m: FreeCADGui.addCommand("Usinix_IsometricoTubulacao",
                                                                                m.CmdIsometrico())),
                             ("UsinixAssistenteEstrutura", lambda m: FreeCADGui.addCommand(
                                 "Usinix_AssistenteEstrutura", m.CmdAssistenteEstrutura())),
                             ("UsinixFixadores", lambda m: FreeCADGui.addCommand("Usinix_Fixador", m.CmdFixador())),
                             ("UsinixInserirEsboco", lambda m: m.registrar_comandos()),
                             ("UsinixMontagem", lambda m: m.registrar_comandos()),
                             ("UsinixContexto", lambda m: m.registrar_comandos())):
        try:
            registro(__import__(modulo))
        except Exception as exc:
            FreeCAD.Console.PrintWarning("Usinix: {} indisponível: {}\n".format(modulo, exc))
    try:
        import UsinixFEM
        FreeCADGui.addCommand("Usinix_AssistenteFEM", UsinixFEM.CmdAssistenteFEM())
        import UsinixTestes
        FreeCADGui.addCommand("Usinix_Testes", UsinixTestes.CmdTestes())
        import UsinixTutorial
        FreeCADGui.addCommand("Usinix_Tutorial", UsinixTutorial.CmdTutorial())
        FreeCADGui.addCommand("Usinix_TutorialEstrutura", UsinixTutorial.CmdTutorialEstrutura())
        import UsinixGuiaMigracao
        FreeCADGui.addCommand("Usinix_GuiaMigracao", UsinixGuiaMigracao.CmdGuiaMigracao())
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: assistente de simulação indisponível: {}\n".format(exc))


def install_translations():
    """Tradução pt-BR Usinix com prioridade sobre a oficial (ver UsinixI18n)."""
    try:
        import UsinixI18n

        UsinixI18n.install()
        try:
            import UsinixErros
            UsinixErros.instalar()       # erros das operações (texto cru do FreeCAD) em português
        except Exception as exc:
            FreeCAD.Console.PrintWarning("Usinix: tradução dos erros não aplicada: {}\n".format(exc))
        mw = FreeCADGui.getMainWindow()
        if mw is not None:
            mw.workbenchActivated.connect(UsinixI18n.on_workbench)
            mw.workbenchActivated.connect(proteger_plano_de_trabalho)
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: tradução não aplicada: {}\n".format(exc))


def proteger_plano_de_trabalho(_nome=None):
    """A bancada BIM liga o observador do plano de trabalho do Draft, que atualiza a grade quando a vista
    ativa muda. Fechando um documento, essa atualização pode pegar a vista que está sendo destruída e
    derrubar o programa (getCameraNode numa vista morta). No Usinix o BIM é uma aba e continua ativo nas
    abas sem bancada própria: a atualização passa a esperar o fechamento terminar e só roda se a vista
    ativa ainda for de um documento aberto."""
    import sys
    wp = sys.modules.get("WorkingPlane")
    if wp is None or getattr(wp, "_usinix_protegido", False) or not hasattr(wp, "_update_gui"):
        return False
    original = wp._update_gui

    def _vista_viva():
        try:
            gd = FreeCADGui.ActiveDocument
            if gd is None or gd.Document.Name not in FreeCAD.listDocuments():
                return False
            v = gd.ActiveView
            return v is not None and "View3DInventor" in str(type(v))
        except Exception:
            return False

    def _rodar():
        if _vista_viva():
            original()

    def _update_gui_seguro():
        from PySide import QtCore
        QtCore.QTimer.singleShot(150, _rodar)

    wp._update_gui = _update_gui_seguro
    wp._usinix_protegido = True
    return True


def _start_ribbon():
    if not _params().GetBool("RibbonEnabled", True):
        return
    try:
        import UsinixRibbon

        UsinixRibbon.install()
    except Exception as exc:
        FreeCAD.Console.PrintError("Usinix: falha ao montar a faixa: {}\n".format(exc))
    try:
        import UsinixBarraVista

        UsinixBarraVista.instalar()
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: barra de vistas: {}\n".format(exc))
    try:
        import UsinixNovoEsboco

        UsinixNovoEsboco.instalar()
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: planos do novo esboço: {}\n".format(exc))
    try:
        import UsinixCaixaS

        UsinixCaixaS.instalar()
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: caixa da tecla S: {}\n".format(exc))
    try:
        import UsinixRodaSegura

        UsinixRodaSegura.instalar()
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: roda do mouse nos campos: {}\n".format(exc))
    try:
        import UsinixCampoSemSetas

        UsinixCampoSemSetas.instalar()
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: campos numéricos sem setas: {}\n".format(exc))
    try:
        import UsinixTitulo

        UsinixTitulo.instalar()
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: título da janela: {}\n".format(exc))


def _start_ferramentas():
    """Menu de contexto pela seleção e duplo clique para as cotas da operação."""
    try:
        import UsinixCena
        UsinixCena.instalar()        # texturas e efeitos gravados nos arquivos aparecem ao abrir
    except Exception as exc:
        FreeCAD.Console.PrintLog("Usinix: efeitos da vista: {}\n".format(exc))
    try:
        import UsinixFolhas
        UsinixFolhas.acompanhar_texto_cotas()   # mudar o texto das cotas nas preferências muda o desenho aberto
    except Exception as exc:
        FreeCAD.Console.PrintLog("Usinix: texto das cotas: {}\n".format(exc))
    try:
        import UsinixFEMBancada
        UsinixFEMBancada.instalar()             # o resultado do MEF guarda de que modelo ele é
    except Exception as exc:
        FreeCAD.Console.PrintLog("Usinix: assinatura do MEF: {}\n".format(exc))
    for modulo in ("UsinixContexto", "UsinixCotas", "UsinixGrade", "UsinixAnotacao"):
        try:
            __import__(modulo).install()
        except Exception as exc:
            FreeCAD.Console.PrintWarning("Usinix: {}: {}\n".format(modulo, exc))
    instalar_ajuste_ao_sair_do_esboco()
    instalar_menu_sobre()
    try:
        aplicar_bancadas_padrao()
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: bancadas padrão: {}\n".format(exc))
    try:
        import UsinixDWG
        UsinixDWG.instalar()                    # ODA como conversor de DWG e aviso em português
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: conversor de DWG: {}\n".format(exc))
    silenciar_vtk()


def silenciar_vtk():
    """Achado 74: a simulação abria a janela "vtkOutputWindow" com avisos internos do VTK em inglês (por exemplo
    "vtkArrayCalculator... Variable name is not valid"), que não dizem nada a quem usa o Usinix. O Python do VTK usa a
    mesma biblioteca do FreeCAD, então desligar aqui desliga para a simulação inteira."""
    try:
        from vtkmodules.vtkCommonCore import vtkObject, vtkOutputWindow
    except Exception:
        return False
    vtkObject.GlobalWarningDisplayOff()
    try:
        vtkOutputWindow.GetInstance().SetDisplayModeToNever()
    except Exception:
        pass
    return True


class _ManipuladorMenu:
    """Ajuda → Sobre abre o Sobre do Usinix (o do FreeCAD, com créditos e licenças, fica no botão
    "Licenças e bibliotecas" do Sobre do Usinix)."""

    def modifyMenuBar(self):
        # Vista: editor de materiais (a bancada Materiais fica desligada) e o botão da árvore
        return [{"insert": "Usinix_Sobre", "menuItem": "Std_About"}, {"remove": "Std_About"},
                {"insert": "Usinix_Sugestao", "menuItem": "Usinix_Sobre"},
                {"insert": "Usinix_VerificarAtualizacoes", "menuItem": "Usinix_Sugestao"},
                {"append": "Material_Edit", "menuItem": "Std_DockViewMenu"},
                {"append": "Usinix_Arvore", "menuItem": "Std_DockViewMenu"},
                {"append": "Usinix_ReguaHistorico", "menuItem": "Std_DockViewMenu"}]


# Bancadas que não vêm ligadas no Usinix (o usuário religa em Preferências → Geral → Bancadas).
# O padrão do FreeCAD já desliga Test, Inspection, Robot e OpenSCAD.
# Draft, Malhas, Usinagem e Engenharia reversa saem de vista: no Usinix tudo fica nas abas da faixa (o código do
# Draft continua instalado: texto, DXF e matriz em caminho do Esboço usam ele por baixo).
# BIM (arquitetura) também sai: o Usinix é para engenharia mecânica.
BANCADAS_DESLIGADAS = ("MaterialWorkbench", "PointsWorkbench", "RobotWorkbench", "DraftWorkbench", "MeshWorkbench",
                       "CAMWorkbench", "ReverseEngineeringWorkbench", "BIMWorkbench")
DESLIGADAS_FREECAD = "NoneWorkbench,TestWorkbench,InspectionWorkbench,RobotWorkbench,OpenSCADWorkbench"
VERSAO_BANCADAS = 3


def bancadas_desligadas():
    txt = FreeCAD.ParamGet("User parameter:BaseApp/Preferences/Workbenches").GetString("Disabled",
                                                                                          DESLIGADAS_FREECAD)
    return [n for n in txt.split(",") if n]


def aplicar_bancadas_padrao():
    """Uma vez por perfil (a cada versão da lista): desliga as bancadas sem aba. Se o usuário religar
    depois, fica religada (a marca de versão impede repetir)."""
    # se alguém religar o BIM, a janela de boas-vindas (só em inglês, com predefinições do FreeCAD puro)
    # não trava a primeira abertura
    FreeCAD.ParamGet("User parameter:BaseApp/Preferences/Mod/BIM").SetBool("FirstTime", False)
    p = FreeCAD.ParamGet(PARAM_PATH)
    if p.GetInt("BancadasPadrao", 0) >= VERSAO_BANCADAS:
        return False
    grp = FreeCAD.ParamGet("User parameter:BaseApp/Preferences/Workbenches")
    atuais = bancadas_desligadas()
    for n in BANCADAS_DESLIGADAS:
        if n not in atuais:
            atuais.append(n)
    grp.SetString("Disabled", ",".join(atuais))
    ordem = [n for n in grp.GetString("Ordered", "").split(",") if n and n not in BANCADAS_DESLIGADAS]
    if ordem:
        grp.SetString("Ordered", ",".join(ordem))
    p.SetInt("BancadasPadrao", VERSAO_BANCADAS)
    return True


_manip_menu = {"obj": None}


def instalar_menu_sobre():
    if _manip_menu["obj"] is None:
        _manip_menu["obj"] = _ManipuladorMenu()
        FreeCADGui.addWorkbenchManipulator(_manip_menu["obj"])
        try:  # aplica já na bancada ativa
            wb = FreeCADGui.activeWorkbench()
            if wb is not None:
                wb.reloadActive()
        except Exception:
            pass


class _ObservadorEdicao:
    """Ao concluir um esboço, enquadra o modelo inteiro na vista (o Esboço volta a câmera de antes
    da edição, que pode não mostrar um desenho grande)."""

    def slotInEdit(self, vp):
        try:
            obj = vp.Object
        except Exception:
            return
        if obj is None or obj.TypeId != "Sketcher::SketchObject":
            return
        nome, doc = obj.Name, obj.Document.Name
        try:   # guarda contra restrição a mais: começa a contar daqui
            import UsinixGuardaEsboco
            UsinixGuardaEsboco.instalar()
            UsinixGuardaEsboco.ao_editar(obj)
        except Exception as exc:
            FreeCAD.Console.PrintLog("Usinix: guarda do esboço: {}\n".format(exc))
        QtCore.QTimer.singleShot(120, lambda: _referencias_ao_entrar(doc, nome))

    def slotResetEdit(self, vp):
        try:
            obj = vp.Object
        except Exception:
            return
        if obj is None or obj.TypeId != "Sketcher::SketchObject":
            return
        try:   # referências automáticas que não foram usadas saem
            import UsinixReferencias
            UsinixReferencias.ao_sair(obj)
        except Exception as exc:
            FreeCAD.Console.PrintLog("Usinix: referências do esboço: {}\n".format(exc))
        try:   # conferência do esboço (perfil aberto, pontas quase encostadas...)
            import UsinixValidarEsboco
            UsinixValidarEsboco.ao_sair_do_esboco(obj)
        except Exception as exc:
            FreeCAD.Console.PrintLog("Usinix: conferir esboço: {}\n".format(exc))
        if not FreeCAD.ParamGet(PARAM_PATH).GetBool("EnquadrarAoSairDoEsboco", True):
            return
        # depois que o Esboço restaura a câmera
        QtCore.QTimer.singleShot(150, _enquadrar_vista)


def _referencias_ao_entrar(doc, nome):
    try:
        import UsinixReferencias
        o = FreeCAD.getDocument(doc).getObject(nome)
        if o is not None:
            UsinixReferencias.ao_entrar(o)
    except Exception as exc:
        FreeCAD.Console.PrintLog("Usinix: referências automáticas: {}\n".format(exc))


def enquadrar_sem_animar(vista):
    """Enquadra de uma vez. O enquadramento animado do FreeCAD espera num laço de eventos próprio; se o documento for
    fechado nesse meio-tempo (conexão com IA, script), a vista deixa de existir no meio da conta e o programa cai."""
    animava = vista.isAnimationEnabled()
    vista.setAnimationEnabled(False)
    try:
        vista.fitAll()
    finally:
        vista.setAnimationEnabled(animava)


def _enquadrar_vista():
    try:
        gd = FreeCADGui.ActiveDocument
        if gd is not None and gd.getInEdit() is None:
            enquadrar_sem_animar(gd.ActiveView)
    except Exception as exc:
        FreeCAD.Console.PrintLog("Usinix: enquadrar vista: {}\n".format(exc))


_observador_edicao = {"obj": None}


def instalar_ajuste_ao_sair_do_esboco():
    if _observador_edicao["obj"] is None:
        _observador_edicao["obj"] = _ObservadorEdicao()
        FreeCADGui.addDocumentObserver(_observador_edicao["obj"])


def _start_guia():
    try:
        import UsinixGuia

        UsinixGuia.install()
    except Exception as exc:
        FreeCAD.Console.PrintError("Usinix: falha no guia ilustrado: {}\n".format(exc))
    try:
        import UsinixPainelEsboco

        UsinixPainelEsboco.instalar()
    except Exception as exc:
        FreeCAD.Console.PrintError("Usinix: falha no painel do esboço: {}\n".format(exc))
    try:
        import UsinixPainelComando

        UsinixPainelComando.instalar()
    except Exception as exc:
        FreeCAD.Console.PrintError("Usinix: falha no painel de comando: {}\n".format(exc))
    try:
        import UsinixReferenciaPerdida

        UsinixReferenciaPerdida.instalar()     # operação que perdeu a face/aresta: mostra onde estava e repara
    except Exception as exc:
        FreeCAD.Console.PrintError("Usinix: falha no aviso de referência perdida: {}\n".format(exc))
    try:
        import UsinixAjudaF1

        UsinixAjudaF1.instalar()               # F1 sobre um botão explica a ferramenta
    except Exception as exc:
        FreeCAD.Console.PrintError("Usinix: falha no F1 das ferramentas: {}\n".format(exc))


def _verificar_atualizacao():
    """Aviso de versão nova (opcional, uma vez por dia, desligável em Ajuda → Sobre)."""
    try:
        import UsinixAtualizar
        UsinixAtualizar.verificar_ao_abrir()
    except Exception as exc:
        FreeCAD.Console.PrintLog("Usinix: verificação de atualização: {}\n".format(exc))


def _start_inicio():
    try:
        import UsinixInicio
        UsinixInicio.startup()
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: tela inicial não aberta: {}\n".format(exc))


MATERIAIS_DIR = os.path.join(ADDON_DIR, "Resources", "MateriaisUsinix")


MATERIAIS_PADRAO_DIR = os.path.join(RES_DIR, "MateriaisPadrao")
MAT_RES = "User parameter:BaseApp/Preferences/Mod/Material/Resources"
VERSAO_BIBLIOTECA = 1
BIBLIOTECA_COMPAT = "Compatibilidade (arquivos do FreeCAD)"


def _registrar_biblioteca(nome, pasta, icone=ICON_PATH):
    if not os.path.isdir(pasta):
        return False
    g = FreeCAD.ParamGet(MAT_RES + "/Modules/" + nome)
    if g.GetString("ModuleDir", "") != pasta:
        g.SetString("ModuleDir", pasta)
    if g.GetString("ModuleIcon", "") != icone:
        g.SetString("ModuleIcon", icone)
    g.SetBool("ModuleReadOnly", True)
    return True


def pasta_materiais_sistema(sub=""):
    base = os.path.join(FreeCAD.getResourceDir(), "Mod", "Material", "Resources", "Materials")
    return os.path.join(base, sub) if sub else base


def pasta_compatibilidade():
    """Cópia dos cartões do sistema (sem o material padrão, que já está na biblioteca "Padrão":
    o mesmo identificador em duas bibliotecas faria um esconder o outro)."""
    origem = pasta_materiais_sistema("Standard")
    destino = os.path.join(FreeCAD.getUserAppDataDir(), "Usinix", "MateriaisCompatibilidade")
    antiga = os.path.join(FreeCAD.getUserAppDataDir(), "Prumo")      # até a 1.20.0
    if os.path.isdir(antiga):
        shutil.rmtree(antiga, ignore_errors=True)
    marca = os.path.join(destino, ".origem")
    try:
        assinatura = "%s|%s|%s" % (origem, os.path.getmtime(origem), ".".join(FreeCAD.Version()[:3]))
        with open(marca, encoding="utf-8") as f:
            if f.read() == assinatura:
                return destino
    except OSError:
        pass
    try:
        if os.path.isdir(destino):
            shutil.rmtree(destino)
        shutil.copytree(origem, destino,
                        ignore=lambda d, nomes: [n for n in nomes if n == "Default.FCMat"])
        with open(marca, "w", encoding="utf-8") as f:
            f.write(assinatura)
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: biblioteca de compatibilidade de materiais: %s\n" % exc)
    return destino


def install_materials():
    """Bibliotecas de materiais do Usinix.

    - "Usinix" ("Prumo" até a 1.20.0): materiais usados no Brasil (aços estruturais, de vaso de pressão, inox,
      construção mecânica, ferro fundido, alumínio, latão), com norma e fonte em cada cartão;
    - "Padrão": o material genérico que o FreeCAD usa em peças sem material;
    - "Aparências" e "Fluidos": cores/acabamentos e fluidos da biblioteca do FreeCAD.
    A biblioteca do sistema do FreeCAD (aços europeus, plásticos, madeira, concreto...) fica
    desligada uma vez por perfil; quem quiser religa em Preferências → Material. Os cartões dela
    continuam carregados numa biblioteca à parte, "Compatibilidade", para que arquivos antigos
    abram com o material certo.
    """
    # até a 1.20.0 a biblioteca se chamava "Prumo": tira o registro antigo (a mesma pasta em duas bibliotecas
    # repetiria os materiais). Os arquivos guardam o material pelo identificador, não pelo nome da biblioteca.
    mods = FreeCAD.ParamGet(MAT_RES + "/Modules")
    if mods.HasGroup("Prumo") and mods.GetGroup("Prumo").GetString("ModuleDir", "") in ("", MATERIAIS_DIR):
        mods.RemGroup("Prumo")
    _registrar_biblioteca("Usinix", MATERIAIS_DIR)
    _registrar_biblioteca("Padrão", MATERIAIS_PADRAO_DIR)
    # As definições dos modelos (elástico linear, densidade, aparência...) vêm da pasta do sistema;
    # sem elas os cartões carregam vazios quando a biblioteca do sistema está desligada.
    modelos = os.path.join(FreeCAD.getResourceDir(), "Mod", "Material", "Resources", "Models")
    g = FreeCAD.ParamGet(MAT_RES + "/Modules/Usinix")
    if os.path.isdir(modelos) and g.GetString("ModuleModelDir", "") != modelos:
        g.SetString("ModuleModelDir", modelos)
    p = _params()
    if p.GetInt("BibliotecaMateriais", 0) < VERSAO_BIBLIOTECA:
        r = FreeCAD.ParamGet(MAT_RES)
        r.SetBool("UseBuiltInMaterials", False)
        r.SetBool("UseMaterialsFromWorkbenches", True)
        p.SetInt("BibliotecaMateriais", VERSAO_BIBLIOTECA)
    if not FreeCAD.ParamGet(MAT_RES).GetBool("UseBuiltInMaterials", True):
        _registrar_biblioteca("Aparências", pasta_materiais_sistema("Appearance"))
        _registrar_biblioteca("Fluidos", pasta_materiais_sistema("Fluid"))
        # Arquivos feitos no FreeCAD original guardam só o identificador do material: sem os
        # cartões do sistema carregados, a peça abriria sem material (e perderia ao salvar).
        _registrar_biblioteca(BIBLIOTECA_COMPAT, pasta_compatibilidade())
    else:   # com a do sistema ligada, não duplica
        for nome in ("Aparências", "Fluidos", BIBLIOTECA_COMPAT):
            FreeCAD.ParamGet(MAT_RES + "/Modules").RemGroup(nome)


def instalar_nomes():
    """Rótulos dos objetos novos em português na árvore (Pad → Extrusão)."""
    import UsinixNomes
    UsinixNomes.install()


def manter_maximizada(mw=None):
    """Na abertura: se o Usinix foi fechado maximizado e abriu como janela normal (lançado por outro programa,
    como a reabertura depois de uma atualização, que pede janela normal ao Windows), maximiza de novo.
    Só na abertura; depois, vale o que o usuário fizer."""
    mw = mw or FreeCADGui.getMainWindow()
    if mw is None or mw.isMinimized() or mw.isMaximized() or mw.isFullScreen():
        return False
    if not mw.isVisible():
        return False
    if not FreeCAD.ParamGet("User parameter:BaseApp/Preferences/MainWindow").GetBool("Maximized", False) \
            and not janela_acanhada(mw):
        return False
    mw.showMaximized()
    return True


def janela_acanhada(mw):
    """Janela normal com menos de 60% da tela na largura ou na altura: tamanho que ninguém escolhe para trabalhar
    (o 640 × 480 no canto que o Qt grava quando o Usinix é fechado sem a janela montada, ou depois de um teste
    interrompido que tinha tirado do maximizado). Antes pedia metade nas duas direções, e num notebook com
    escala de 150% (1280 × 680 úteis) o 640 × 480 passava da metade na altura e abria pequeno."""
    try:
        tela = (mw.screen() or QtWidgets.QApplication.primaryScreen()).availableGeometry()
    except Exception:
        return False
    if tela.width() <= 0 or tela.height() <= 0:
        return False
    return mw.width() < tela.width() * 0.6 or mw.height() < tela.height() * 0.6


def _maximizar_ao_abrir(tentativas=60):
    """Chama manter_maximizada quando a janela principal já está na tela. Num notebook mais lento a janela ainda
    não aparecia aos 1,2 s (a tela de abertura segura) e a única tentativa desistia: tenta a cada 0,5 s por até
    30 s."""
    mw = FreeCADGui.getMainWindow()
    if mw is not None and mw.isVisible():
        manter_maximizada(mw)
        return
    if tentativas > 0:
        QtCore.QTimer.singleShot(500, lambda: _maximizar_ao_abrir(tentativas - 1))


def startup():
    try:
        import UsinixPySide
        UsinixPySide.instalar()      # antes de montar qualquer tela
    except Exception as exc:
        FreeCAD.Console.PrintLog("Usinix: contorno do PySide: {}\n".format(exc))
    try:
        hold_splash()
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: splash: {}\n".format(exc))
    try:
        import UsinixInicio
        UsinixInicio.prepare()
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: tela inicial: {}\n".format(exc))
    register_commands()
    try:
        import UsinixExtensoes        # pacotes externos: comandos, faixa, marca dos relatórios
        UsinixExtensoes.iniciar_todas()
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: pacotes externos: {}\n".format(exc))
    for fn in (aplicar_bancadas_padrao, instalar_nomes, install_materials, apply_document_prefs, apply_template_prefs,
               install_folha_observer, garantir_overlay_qss, linha_inteira_na_arvore):
        try:
            fn()
        except Exception as exc:
            FreeCAD.Console.PrintWarning("Usinix: {}: {}\n".format(fn.__name__, exc))
    install_splash()
    install_translations()
    install_icon_theme()
    try:
        import UsinixEstilo
        UsinixEstilo.install()
    except Exception as exc:
        FreeCAD.Console.PrintWarning("Usinix: estilo não instalado: {}\n".format(exc))
    QtCore.QTimer.singleShot(600, _start_ribbon)
    QtCore.QTimer.singleShot(700, _start_ferramentas)
    QtCore.QTimer.singleShot(900, _start_guia)
    QtCore.QTimer.singleShot(1300, _start_inicio)
    QtCore.QTimer.singleShot(1500, apply_modo_distribuicao)
    QtCore.QTimer.singleShot(15000, _verificar_atualizacao)
    QtCore.QTimer.singleShot(4000, apply_modo_distribuicao)   # depois que o FreeCAD restaura os painéis
    # Executa depois que a janela principal termina de montar.
    QtCore.QTimer.singleShot(0, apply_window_branding)
    QtCore.QTimer.singleShot(1200, _maximizar_ao_abrir)
    if not _params().GetBool("QualityApplied", False):
        _params().SetBool("QualityApplied", True)
        apply_quality()
    if _params().GetBool("FirstRun", True):
        _params().SetBool("FirstRun", False)
        if _params().GetBool("ApplyThemeOnFirstRun", True):
            try:
                apply_theme()
                FreeCAD.Console.PrintMessage(
                    "Usinix: tema aplicado na primeira execução — reabra o FreeCAD.\n")
            except Exception as exc:   # sem o tema o Usinix abre do mesmo jeito
                FreeCAD.Console.PrintWarning("Usinix: tema não aplicado: {}\n".format(exc))
