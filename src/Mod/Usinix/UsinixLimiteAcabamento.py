# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Arredondar e Chanfro: quando a medida não cabe nas arestas, descobre a maior que fecha.

O núcleo geométrico só diz "BRep_API: command not done" quando o raio (ou a distância do chanfro) é grande
demais para as arestas escolhidas. Aqui o Usinix testa medidas menores na forma de antes da operação
(busca por bissecção) e devolve a maior que dá um sólido válido, arredondada para baixo em 0,01 mm, para o
painel dizer "o maior que cabe é X mm" e oferecer usar esse valor.

Se nem uma medida bem pequena fecha, o problema não é o tamanho (é a escolha das arestas): devolve None.
"""

import math
import time

import FreeCAD

TIPOS = ("PartDesign::Fillet", "PartDesign::Chamfer")
CASAS = 2


def _medida(obj):
    if obj.TypeId == "PartDesign::Fillet":
        return float(obj.Radius)
    if getattr(obj, "ChamferType", "Equal distance") != "Equal distance":
        return None          # duas distâncias / distância e ângulo: o limite não é uma medida só
    return float(obj.Size)


def _base_e_arestas(obj):
    try:
        base, subs = obj.Base[0], list(obj.Base[1])
    except Exception:
        return None, []
    sh = getattr(base, "Shape", None)
    if sh is None or sh.isNull():
        return None, []
    if getattr(obj, "UseAllEdges", False):
        return sh, list(sh.Edges)
    import UsinixArredondarEtapas
    return sh, UsinixArredondarEtapas._arestas(sh, subs)


def cabe(shape, tipo, valor, arestas):
    """True se o arredondamento (ou chanfro) com esse valor dá um sólido válido."""
    if valor <= 0:
        return False
    try:
        r = shape.makeFillet(valor, arestas) if tipo == "PartDesign::Fillet" else shape.makeChamfer(valor, arestas)
    except Exception:
        return False
    try:
        return (not r.isNull()) and r.isValid() and len(r.Solids) > 0
    except Exception:
        return False


def maximo(obj, tempo_max=3.0):
    """Maior medida (mm) que fecha nas arestas escolhidas, quando a atual não fecha; senão None.

    None também quando nem uma medida pequena fecha (o tamanho não é o problema) ou quando o arredondamento
    fecha em duas etapas (o OK do painel já resolve, ver UsinixArredondarEtapas)."""
    if obj is None or obj.TypeId not in TIPOS:
        return None
    atual = _medida(obj)
    if not atual or atual <= 0:
        return None
    sh, arestas = _base_e_arestas(obj)
    if sh is None or not arestas:
        return None
    tipo = obj.TypeId
    if cabe(sh, tipo, atual, arestas):
        return None
    if tipo == "PartDesign::Fillet":
        try:
            import UsinixArredondarEtapas
            if UsinixArredondarEtapas.plano(obj) is not None:
                return None
        except Exception:
            pass
    passo = 10 ** -CASAS
    lo, hi = 0.0, atual
    if not cabe(sh, tipo, min(passo, atual / 2.0), arestas):
        return None
    lo = min(passo, atual / 2.0)
    fim = time.monotonic() + tempo_max
    while hi - lo > passo / 4.0 and time.monotonic() < fim:
        m = (lo + hi) / 2.0
        if cabe(sh, tipo, m, arestas):
            lo = m
        else:
            hi = m
    v = math.floor(lo / passo + 1e-9) * passo
    while v > passo and not cabe(sh, tipo, v, arestas):   # o arredondado para baixo também tem de fechar
        v -= passo
    return round(v, CASAS) if v > 0 else None


def texto_mm(v):
    return ("%.*f" % (CASAS, v)).replace(".", ",") + " mm"


def mensagem(obj, valor):
    nome = "raio" if obj.TypeId == "PartDesign::Fillet" else "distância do chanfro"
    return ("Esse {} não cabe nas arestas escolhidas. O maior que fecha é {}."
            .format(nome, texto_mm(valor)))


def aplicar(obj, valor):
    """Põe o valor na operação e recalcula (num passo do Desfazer)."""
    doc = obj.Document
    doc.openTransaction("Usar a medida que cabe")
    try:
        if obj.TypeId == "PartDesign::Fillet":
            obj.Radius = valor
        else:
            obj.Size = valor
        doc.recompute()
    finally:
        doc.commitTransaction()
