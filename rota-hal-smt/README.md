# Frente 4 · Rota SMT via HAL do LockDown (HAL + Z3), com rota Yosys de apoio à Frente 5

A Frente 4 é a rota HAL + Z3 (`rota_hal.py` e `netlist_z3.py`). A pasta `yosys/` é a rota Yosys, de apoio à Frente 5, que fica com a comparação das duas rotas.

O desafio entrega `desafio/synth.v`, um somador de 32 bits feito só de portas básicas, com uma entrada `password` de 48 bits. O circuito só soma corretamente quando a senha está certa. A flag é `wctf{<senha em ASCII>}`, com `password[47]` como bit mais significativo. Fonte: [writeup do CloudLabs](https://blog.cloudlabs.ufscar.br/sec/wolv-ctf-2025-lockdown/), de onde vem o `synth.v`. A gate library é a da Frente 2 (`../frente2/lockdown.hgl`).

## Como executar

Com a imagem da Frente 1 disponível (ou construída pelo script), na pasta `rota-hal-smt/`:

```bash
./reproduzir.sh
```

O script monta o repositório somente leitura na imagem `lockdown-frente1:local` e roda `executar.sh` sem rede. Não altera nada da Frente 1.

## Rotas

| Arquivo | O que faz |
| --- | --- |
| `rota_hal.py` | Importa `synth.v` no HAL com `../frente2/lockdown.hgl` (a `example_library.hgl` não define `NAND`), confirma que cada bit da senha alimenta uma XOR e entrega as portas ao núcleo SMT. |
| `netlist_z3.py` | Converte as portas em fórmulas Z3 e resolve `ForAll(a, b): circuito == a + b`, enumerando todas as senhas válidas. |
| `yosys/` | `yosys-smtbmc` com Z3. A cobertura com 16 amostras de (a, b) enumera as senhas candidatas (excluindo as já achadas), e uma prova com (a, b) livres confirma cada uma para toda entrada. Um controle com um bit da senha invertido deve falhar. |

## Resultado

- Há **duas** senhas válidas, que diferem nos bits 23 e 32 ao mesmo tempo: `0x756e4c30634b` (`unL0cK`) e `0x756f4cb0634b` (`uoL\xb0cK`). Só a primeira é ASCII imprimível.
- Flag: `wctf{unL0cK}`.
- O HAL só importa a netlist; a tradução para Z3 é código próprio (`netlist_z3.py`), sem o plugin `z3_utils` do HAL.
- O `synth.v` foi gerado pelo Yosys 0.50, e o ambiente usa o 0.23. Para a leitura da netlist não faz diferença.
- A diferença para o writeup é que ele amostra 16 pares aleatórios de (a, b). Aqui a quantificação sobre todas as entradas é feita pelo solver, e a prova é um `assert` do `yosys-smtbmc`.

O registro da execução está em [evidencias/rota-hal-smt.txt](../evidencias/rota-hal-smt.txt).
