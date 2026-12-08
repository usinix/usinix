# SPDX-License-Identifier: LGPL-2.1-or-later
"""DWG pelo ODA File Converter.

O Usinix grava DXF e chama um conversor externo para o DWG. O ODA File Converter é baixado no site
da Open Design Alliance, e a licença dele não permite distribuí-lo junto com outro programa: cada
usuário instala uma vez (e segue as condições de uso de lá), e aqui o Usinix o encontra, usa e
explica o que fazer quando ele falta.
"""

import os
import platform
import shutil
import subprocess
import tempfile

import FreeCAD

PARAM_DRAFT = "User parameter:BaseApp/Preferences/Mod/Draft"
PARAM_USINIX = "User parameter:BaseApp/Preferences/Mod/Usinix"
ODA = 2                       # valor de DWGConversion para o ODA File Converter
VERSAO_PADRAO = 1             # sobe se o padrão mudar de novo
URL_ODA = "https://www.opendesign.com/guestfiles/oda_file_converter"
FORMATO = "ACAD2000"          # abre em qualquer AutoCAD a partir do 2000 e nos demais programas
EXE = "ODAFileConverter.exe" if platform.system() == "Windows" else "ODAFileConverter"


class ConversorAusente(RuntimeError):
    pass


def _draft():
    return FreeCAD.ParamGet(PARAM_DRAFT)


def aplicar_padrao():
    """Uma vez por perfil: quem estava no "Automático" (o padrão do FreeCAD, que tenta o LibreDWG
    primeiro) passa para o ODA. Quem escolheu outro conversor fica com a escolha."""
    p = FreeCAD.ParamGet(PARAM_USINIX)
    if p.GetInt("ConversorDWGPadrao", 0) >= VERSAO_PADRAO:
        return False
    g = _draft()
    if g.GetInt("DWGConversion", 0) == 0:
        g.SetInt("DWGConversion", ODA)
    p.SetInt("ConversorDWGPadrao", VERSAO_PADRAO)
    return True


def _candidatos():
    sistema = platform.system()
    if sistema == "Windows":
        for var in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)", "LOCALAPPDATA"):
            base = os.environ.get(var)
            if not base:
                continue
            raiz = os.path.join(base, "ODA")
            if os.path.isdir(raiz):
                # a pasta leva a versão no nome (ODAFileConverter 26.10.0): a mais nova primeiro
                for sub in sorted(os.listdir(raiz), reverse=True):
                    yield os.path.join(raiz, sub, EXE)
    elif sistema == "Darwin":
        yield "/Applications/ODAFileConverter.app/Contents/MacOS/ODAFileConverter"
    else:
        yield "/usr/bin/ODAFileConverter"
        yield "/usr/local/bin/ODAFileConverter"
        for raiz in ("/opt", "/usr/lib"):
            if os.path.isdir(raiz):
                for sub in sorted(os.listdir(raiz), reverse=True):
                    if sub.lower().startswith("odafileconverter"):
                        yield os.path.join(raiz, sub, "ODAFileConverter")
    achado = shutil.which("ODAFileConverter")
    if achado:
        yield achado


def localizar_oda():
    """Caminho do ODA File Converter: o escolhido nas preferências, senão as pastas de instalação."""
    escolhido = _draft().GetString("TeighaFileConverter", "")
    if escolhido and "odafileconverter" in os.path.basename(escolhido).lower() and os.path.isfile(escolhido):
        return escolhido
    for c in _candidatos():
        if os.path.isfile(c):
            return c
    return None


def escolher_oda(caminho):
    """Grava o caminho escolhido à mão e passa o conversor para o ODA."""
    g = _draft()
    g.SetString("TeighaFileConverter", caminho)
    g.SetInt("DWGConversion", ODA)


def usa_oda():
    return _draft().GetInt("DWGConversion", ODA) in (0, ODA)


def dxf_para_dwg(dxf, dwg, oda=None, espera=120):
    """Converte com o ODA. O ODA trabalha por pasta: copia o DXF para uma pasta temporária com o
    nome final, converte lá e move o DWG para o destino. Retorna o caminho do DWG."""
    oda = oda or localizar_oda()
    if not oda:
        raise ConversorAusente("ODA File Converter não encontrado")
    base = os.path.splitext(os.path.basename(dwg))[0]
    entrada = tempfile.mkdtemp(prefix="usinix_dwg_in_")
    saida = tempfile.mkdtemp(prefix="usinix_dwg_out_")
    try:
        shutil.copyfile(dxf, os.path.join(entrada, base + ".dxf"))
        cmd = [oda, entrada, saida, FORMATO, "DWG", "0", "1", base + ".dxf"]
        extra = {}
        if platform.system() == "Windows":
            extra["creationflags"] = 0x08000000        # CREATE_NO_WINDOW
        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=espera, **extra)
        gerado = os.path.join(saida, base + ".dwg")
        if not os.path.isfile(gerado) or os.path.getsize(gerado) == 0:
            raise RuntimeError("o ODA File Converter não gerou o DWG")
        pasta = os.path.dirname(os.path.abspath(dwg))
        if pasta and not os.path.isdir(pasta):
            os.makedirs(pasta)
        shutil.move(gerado, dwg)
        return dwg
    finally:
        shutil.rmtree(entrada, ignore_errors=True)
        shutil.rmtree(saida, ignore_errors=True)


