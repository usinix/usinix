# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Versões com nome guardadas dentro do próprio arquivo.

"Salvar versão" guarda uma foto do projeto como está agora (com nome, data e nota) DENTRO do .FCStd, num
grupo "Versões do arquivo" da árvore. Depois dá para abrir qualquer versão como cópia (num documento novo,
sem mexer no atual) ou restaurar o projeto para ela — antes de restaurar o Usinix guarda o estado atual como
outra versão, então nada se perde.

Cada versão é um arquivo .FCStd incluído (App::PropertyFileIncluded) num objeto do grupo. A foto é salva sem o
próprio grupo de versões, para o arquivo não crescer em cascata (cada versão guardando as anteriores).
"""

import datetime
import os
import shutil
import tempfile

import FreeCAD

GRUPO = "UsinixVersoes"
ROTULO_GRUPO = "Versões do arquivo"
TIPO_VERSAO = "UsinixVersao"


def grupo(doc, criar=False):
    g = doc.getObject(GRUPO)
    if g is None and criar:
        g = doc.addObject("App::DocumentObjectGroup", GRUPO)
        g.Label = ROTULO_GRUPO
    return g


def _e_versao(o):
    return "UsinixTipo" in o.PropertiesList and o.UsinixTipo == TIPO_VERSAO


def versoes(doc):
    """Versões do documento, da mais nova para a mais antiga."""
    g = grupo(doc)
    if g is None:
        return []
    vs = [o for o in g.Group if _e_versao(o)]
    ordem = {o.Name: i for i, o in enumerate(vs)}      # mesma data (mesmo segundo): a criada depois vem antes
    return sorted(vs, key=lambda o: (o.Data, ordem[o.Name]), reverse=True)


def _foto(doc):
    """Arquivo temporário com o projeto como está, sem o grupo de versões."""
    pasta = tempfile.mkdtemp(prefix="usinix_versao_")
    cam = os.path.join(pasta, "versao.FCStd")
    doc.saveCopy(cam)
    ativo = FreeCAD.ActiveDocument
    d2 = FreeCAD.openDocument(cam, True)
    try:
        g = d2.getObject(GRUPO)
        if g is not None:
            for o in list(g.Group):
                d2.removeObject(o.Name)
            d2.removeObject(g.Name)
            d2.save()
    finally:
        FreeCAD.closeDocument(d2.Name)
        if ativo is not None:
            try:
                FreeCAD.setActiveDocument(ativo.Name)
                if FreeCAD.GuiUp:
                    import FreeCADGui
                    FreeCADGui.setActiveDocument(ativo.Name)
            except Exception:
                pass
    return cam


def salvar_versao(doc, nome, nota=""):
    """Guarda o estado atual como versão com nome. Devolve o objeto da versão."""
    nome = (nome or "").strip() or datetime.datetime.now().strftime("Versão de %d/%m/%Y %H:%M")
    cam = _foto(doc)
    doc.openTransaction("Salvar versão")
    try:
        g = grupo(doc, criar=True)
        v = doc.addObject("App::FeaturePython", "Versao")
        v.addProperty("App::PropertyString", "UsinixTipo", "Versão", "", 4)   # 4 = escondida no editor
        v.UsinixTipo = TIPO_VERSAO
        v.addProperty("App::PropertyString", "Nome", "Versão", "Nome da versão")
        v.addProperty("App::PropertyString", "Data", "Versão", "Quando foi salva (aaaa-mm-dd hh:mm:ss)")
        v.addProperty("App::PropertyString", "Nota", "Versão", "Observação")
        v.addProperty("App::PropertyFileIncluded", "Arquivo", "Versão", "O projeto como estava")
        v.Nome = nome
        v.Data = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        v.Nota = nota or ""
        v.Arquivo = cam
        v.Label = nome
        g.addObject(v)
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction()
        raise
    finally:
        shutil.rmtree(os.path.dirname(cam), ignore_errors=True)
    return v


def data_br(v):
    try:
        d = datetime.datetime.strptime(v.Data, "%Y-%m-%d %H:%M:%S")
        return d.strftime("%d/%m/%Y %H:%M")
    except Exception:
        return v.Data


def tamanho(v):
    try:
        n = os.path.getsize(v.Arquivo)
    except Exception:
        return ""
    return ("%.1f MB" % (n / 1048576.0) if n >= 1048576 else "%d kB" % max(1, round(n / 1024.0))).replace(".", ",")


def abrir_como_copia(v):
    """Abre a versão num documento novo (o atual não muda)."""
    doc = v.Document
    base = os.path.splitext(os.path.basename(doc.FileName or doc.Label))[0] or doc.Label
    seguro = "".join(c if c.isalnum() or c in " -_" else "_" for c in "%s - %s" % (base, v.Nome)).strip()
    pasta = tempfile.mkdtemp(prefix="usinix_copia_")
    cam = os.path.join(pasta, seguro + ".FCStd")
    shutil.copyfile(v.Arquivo, cam)
    d = FreeCAD.openDocument(cam)
    d.Label = "%s (versão %s)" % (base, v.Nome)
    return d


def restaurar(v):
    """Volta o projeto para a versão v, no mesmo arquivo. Antes, guarda o estado atual como versão.
    Devolve o documento restaurado (é outro objeto Document: o antigo é fechado)."""
    doc = v.Document
    if not doc.FileName:
        raise RuntimeError("Salve o projeto antes de restaurar uma versão.")
    alvo = v.Nome
    salvar_versao(doc, "Antes de restaurar «%s»" % alvo)
    caminho = doc.FileName
    pasta = tempfile.mkdtemp(prefix="usinix_rest_")
    lista = []
    for i, x in enumerate(versoes(doc)):
        c = os.path.join(pasta, "v%03d.FCStd" % i)
        shutil.copyfile(x.Arquivo, c)
        lista.append((x.Nome, x.Data, x.Nota, c))
    origem = os.path.join(pasta, "restaurar.FCStd")
    shutil.copyfile(v.Arquivo, origem)
    rotulo = doc.Label
    FreeCAD.closeDocument(doc.Name)
    try:
        novo = FreeCAD.openDocument(origem)
        g = grupo(novo, criar=True)
        for nome, data, nota, c in reversed(lista):
            x = novo.addObject("App::FeaturePython", "Versao")
            x.addProperty("App::PropertyString", "UsinixTipo", "Versão", "", 4)
            x.UsinixTipo = TIPO_VERSAO
            x.addProperty("App::PropertyString", "Nome", "Versão", "Nome da versão")
            x.addProperty("App::PropertyString", "Data", "Versão", "Quando foi salva (aaaa-mm-dd hh:mm:ss)")
            x.addProperty("App::PropertyString", "Nota", "Versão", "Observação")
            x.addProperty("App::PropertyFileIncluded", "Arquivo", "Versão", "O projeto como estava")
            x.Nome, x.Data, x.Nota, x.Arquivo = nome, data, nota, c
            x.Label = nome
            g.addObject(x)
        novo.recompute()
        novo.saveAs(caminho)
        novo.Label = rotulo
        novo.save()
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
    return novo


def apagar(v):
    doc = v.Document
    doc.openTransaction("Apagar versão")
    try:
        doc.removeObject(v.Name)
        g = grupo(doc)
        if g is not None and not g.Group:
            doc.removeObject(g.Name)
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction()
        raise


# ------------------------------------------------------------------ interface
if FreeCAD.GuiUp:
    import FreeCADGui
    from PySide import QtCore, QtWidgets

    class Dialogo(QtWidgets.QDialog):
        def __init__(self, doc, parent=None):
            super().__init__(parent or FreeCADGui.getMainWindow())
            import UsinixUI as UI
            self.doc = doc
            self.setWindowTitle("Versões do arquivo")
            self.setObjectName("UsinixUI")
            self.setStyleSheet(UI.qss())
            lay = QtWidgets.QVBoxLayout(self)
            intro = QtWidgets.QLabel("Fotos do projeto guardadas dentro do próprio arquivo. Abra uma como cópia "
                                     "para comparar, ou restaure (o estado atual vira outra versão antes).")
            intro.setWordWrap(True)
            lay.addWidget(intro)
            linha = QtWidgets.QHBoxLayout()
            self.nome = QtWidgets.QLineEdit()
            self.nome.setPlaceholderText("Nome da versão (ex.: Enviada ao cliente)")
            self.bt_salvar = QtWidgets.QPushButton("Salvar versão agora")
            self.bt_salvar.setObjectName("UsinixPrimario")
            self.bt_salvar.clicked.connect(self.salvar)
            self.nome.returnPressed.connect(self.salvar)
            linha.addWidget(self.nome, 1)
            linha.addWidget(self.bt_salvar)
            lay.addLayout(linha)
            self.lista = QtWidgets.QTreeWidget()
            self.lista.setHeaderLabels(["Versão", "Data", "Tamanho"])
            self.lista.setRootIsDecorated(False)
            self.lista.itemSelectionChanged.connect(self._botoes)
            self.lista.itemDoubleClicked.connect(lambda *_a: self.abrir())
            lay.addWidget(self.lista, 1)
            bts = QtWidgets.QHBoxLayout()
            self.bt_abrir = QtWidgets.QPushButton("Abrir como cópia")
            self.bt_restaurar = QtWidgets.QPushButton("Restaurar")
            self.bt_apagar = QtWidgets.QPushButton("Apagar")
            self.bt_abrir.clicked.connect(self.abrir)
            self.bt_restaurar.clicked.connect(self.restaurar)
            self.bt_apagar.clicked.connect(self.apagar)
            for b in (self.bt_abrir, self.bt_restaurar, self.bt_apagar):
                bts.addWidget(b)
            bts.addStretch(1)
            fechar = QtWidgets.QPushButton("Fechar")
            fechar.clicked.connect(self.accept)
            bts.addWidget(fechar)
            lay.addLayout(bts)
            self.msg = QtWidgets.QLabel()
            self.msg.setWordWrap(True)
            self.msg.setObjectName("UsinixSub")
            lay.addWidget(self.msg)
            self.resize(560, 380)
            self.preencher()

        def preencher(self):
            self.lista.clear()
            for v in versoes(self.doc):
                it = QtWidgets.QTreeWidgetItem([v.Nome, data_br(v), tamanho(v)])
                it.setData(0, QtCore.Qt.UserRole, v.Name)
                if v.Nota:
                    it.setToolTip(0, v.Nota)
                self.lista.addTopLevelItem(it)
            for i in range(3):
                self.lista.resizeColumnToContents(i)
            if self.lista.topLevelItemCount():
                self.lista.setCurrentItem(self.lista.topLevelItem(0))
            self._botoes()

        def _atual(self):
            it = self.lista.currentItem()
            return self.doc.getObject(it.data(0, QtCore.Qt.UserRole)) if it is not None else None

        def _botoes(self):
            tem = self._atual() is not None
            for b in (self.bt_abrir, self.bt_restaurar, self.bt_apagar):
                b.setEnabled(tem)

        def salvar(self):
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
            try:
                v = salvar_versao(self.doc, self.nome.text())
            except Exception as ex:
                self.msg.setText("Não deu para salvar a versão: %s" % ex)
                return None
            finally:
                QtWidgets.QApplication.restoreOverrideCursor()
            self.nome.clear()
            self.preencher()
            self.msg.setText("Versão «%s» guardada no projeto. Salve o arquivo (Ctrl+S) para ela ir junto para o "
                             "disco." % v.Nome)
            return v

        def abrir(self):
            v = self._atual()
            if v is None:
                return None
            d = abrir_como_copia(v)
            self.msg.setText("Versão aberta como cópia em «%s». O projeto atual não mudou." % d.Label)
            return d

        def restaurar(self, confirmar=True):
            v = self._atual()
            if v is None:
                return None
            if not self.doc.FileName:
                self.msg.setText("Salve o projeto antes de restaurar uma versão.")
                return None
            if confirmar:
                r = QtWidgets.QMessageBox.question(
                    self, "Restaurar versão",
                    "Voltar o projeto para «%s»?\n\nO estado atual fica guardado como a versão "
                    "«Antes de restaurar…», e o arquivo é salvo." % v.Nome)
                if r != QtWidgets.QMessageBox.Yes:
                    return None
            nome = v.Nome
            novo = restaurar(v)
            self.doc = novo
            self.preencher()
            self.msg.setText("Projeto restaurado para «%s» e salvo." % nome)
            return novo

        def apagar(self, confirmar=True):
            v = self._atual()
            if v is None:
                return None
            if confirmar:
                r = QtWidgets.QMessageBox.question(self, "Apagar versão", "Apagar a versão «%s»? Dá para desfazer "
                                                   "com Ctrl+Z enquanto o projeto estiver aberto." % v.Nome)
                if r != QtWidgets.QMessageBox.Yes:
                    return None
            apagar(v)
            self.preencher()
            return True

    class CmdVersoes:
        def GetResources(self):
            import UsinixUtil
            return {"Pixmap": UsinixUtil.icone("versoes.svg"), "MenuText": "Versões do arquivo",
                    "ToolTip": "Guardar uma versão com nome dentro do próprio arquivo, abrir uma versão como cópia "
                               "ou restaurar o projeto para ela."}

        def IsActive(self):
            return FreeCAD.ActiveDocument is not None

        def Activated(self):
            if FreeCAD.ActiveDocument is not None:
                Dialogo(FreeCAD.ActiveDocument).show()

    def registrar_comandos():
        if "Usinix_Versoes" not in FreeCADGui.listCommands():
            FreeCADGui.addCommand("Usinix_Versoes", CmdVersoes())
