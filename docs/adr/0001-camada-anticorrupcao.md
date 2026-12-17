# ADR 0001 — Camada anticorrupção entre serviço moderno e legado

## Contexto

O sistema legado simulado troca arquivos posicionais de 80 colunas, com
valores em centavos, códigos de retorno próprios e semântica de lote. Se esses
detalhes vazarem para o restante do sistema, toda regra de negócio passa a
depender do layout do legado — e trocar o legado um dia vira reescrever tudo.

## Decisão

Concentrar a tradução numa camada anticorrupção:

- `layout.py` é o único módulo que conhece posições, larguras e centavos;
- o restante do sistema trabalha com objetos de domínio (`Ordem`, `Retorno`)
  e valores em `Decimal`;
- conciliação, idempotência, retry e DLQ vivem fora do layout e não sabem
  que existe arquivo posicional.

## Consequências

- Mudança de layout do legado toca um módulo só, com testes próprios.
- A conciliação pode ser testada sem arquivo nenhum, só com objetos.
- O custo é uma tradução a mais para manter — aceitável, porque ela é
  exatamente a fronteira onde os erros de integração acontecem.
