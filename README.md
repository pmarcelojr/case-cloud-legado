# Integração cloud ⇄ legado (simulada)

Case prático de portfólio de **Marcelo Santos** — backend .NET e Python, APIs e AWS.

> **Aviso de simulação:** sistema, layout, contas, fundos e valores são fictícios.
> Este case não tem relação com sistemas reais de nenhum empregador.

## O problema

Muito sistema financeiro moderno precisa conversar com um legado que só troca
arquivos posicionais de largura fixa, em lote. O desafio não é gerar o arquivo —
é garantir que nada se perca nem duplique no caminho: retorno parcial, valor
divergente, recusa do legado e reprocessamento do mesmo arquivo são o dia a dia
dessa integração.

Este case simula essa conversa de ponta a ponta:

1. um serviço moderno gera o **arquivo de remessa** a partir de ordens fictícias;
2. o legado simulado devolve o **arquivo de retorno**;
3. o serviço **concilia** ordens × retornos: conciliadas, divergências e pendentes;
4. divergências vão para uma **DLQ** (pasta de arquivos JSON) para análise;
5. **reprocessar o mesmo arquivo não duplica efeito** (idempotência);
6. transporte instável é tratado com **retry e backoff**.

## Arquitetura

```mermaid
flowchart LR
    A[Ordens fictícias] --> B[Serviço moderno<br/>gera remessa]
    B -->|arquivo posicional 80 colunas| C[Sistema legado<br/>simulado]
    C -->|arquivo de retorno| D[Processador<br/>idempotente]
    D --> E[Conciliação]
    E --> F[Conciliadas]
    E --> G[Divergências → DLQ]
    E --> H[Pendentes]
    D -.->|retry + backoff| C
```

A camada que traduz o mundo moderno para o layout do legado — e protege o
restante do sistema dos detalhes dele — é uma **camada anticorrupção**
(ver [ADR 0001](docs/adr/0001-camada-anticorrupcao.md)).

## Layout do arquivo (80 caracteres por registro)

Remessa — detalhe:

| Posições | Campo | Formato |
|---|---|---|
| 1 | Tipo do registro | `D` |
| 2–11 | Id da ordem | numérico, zeros à esquerda |
| 12–19 | Conta | alinhada à direita |
| 20–25 | Fundo | alinhado à esquerda |
| 26 | Tipo da ordem | `A` aporte, `R` resgate |
| 27–39 | Valor | centavos, sem separador decimal |
| 40–47 | Data | `AAAAMMDD` |
| 48–80 | Espaços | preenchimento |

Retorno — detalhe:

| Posições | Campo | Formato |
|---|---|---|
| 1 | Tipo do registro | `D` |
| 2–11 | Id da ordem | numérico, zeros à esquerda |
| 12–13 | Status | `OK` ou `ER` |
| 14–17 | Código de retorno | texto |
| 18–30 | Valor confirmado | centavos |
| 31–38 | Data | `AAAAMMDD` |
| 39–68 | Mensagem | texto |
| 69–80 | Espaços | preenchimento |

Header (`H`) e trailer (`T`) abrem e fecham o arquivo; o trailer da remessa
traz quantidade de registros e valor total em centavos, para conferência.

Exemplos fictícios em [`examples/`](examples/): `ordens.json`, `remessa.txt`
e `retorno.txt`.

## Como rodar

Somente biblioteca padrão do Python 3.12 — nada para instalar.

```bash
PYTHONPATH=src python3 -m cloud_legado   # demonstração de ponta a ponta
python3 -m unittest discover -s tests -v # testes
```

## Decisões e trade-offs

- **Somente biblioteca padrão.** Sem FastAPI nem dependências: o case é sobre
  integração e conciliação, não sobre framework web. Roda em qualquer lugar e
  o CI fica trivial. Uma API HTTP entraria se o case pedisse exposição externa.
- **Idempotência por (hash do arquivo, id da ordem).** Reprocessar o mesmo
  retorno é seguro por construção, não por cuidado do operador. O estado fica
  em JSON nesta fatia; em produção seria uma tabela com chave única.
- **Divergência não é log, é fila.** Cada divergência vira um JSON na DLQ,
  pronto para análise e reprocessamento manual — nada some no meio do lote.
- **Dinheiro em `Decimal` e centavos no arquivo.** Nunca `float` para valor
  financeiro; o layout legado nem conhece separador decimal.
- **Retry com backoff exponencial** no transporte, com a espera injetável
  para o teste não dormir de verdade.

## Roadmap

- **Fase 2:** fila de mensagens entre serviço e legado (SQS), estado de
  idempotência em banco, métricas de conciliação e alerta de divergência.
- **Fase 3:** deploy em AWS (Lambda ou ECS) com Terraform, agendamento do
  lote e dashboard de pendências/divergências.
