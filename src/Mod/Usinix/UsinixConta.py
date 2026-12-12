# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Conta nos campos de medida: "10 + 2,5", "40/3", "2 * (15 + 3) mm", "1 pol + 5".

Os campos de número dos painéis do Usinix aceitam uma conta no lugar do número; enquanto se digita, aparece o
resultado ("= 22,50 mm") logo abaixo do campo, e o Enter (ou sair do campo) grava o resultado. Vírgula é o
separador decimal (ponto também serve). Cada número pode ter a sua unidade: mm, cm, m, pol (ou in, ou ")
e pé (ou ft) nas medidas; ° (ou grau, deg) e rad nos ângulos. Número sem unidade fica na unidade do campo.

A conta é lida com o analisador do próprio Python (ast), só com números, unidades, + − × ÷ e parênteses —
nada é executado.
"""

import ast
import math
import operator
import re

FATORES = {
    "mm": {"mm": 1.0, "cm": 10.0, "m": 1000.0, "in": 25.4, "pol": 25.4, '"': 25.4, "ft": 304.8, "pe": 304.8,
           "pé": 304.8},
    "°": {"°": 1.0, "deg": 1.0, "grau": 1.0, "graus": 1.0, "rad": 180.0 / math.pi},
}
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
_RE_CONTA = re.compile(r"[\d)\s][+\-*/×÷x]|[()]")
_RE_NUM = re.compile(r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?|[.,]\d+)\s*(mm|cm|m|in|pol|ft|pé|pe|°|deg|graus|grau|rad|\")?",
                     re.IGNORECASE)


def _sem_sufixo(texto, sufixo):
    t = (texto or "").strip()
    s = (sufixo or "").strip()
    if s and t.endswith(s):
        t = t[: -len(s)].strip()
    return t


def e_conta(texto, sufixo=""):
    """True se o texto do campo é uma conta (tem operador ou parêntese), não só um número."""
    t = _sem_sufixo(texto, sufixo).replace("×", "*").replace("÷", "/")
    t = re.sub(r"^\s*[-+]", "", t)      # sinal na frente não é conta
    return bool(_RE_CONTA.search(t))


def _numero(txt):
    txt = txt.replace(" ", "")
    if "," in txt and "." in txt:          # 1.250,5 → 1250.5
        txt = txt.replace(".", "").replace(",", ".")
    else:
        txt = txt.replace(",", ".")
    return float(txt)


def avaliar(texto, unidade="mm", sufixo=None):
    """Valor da conta na unidade do campo ("mm", "°" ou "" para número puro); None se não for uma conta
    válida."""
    t = _sem_sufixo(texto, sufixo if sufixo is not None else unidade)
    if not t:
        return None
    t = t.replace("×", "*").replace("÷", "/").replace("−", "-")
    t = re.sub(r"(?<=[\d)\s])x(?=[\s\d(])", "*", t)
    fatores = FATORES.get((unidade or "").strip(), {})
    m = re.match(r"^(.*\))\s*(mm|cm|m|in|pol|ft|pé|pe|°|deg|graus|grau|rad|\")$", t, re.IGNORECASE | re.S)
    if m:                                   # "2 * (15 + 3) mm": a unidade no fim vale para a conta toda
        f = fatores.get(m.group(2).lower())
        if f is None:
            return None
        t = "(%s)*%r" % (m.group(1), f)
    erro = []

    def troca(m):
        try:
            v = _numero(m.group(1))
        except ValueError:
            erro.append(m.group(0))
            return "0"
        u = (m.group(2) or "").lower()
        if u:
            f = fatores.get(u)
            if f is None:
                erro.append(u)
                return "0"
            v *= f
        return "(%r)" % v

    py = _RE_NUM.sub(troca, t)
    if erro or re.search(r"[A-Za-zÀ-ú_]", py):
        return None
    try:
        arv = ast.parse(py, mode="eval")
    except SyntaxError:
        return None

    def calc(n):
        if isinstance(n, ast.Expression):
            return calc(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](calc(n.left), calc(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            v = calc(n.operand)
            return -v if isinstance(n.op, ast.USub) else v
        raise ValueError("só números e + - * /")

    try:
        v = calc(arv)
    except (ValueError, ZeroDivisionError, TypeError):
        return None
    if math.isnan(v) or math.isinf(v):
        return None
    return v


def texto_resultado(v, unidade="mm", casas=2):
    s = ("%.*f" % (casas, v)).replace(".", ",")
    return "= %s%s" % (s, (" " + unidade) if unidade else "")
