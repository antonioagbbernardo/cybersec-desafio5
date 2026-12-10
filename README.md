# LockDown — WolvCTF 2025

## Frente 1 · Ambiente e reprodução

A contribuição da frente é um ambiente de linha de comando com HAL, Yosys e Z3, mais uma verificação automatizada com uma netlist sintética. A verificação cobre a importação gate-level no HAL e uma propriedade formal verificada por Yosys, `yosys-smtbmc` e Z3. O circuito de teste implementa uma única porta XOR, com comportamento conhecido.

## Como executar

Em um computador com Docker funcionando, execute o comando abaixo na raiz desta pasta.

```bash
./reproduzir.sh
```

A primeira execução precisa de internet para baixar a imagem-base, os pacotes Debian e o código do HAL. A compilação usa quatro tarefas em paralelo por padrão. Use `BUILD_JOBS=2 ./reproduzir.sh` se a construção exceder a memória disponível. A imagem tem alvo `linux/amd64`. Em outras arquiteturas, o motor de contêiner precisa oferecer emulação para esse alvo.

O script também aceita `MOTOR_CONTAINER=podman ./reproduzir.sh` em um host com Podman configurado. A etapa de teste roda sem rede, com sistema de arquivos da imagem somente leitura e `/tmp` gravável. O contêiner é removido ao final. O código de saída indica falha se a construção ou uma verificação falhar.

### Conferir a imagem gerada

```bash
docker image ls lockdown-frente1:local
```

Se a imagem estiver disponível localmente, a listagem mostra `lockdown-frente1` com a tag `local`. O contêiner dos testes é removido quando a execução termina, por isso a lista do `docker ps` (inclusive com `-a`) fica sem essa entrada.

### Abrir um terminal no ambiente

```bash
docker run --rm -it --platform linux/amd64 --network none lockdown-frente1:local bash
```

Em outro terminal, use `docker ps` para ver o contêiner enquanto o Bash estiver aberto. Digite `exit` dentro do contêiner para encerrar a sessão.

## Versões fixadas

| Componente | Versão ou origem |
| --- | --- |
| Imagem-base | `debian:bookworm-slim`, fixada pelo digest no Dockerfile |
| HAL | `v4.4.1`, commit `50b676472ea5e7a33ce6e6284bc6356f5159d40e` |
| Yosys | `0.23`, pacote Debian `0.23-6` |
| `yosys-smtbmc` | Executável fornecido pelo mesmo pacote `yosys=0.23-6` |
| Z3 | `4.8.12`, pacotes Debian `z3`, `libz3-dev` e `python3-z3` em `4.8.12-3.1` |

O script imprime as versões instaladas e consulta qual pacote fornece `yosys-smtbmc`. As demais dependências de compilação são resolvidas pelos repositórios Debian Bookworm durante o build.

## O que a verificação confere

1. **HAL.** Os bindings Python carregam os plugins `hgl_parser`, `verilog_parser` e `z3_utils`. O HAL importa `verificacao/circuito.v` usando `example_library.hgl`, distribuída com o HAL, e confirma a instância `u_xor`. Uma consulta separada verifica o binding Python do Z3.
2. **Yosys, `yosys-smtbmc` e Z3.** O Yosys lê a mesma netlist, junta o modelo Verilog da célula e gera uma representação SMT-LIB. O script confere se o modelo tem exatamente uma asserção e pede ao `yosys-smtbmc` que a verifique com Z3. O resultado esperado é `Status: PASSED` para `y == (a != b)`, com `a` e `b` livres.

O HAL foi configurado para uso por terminal e Python. A compilação desativa a interface gráfica, a exportação GEXF e os plugins `graph_algorithm` e `netlist_preprocessing`. Os testes de importação e de verificação formal usam o circuito XOR. A execução da solução de recuperação da senha do LockDown fica fora desta entrega.

O Dockerfile cria o diretório de configurações que o instalador do HAL 4.4.1 espera mesmo em uma compilação sem GUI. O teste Python descarrega os plugins antes de encerrar para evitar a falha de segmentação observada na finalização do HAL.

## Evidências

A execução de `./reproduzir.sh` pelo Docker na máquina de um integrante retornou `Status: PASSED` e código de saída `0`, conforme o relato da execução. O [registro de validação](evidencias/validacao.txt) também preserva a saída da verificação inicial via PRoot, com as versões observadas e os resultados dos testes de controle.

## Frente 4 · Rota SMT via HAL

A Frente 4 é a rota HAL + Z3. A pasta `rota-hal-smt/` também traz uma rota Yosys (`yosys/`), que serve de apoio e ponto de partida para a Frente 5 (rota Yosys / `yosys-smtbmc` e comparação das duas rotas). A Frente 5 pode reaproveitá-la, ajustá-la ou substituí-la.

A pasta resolve o desafio com solvers SMT, sobre o ambiente da Frente 1 e a gate library da Frente 2, sem alterá-los. O circuito é um somador de 32 bits (`a`, `b`) com uma entrada extra `password` de 48 bits e 213 portas (AND, OR, XOR, XNOR, NAND, NOR). A senha correta faz a saída `c` ser igual a `a + b` para qualquer entrada.

### Como executar

Com a imagem da Frente 1 já construída, execute dentro de `rota-hal-smt/`:

