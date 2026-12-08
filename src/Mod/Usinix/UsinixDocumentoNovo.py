# SPDX-License-Identifier: LGPL-2.1-or-later
"""Documento novo sem nome: o FreeCAD chama de "Unnamed" e esse nome interno aparece na barra de status
("Pré-seleção: Unnamed.Caixa.Face6"), nas expressões e na janela de seleção. O rótulo já sai traduzido
("Sem nome"); aqui o nome interno passa a ser "Sem_nome" (nome interno não aceita espaço).

O comando Novo (Std_New) roda App.newDocument() pelo interpretador, então trocar a função do módulo
FreeCAD vale para ele e para qualquer chamada sem nome. Com nome dado, nada muda."""

import FreeCAD

NOME = "Sem_nome"
ROTULO = "Sem nome"


def rotulo_livre(nome):
    """Rótulo do documento com nome dado. O FreeCAD tira o número do fim do nome ao gerar o rótulo, mesmo sem
    outro documento com aquele rótulo ("Curva90" vira "Curva", "Teste123" vira "Teste"). Aqui o rótulo é o
    próprio nome; só se já houver um documento aberto com esse rótulo é que o número final muda
    ("Curva90", "Curva91"…)."""
    usados = {d.Label for d in FreeCAD.listDocuments().values()}
    if nome not in usados:
        return nome
    i = len(nome)
    while i > 0 and nome[i - 1].isdigit():
        i -= 1
    base, num = nome[:i], nome[i:]
    n = int(num) + 1 if num else 1
    while "%s%s" % (base, n) in usados:
        n += 1
    return "%s%s" % (base, n)


def instalar():
    original = FreeCAD.newDocument
    if getattr(original, "_usinix", False):
        return

    def newDocument(name=None, label=None, hidden=False, temp=False):
        if not name:
            name = NOME
            if not label:
                label = ROTULO
        elif not label:
            label = rotulo_livre(name)
        if label:
            return original(name, label, hidden, temp)
        return original(name, hidden=hidden, temp=temp)

    newDocument.__doc__ = original.__doc__
    newDocument._usinix = True
    newDocument._original = original
    FreeCAD.newDocument = newDocument
