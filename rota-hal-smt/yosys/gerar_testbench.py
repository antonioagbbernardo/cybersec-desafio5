"""Gera os testbenches Verilog da rota Yosys (substitui o gomplate do writeup).

  cobertura  top.v   : N cópias de `add` com (a, b) aleatórios e uma senha
                       livre compartilhada. O `cover` exige c == a + b em todas
                       e senha diferente das já encontradas (argumentos extras).
  prova      prova.v : `add` com a senha fixa e (a, b) livres. O `assert`
                       c == a + b vale para toda entrada se o solver disser PASSED.
"""
import random
import sys

COPIAS = 16
SEMENTE = 2025  # fixa, para a execução ser reproduzível


def cobertura(excluidas=()):
    rng = random.Random(SEMENTE)
    linhas = ["module top();", "    (* anyconst *) wire [47:0] password;"]
    condicoes = []
    for i in range(COPIAS):
        a, b = rng.getrandbits(32), rng.getrandbits(32)
        linhas += [
            f"    wire [31:0] c{i};",
            f"    add dut{i}(.a(32'h{a:08x}), .b(32'h{b:08x}), .password(password), .c(c{i}));",
        ]
        condicoes.append(f"(c{i} == 32'h{a:08x} + 32'h{b:08x})")
    # Sem filtro de ASCII: o solver pode devolver qualquer senha consistente com as
    # amostras. Cada senha já achada é excluída, para o executar.sh enumerar todas.
    condicoes += [f"(password != 48'h{e:012x})" for e in excluidas]
    linhas += ["    always @* cover (" + " && ".join(condicoes) + ");", "endmodule", ""]
    return "\n".join(linhas)


def prova(senha):
    return f"""module prova(input [31:0] a, input [31:0] b);
    wire [31:0] c;
    add dut(.a(a), .b(b), .password(48'h{senha:012x}), .c(c));
    always @* assert (c == a + b);
endmodule
"""


if __name__ == "__main__":
    if sys.argv[1] == "cobertura":
        sys.stdout.write(cobertura([int(e, 16) for e in sys.argv[2:]]))
    else:
        sys.stdout.write(prova(int(sys.argv[2], 16)))
