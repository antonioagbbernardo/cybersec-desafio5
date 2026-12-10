#!/usr/bin/env bash
# Rota SMT via Yosys: enumera senhas por cobertura (excluindo as já achadas) e prova cada uma para todo (a, b).
# Usa yosys-smtbmc com Z3 (o ambiente não tem sby nem yices).
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
YOSYS=${YOSYS:-yosys}
SMTBMC=${SMTBMC:-yosys-smtbmc}
SYNTH=../desafio/synth.v
temporario=$(mktemp -d)
trap 'rm -rf -- "$temporario"' EXIT

para_smt2() { # $1 = topo, $2 = saída; demais = arquivos Verilog
    local topo=$1 saida=$2
    shift 2
    "$YOSYS" -Q -q -p "
        read_verilog -formal -I . $*;
        prep -top $topo -flatten;
        async2sync;
        write_smt2 -wires $saida
    "
}

imprimivel() { # $1 = senha em hex (12 dígitos): 0 se os 6 bytes forem ASCII imprimível
    python3 -c "import sys; b = bytes.fromhex(sys.argv[1]); sys.exit(not all(0x20 <= x <= 0x7e for x in b))" "$1"
}

printf '\n== 1. Cobertura: senha livre, 16 amostras de (a, b); repete excluindo as já achadas ==\n'
candidatas=()
while true; do
    python3 gerar_testbench.py cobertura "${candidatas[@]}" > "$temporario/top.v"
    para_smt2 top "$temporario/top.smt2" "$SYNTH" "$temporario/top.v"
    saida=$("$SMTBMC" -s z3 -c -t 1 --noprogress --dump-vcd "$temporario/cobertura.vcd" "$temporario/top.smt2" || true)
    printf '%s\n' "$saida"
    if ! grep -q 'Reached cover statement' <<<"$saida"; then
        printf 'nenhuma senha nova alcança o cover: enumeração completa\n'
        break
    fi
    candidatas+=("$(python3 ler_senha_vcd.py "$temporario/cobertura.vcd")")
    printf 'senha candidata: 0x%s\n' "${candidatas[-1]}"
done

printf '\n== 2. Prova: para cada candidata, c == a + b para TODO (a, b)? ==\n'
validas=()
for senha in "${candidatas[@]}"; do
    python3 gerar_testbench.py prova "$senha" > "$temporario/prova.v"
    para_smt2 prova "$temporario/prova.smt2" "$SYNTH" "$temporario/prova.v"
    if "$SMTBMC" -s z3 -t 1 --noprogress "$temporario/prova.smt2"; then
        validas+=("$senha")
        printf '0x%s: PROVADA\n' "$senha"
    else
        printf '0x%s: REJEITADA (consistente com as amostras, mas não soma para toda entrada)\n' "$senha"
    fi
done
printf '%d senha(s) válida(s) para toda entrada:\n' "${#validas[@]}"
imprimiveis=()
for senha in "${validas[@]}"; do
    if imprimivel "$senha"; then
        imprimiveis+=("$senha")
        printf '  0x%s  %s  <- ASCII imprimível\n' "$senha" "$(python3 -c "print(bytes.fromhex('$senha').decode('ascii'))")"
    else
        printf '  0x%s  %s\n' "$senha" "$(python3 -c "print(bytes.fromhex('$senha'))")"
    fi
done
if [ "${#validas[@]}" -eq 0 ] || [ "${#imprimiveis[@]}" -ne 1 ]; then
    echo "Esperava ao menos uma senha válida e exatamente uma imprimível" >&2
    exit 1
fi
senha=${imprimiveis[0]}
texto=$(python3 -c "print(bytes.fromhex('$senha').decode('ascii'))")

printf '\n== 3. Controle: bit 0 da senha imprimível invertido deve FALHAR ==\n'
errada=$(printf '%012x' $(( 0x$senha ^ 1 )))
python3 gerar_testbench.py prova "$errada" > "$temporario/errada.v"
para_smt2 prova "$temporario/errada.smt2" "$SYNTH" "$temporario/errada.v"
if "$SMTBMC" -s z3 -t 1 --noprogress "$temporario/errada.smt2"; then
    echo "Controle falhou: senha errada foi aceita" >&2
    exit 1
fi
printf 'flag: wctf{%s}\n' "$texto"
