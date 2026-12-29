# Inventário técnico de licenças dos containers — 08-B

Data: 2026-12-28. Escopo: integração privada Linux amd64, imagens construídas na VPS, distribuições Python instaladas e dependências de produção incorporadas aos assets frontend. Não concede licença ao AuthLab, não é parecer jurídico e não aprova redistribuição de imagens ou release. A licença do projeto continua dependente do titular (ADR-009).

## Inventário observado

Scout 1.28.0 gerou SPDX 2.3 das quatro imagens. Relatórios integrais permanecem privados; somente totais sanitizados são publicados. `packages` inclui descritores, metapacotes e detecções duplicadas. Nenhum campo `NOASSERTION` foi reescrito para simular aprovação.

| Runtime | Entradas SPDX | `licenseDeclared=NOASSERTION` | Complemento de revisão |
|---|---:|---:|---|
| Backend | 100 | 7 | 34 distribuições Python, todas com licença/classificador em METADATA |
| Frontend | 29 | 1 | 53 dependências de produção npm, todas com declaração e arquivo de licença/notice |
| PostgreSQL | 72 | 3 | Pacotes APK fixados e binários upstream sem alteração de código |
| Valkey | 38 | 3 | BSD-3-Clause no COPYING da versão e no SPDX do fornecedor |

As distribuições Python declaram MIT, MIT-0, BSD-3-Clause, Apache-2.0, PSF-2.0 e expressões duplas correspondentes. O frontend declara MIT, ISC, BSD-3-Clause ou combinação dessas licenças. Pacotes Alpine incluem também GPL/LGPL, ICU, OLDAP, X11, Zlib e outras expressões do fornecedor; não foram rotulados genericamente como MIT/BSD. Os locks APK registram cada pacote/versionamento do frontend e PostgreSQL.

O build frontend gera `THIRD_PARTY_NOTICES.txt` com os textos originais LICENSE/COPYING/NOTICE das dependências de produção instaladas. Falta de declaração ou arquivo faz o build falhar. Na VPS o arquivo foi servido com HTTP 200 e 53 seções. Controles positivo e negativo verificam preservação e recusa de pacote sem texto de licença. Arquivos `dist/` não são versionados.

## Entradas sem declaração no scanner

| Entrada | Revisão técnica e referência |
|---|---|
| Quatro descritores OCI das imagens | Agregações de inventário, não componentes adicionais. A licença do AuthLab continua pendente; o descritor não a concede. |
| `.python-rundeps` | Metapacote virtual da receita Python/Alpine; dependências reais inventariadas separadamente. |
| CPython 3.12.16 | PSF-2.0 e avisos dos componentes incorporados, conforme a [documentação oficial](https://docs.python.org/3.12/license.html). |
| `libgcc`/`libstdc++` 14.2.0-r6 identificados no backend | Bibliotecas GCC: GPLv3 com GCC Runtime Library Exception 3.1; a exceção não elimina obrigações da própria biblioteca. [Fonte oficial GCC](https://gcc.gnu.org/onlinedocs/libstdc++/manual/license.html). |
| `uvloop` 0.24.0 | METADATA instalado declara MIT e classificadores MIT/Apache. A versão publica [LICENSE-MIT](https://github.com/MagicStack/uvloop/blob/v0.24.0/LICENSE-MIT) e [LICENSE-APACHE](https://github.com/MagicStack/uvloop/blob/v0.24.0/LICENSE-APACHE). |
| `tzdata` 2026f, repetido em três imagens | [IANA](https://data.iana.org/time-zones/tzdb-2026f/LICENSE): domínio público como regra, com exceções BSD-3-Clause em arquivos especificados. |
| PostgreSQL 17.12 | [PostgreSQL License oficial](https://www.postgresql.org/about/licence/). Binários e extensões upstream copiados sem modificar seu código. |
| Valkey 8.1.13, detecção genérica duplicada | [COPYING oficial](https://github.com/valkey-io/valkey/blob/8.1.13/COPYING): BSD-3-Clause. A entrada `valkey-server` do mesmo inventário já declara essa licença. |

A revisão identifica componentes e termos declarados sem alterar o relatório original. Redis 7.4/RSALv2/SSPLv1 foi retirado da composição padrão; volumes/containers legados foram preservados e não incorporados à instalação nova.

## Obrigações antes de redistribuição/G4

Conservar avisos, disclaimers e textos exigidos; revisar fonte correspondente/oferta para componentes GPL/LGPL e condições das exceções, inclusive bibliotecas incorporadas em wheels. Conferir arquivos presentes nas imagens e materiais da distribuição. O inventário e os notices frontend não substituem todas essas obrigações. Confirmar licença e autoridade do titular do AuthLab antes de adicionar LICENSE. Nesta etapa não houve publicação de imagens, tag ou release; o aceite técnico da integração privada não equivale ao aceite de distribuição binária.
