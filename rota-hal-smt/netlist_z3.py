"""Núcleo SMT da rota HAL + Z3 do LockDown.

Converte uma netlist gate-level (lista de portas) em fórmulas Z3 e resolve a
senha exigindo que o circuito some corretamente PARA TODA entrada (a, b).

O writeup original usa 16 pares (a, b) aleatórios, o que é só uma amostra.
Aqui a quantificação universal é feita de verdade com z3.ForAll, e a unicidade
da senha é conferida em seguida.

A netlist chega por duas portas de entrada que produzem a mesma estrutura:
  - ler_verilog()  : lê synth.v direto, sem HAL (usado nos testes locais);
  - rota_hal.py    : extrai a mesma estrutura da netlist importada no HAL.

Estrutura de uma netlist: lista de (tipo, nome, {pino: sinal}) em que o sinal
de saída é o pino "Y" e os demais pinos são entradas.
"""

import re
from pathlib import Path

import z3

FUNCOES = {
    "AND": lambda a, b: z3.And(a, b),
    "OR": lambda a, b: z3.Or(a, b),
    "XOR": lambda a, b: z3.Xor(a, b),
    "NAND": lambda a, b: z3.Not(z3.And(a, b)),
    "NOR": lambda a, b: z3.Not(z3.Or(a, b)),
    "XNOR": lambda a, b: z3.Not(z3.Xor(a, b)),
}

_INSTANCIA = re.compile(r"^\s*(\w+)\s+(\\?\S+)\s*\((.*?)\)\s*;", re.S | re.M)
_PINO = re.compile(r"\.(\w+)\s*\(\s*([^)]*?)\s*\)")


def ler_verilog(caminho):
    """Lê as instâncias de portas de uma netlist Verilog estrutural do Yosys."""
    texto = Path(caminho).read_text()
    texto = re.sub(r"/\*.*?\*/", "", texto, flags=re.S)
    texto = re.sub(r"\(\*.*?\*\)", "", texto, flags=re.S)
    portas = []
    for tipo, nome, corpo in _INSTANCIA.findall(texto):
        if tipo not in FUNCOES:
            continue
        portas.append((tipo, nome, dict(_PINO.findall(corpo))))
    return portas


def construir(portas, largura_a=32, largura_senha=48):
    """Devolve (A, B, SENHA, C_circuito) como BitVecs/expressões Z3."""
    A = z3.BitVec("a", largura_a)
    B = z3.BitVec("b", largura_a)
    S = z3.BitVec("password", largura_senha)

    sinais = {}
    for i in range(largura_a):
        sinais[f"a[{i}]"] = z3.Extract(i, i, A) == 1
        sinais[f"b[{i}]"] = z3.Extract(i, i, B) == 1
    for i in range(largura_senha):
        sinais[f"password[{i}]"] = z3.Extract(i, i, S) == 1

    produtor = {}
    for tipo, nome, pinos in portas:
        saida = pinos["Y"]
        if saida in produtor:
            raise ValueError(f"sinal {saida} tem dois produtores")
        produtor[saida] = (tipo, [v for k, v in sorted(pinos.items()) if k != "Y"])

    def avaliar(sinal, pilha=()):
        if sinal in sinais:
            return sinais[sinal]
        if sinal in pilha:
            raise ValueError(f"laço combinacional em {sinal}")
        if sinal not in produtor:
            raise ValueError(f"sinal sem origem: {sinal}")
        tipo, entradas = produtor[sinal]
        valores = [avaliar(e, pilha + (sinal,)) for e in entradas]
        sinais[sinal] = FUNCOES[tipo](*valores)
        return sinais[sinal]

    bits = [z3.If(avaliar(f"c[{i}]"), z3.BitVecVal(1, 1), z3.BitVecVal(0, 1))
            for i in reversed(range(largura_a))]
    return A, B, S, z3.Concat(*bits)


def resolver(portas, tempo_ms=600_000, limite=16):
    """Enumera todas as senhas que fazem o circuito somar para TODO (a, b).

    ForAll(a, b) quantifica de verdade; não é amostragem. Devolve a lista de
    senhas (int). Se a lista tiver `limite` itens, a enumeração foi truncada.
    """
    A, B, S, C = construir(portas)
    s = z3.Solver()
    s.set(timeout=tempo_ms)
    s.add(z3.ForAll([A, B], C == A + B))
    senhas = []
    while len(senhas) < limite:
        resultado = s.check()
        if resultado == z3.unsat:
            break
        if resultado != z3.sat:
            raise SystemExit(f"Z3 não concluiu: {resultado}")
        v = s.model().eval(S, model_completion=True).as_long()
        senhas.append(v)
        s.add(S != v)
    if not senhas:
        raise SystemExit("Nenhuma senha faz o circuito somar para toda entrada")
    return senhas


def imprimivel(senha, largura=48):
    return all(0x20 <= b < 0x7F for b in senha.to_bytes(largura // 8, "big"))


def senha_para_texto(senha, largura=48):
    """password[47] é o bit mais significativo e password[0] o menos."""
    return senha.to_bytes(largura // 8, "big").decode("ascii")


def relatorio(senhas):
    """Imprime todas as senhas válidas e devolve a única ASCII imprimível."""
    print(f"{len(senhas)} senha(s) válida(s) para toda entrada (a, b):")
    for v in senhas:
        marca = "  <- ASCII imprimível" if imprimivel(v) else ""
        print(f"  {v:048b}  {v.to_bytes(6, 'big')!r}{marca}")
    candidatas = [v for v in senhas if imprimivel(v)]
    if len(candidatas) != 1:
        raise SystemExit(f"{len(candidatas)} candidatas imprimíveis; escolha manual")
    texto = senha_para_texto(candidatas[0])
    print(f"flag = wctf{{{texto}}}")
    return texto


if __name__ == "__main__":
    import sys

    caminho = sys.argv[1] if len(sys.argv) > 1 else "desafio/synth.v"
    portas = ler_verilog(caminho)
    print(f"{len(portas)} portas lidas de {caminho}")
    relatorio(resolver(portas))