def exportar_folha_dwg(page, caminho):
    """Folha do TechDraw em DWG: grava o DXF da folha e converte."""
    import TechDraw
    pasta = tempfile.mkdtemp(prefix="usinix_folha_")
    try:
        dxf = os.path.join(pasta, "folha.dxf")
        TechDraw.writeDXFPage(page, dxf)
        return dxf_para_dwg(dxf, caminho)
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


# ---------------------------------------------------------------------------- interface
TEXTO_AUSENTE = (
    "Para salvar em DWG, o Usinix usa o ODA File Converter, que não está instalado neste computador.\n\n"
    "Ele é baixado de graça no site da Open Design Alliance, mas a licença dele não permite que venha "
    "junto com o Usinix. Instale uma vez e o Usinix passa a usá-lo sozinho. Confira lá as condições "
    "de uso (para quem não é membro da ODA, o uso é só não comercial).\n\n"
    "Enquanto isso, o DXF abre em qualquer programa de CAD.")


def aviso_sem_conversor(parent=None, dxf_possivel=True):
    """Explica o que falta. Retorna "dxf", "localizado" ou None (fechou)."""
    from PySide import QtCore, QtGui, QtWidgets
    import FreeCADGui
    mb = QtWidgets.QMessageBox(parent or FreeCADGui.getMainWindow())
    mb.setObjectName("UsinixAvisoDWG")
    mb.setWindowTitle("Salvar em DWG")
    mb.setIcon(QtWidgets.QMessageBox.Information)
    mb.setText(TEXTO_AUSENTE)
    baixar = mb.addButton("Abrir a página de download", QtWidgets.QMessageBox.ActionRole)
    localizar = mb.addButton("Já instalei: localizar…", QtWidgets.QMessageBox.ActionRole)
    dxf = mb.addButton("Salvar em DXF", QtWidgets.QMessageBox.AcceptRole) if dxf_possivel else None
    mb.addButton("Fechar", QtWidgets.QMessageBox.RejectRole)
    mb.exec()
    b = mb.clickedButton()
    if b is baixar:
        QtGui.QDesktopServices.openUrl(QtCore.QUrl(URL_ODA))
        return None
    if b is localizar:
        return "localizado" if pedir_caminho(mb.parent()) else None
    if dxf is not None and b is dxf:
        return "dxf"
    return None


def pedir_caminho(parent=None):
    from PySide import QtWidgets
    filtro = "ODA File Converter (%s)" % EXE
    arq, _f = QtWidgets.QFileDialog.getOpenFileName(parent, "Onde está o ODA File Converter", "", filtro)
    if arq and os.path.isfile(arq):
        escolher_oda(arq)
        return arq
    return None


def instalar():
    """Padrão do ODA e, na exportação DWG do Arquivo → Exportar, o aviso em português no lugar do
    erro em inglês do relatório."""
    aplicar_padrao()
    try:
        import importDWG
    except Exception:
        return
    if getattr(importDWG, "_usinix_dwg", False):
        return
    original = importDWG.convertToDwg

    def convertToDwg(dxffilename, dwgfilename):
        if usa_oda():
            oda = localizar_oda()
            if oda is None:
                try:
                    escolha = aviso_sem_conversor(dxf_possivel=True)
                except Exception:
                    escolha = None
                if escolha == "localizado":
                    oda = localizar_oda()
                elif escolha == "dxf":
                    destino = os.path.splitext(dwgfilename)[0] + ".dxf"
                    shutil.copyfile(dxffilename, destino)
                    FreeCAD.Console.PrintMessage("Usinix: salvo em DXF: %s\n" % destino)
                    return None
                if oda is None:
                    return None
            try:
                return dxf_para_dwg(dxffilename, dwgfilename, oda)
            except Exception as exc:
                FreeCAD.Console.PrintError("Usinix: DWG: %s\n" % exc)
                return None
        return original(dxffilename, dwgfilename)

    importDWG.convertToDwg = convertToDwg
    importDWG._usinix_dwg = True