```bash
./reproduzir.sh
```

O script monta o repositório somente leitura no contêiner, sem rede, e roda `executar.sh`. A imagem padrão é `lockdown-frente1:local` em `linux/amd64`. Em um Mac com chip Apple, `PLATAFORMA=linux/arm64 IMAGEM=lockdown-frente1:arm ./reproduzir.sh` usa uma imagem nativa construída com o mesmo Dockerfile.

### Arquivos

| Arquivo | Função |
| --- | --- |
| `desafio/synth.v` | Netlist do desafio, baixada do [blog do CloudLabs](https://blog.cloudlabs.ufscar.br/sec/wolv-ctf-2025-lockdown/). A gate library é a da Frente 2, `frente2/lockdown.hgl`. |
| `rota_hal.py` | Importa a netlist no HAL, faz a análise estrutural e entrega as portas ao núcleo SMT. |
| `netlist_z3.py` | Converte as portas em fórmulas Z3 e resolve `ForAll(a, b): c == a + b`. Também lê o Verilog direto, sem HAL. |
| `yosys/` | Rota Yosys + `yosys-smtbmc` + Z3: cobertura, prova e controle negativo. |
| `executar.sh` | Roda as duas rotas dentro da imagem. |

### Rota HAL + Z3

1. O HAL importa `synth.v` com `frente2/lockdown.hgl`. A `example_library.hgl` distribuída com o HAL não define NAND e não serve para esta netlist.
2. Uma checagem estrutural confirma 213 portas e que cada bit de `password` alimenta exatamente uma porta XOR. Isso mostra onde a senha entra, mas não revela qual valor ela deve ter.
3. As portas extraídas do HAL viram fórmulas Z3. O solver recebe `ForAll(a, b): c == a + b` e enumera todas as senhas que satisfazem a condição.

O writeup do CloudLabs confere 16 pares `(a, b)` aleatórios, o que é uma amostra. Aqui a quantificação é universal.

**Sobre o nome da rota.** O HAL é usado só para importar a netlist e extrair as portas, os pinos e as redes. A tradução para Z3 é código próprio (`netlist_z3.py`): a rota não usa o plugin `z3_utils` do HAL, e por isso "via HAL" quer dizer "a netlist vem do HAL". O ganho está na formulação (`ForAll` sobre todas as entradas e enumeração de todas as senhas), não em uma API SMT do HAL.

**Versão do Yosys.** O `synth.v` foi gerado pelo Yosys 0.50, e o ambiente usa o 0.23. Isso não afeta a leitura da netlist (o HAL e o Yosys 0.23 a leem sem erro, e as 213 portas conferem).

### Rota Yosys (apoio à Frente 5)

Esta rota não faz parte da Frente 4. Ela confirma o resultado da rota HAL + Z3 por um caminho independente. A comparação de tempo e de esforço de modelagem entre as duas rotas ainda não foi feita.

1. **Cobertura.** O Yosys gera o modelo SMT-LIB de um testbench com 16 pares `(a, b)` aleatórios (semente fixa) e uma senha livre, sem filtro de ASCII. O `yosys-smtbmc` pede ao Z3 uma senha que alcance o `cover`, e a saída é lida do VCD. A cada senha achada, ela é excluída e o `cover` é repetido, até ele ficar inalcançável.
2. **Prova.** Para cada senha achada, com `a` e `b` livres, o `assert c == a + b` retorna `Status: PASSED` se ela vale para todas as entradas. As duas senhas foram provadas.
3. **Controle negativo.** Com o bit 0 da senha imprimível invertido, o mesmo `assert` retorna `Status: FAILED`.

### Resultado

Existem exatamente duas senhas válidas, que diferem nos bits 23 e 32 ao mesmo tempo:

| Senha | Bytes | ASCII imprimível |
| --- | --- | --- |
| `0x756e4c30634b` | `unL0cK` | sim |
| `0x756f4cb0634b` | `uoL\xb0cK` | não |

A flag é `wctf{unL0cK}`, com `password[47]` como bit mais significativo. O writeup do CloudLabs não menciona a segunda senha. A rota Yosys também encontra as duas, e só depois separa a imprimível (bytes entre `0x20` e `0x7e`).

### Evidências e limites

O registro completo, com versões, saída das duas rotas e conferências adicionais, está em [evidencias/rota-hal-smt.txt](evidencias/rota-hal-smt.txt). Essa execução foi feita na imagem `linux/arm64`, com as mesmas versões de HAL 4.4.1, Yosys 0.23 e Z3 4.8.12 da Frente 1. A execução em `linux/amd64` não foi repetida. A rota Yosys foi testada antes na imagem Debian com Yosys 0.23-6 e Z3 4.8.12.

## Fontes

- Desafio e rotas documentadas pelo CloudLabs. [WolvCTF 2025 — LockDown](https://blog.cloudlabs.ufscar.br/sec/wolv-ctf-2025-lockdown/)
- Código e biblioteca de células de exemplo do HAL. [HAL v4.4.1](https://github.com/emsec/hal/tree/v4.4.1)
- Pacotes das ferramentas usados no ambiente. [Yosys no Debian Bookworm](https://packages.debian.org/bookworm/yosys) · [Z3 no Debian Bookworm](https://packages.debian.org/bookworm/z3)
