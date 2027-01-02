# Inventário técnico de licenças dos containers — 08-B

Complemento PROMPT 11, 2027-01-02: **AsyncSSH 2.26.0** é a única distribuição nova; cryptography e typing_extensions já estavam fixadas. Wheel/sdist conferidos contra hashes oficiais no lock; SPDX declara **EPL-2.0 OR GPL-2.0-or-later**, conforme [metadados oficiais](https://pypi.org/project/asyncssh/2.26.0/). Não é rotulada como licença permissiva nem define a licença pendente do AuthLab. Runtime backend: 101 entradas SPDX/7 NOASSERTION; novo OpenSSH: 33/1; PostgreSQL: 72/3. Os NOASSERTION são descritores/metadados com complemento de inventário anterior aplicável, sem reescrever SBOM. A nova imagem SSH usa o mesmo lock APK/Alpine verificado, mudando somente conta sintética/configuração/coletores; suas chaves são montadas e não integram a imagem. SCA dos três IDs sem achados nesta execução; publicação/redistribuição binária continua sujeita ao G4 e decisão do titular.

Complemento PROMPT 10, 2027-01-02: backend `10-candidate` mantém as 34 distribuições de runtime do lock anterior; h11 **0.16.0**, já transitivo, agora é dependência direta exata. [Metadados oficiais da versão](https://pypi.org/project/h11/0.16.0/) e `LICENSE.txt` declaram MIT. Hashes e versões transitivas não foram alterados. SPDX desta execução: backend 100 entradas/7 NOASSERTION, PostgreSQL 72/3, com complemento de revisão abaixo ainda aplicável. Nada foi reescrito para ocultar NOASSERTION. SCA dos dois IDs efetivos sem achados; isso não concede licença ao AuthLab nem autoriza distribuição binária/G4.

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

## Complemento técnico — laboratório do PROMPT 09

Inventário histórico antes da correção: backend candidato 100 entradas/7 NOASSERTION (mesmas classes já mapeadas acima), PostgreSQL 72/3, OpenSSH próprio 33/1 e candidata Juice 20.5.0 629/31. As candidatas sem correção foram abandonadas. Os parágrafos seguintes registram a triagem desses metadados; o resultado final corrigido está ao fim desta seção. Não foram reescritos campos do scanner; inventário não aprova CVEs nem distribuição de imagens.

Juice Shop declara MIT no package.json raiz e na fonte upstream. O subpacote frontend 20.5.0 é identificado separadamente pelo scanner sem declaração própria. Node 24.22.3 tem licença MIT e componentes incorporados com termos próprios, conforme o [LICENSE da versão](https://github.com/nodejs/node/blob/v24.22.3/LICENSE). Registros GCC/bibliotecas repetidos no SPDX têm copyright instalado; considerar GPL e GCC Runtime Library Exception conforme as bibliotecas, sem concluir que todos sejam componentes independentes. `libzstd` tem copyright instalado com BSD-3-Clause ou GPL-2 e seções Zlib/Expat. `media-types` declara termos ad-hoc no copyright Debian; `tzdata`/legacy declara domínio público no copyright instalado. Os textos e obrigações continuam sujeitos à revisão de distribuição/G4.

Os nomes npm sem declaração foram confrontados com os arquivos reais, por leitura JSON/texto sem executar o código dos pacotes: `@socket.io/component-emitter` e `engine.io-parser` têm descritores CJS/ESM internos sem versão/licença, mas seus pacotes raízes declaram MIT; `hashids-esm` é descritor interno de hashids/MIT. `baz`, `browser_field`, `false_main` e `invalid_main` são fixtures de teste incluídas sob resolve/MIT; `beep-boop` é exemplo de github-from-package/MIT, não dependência instalada independente. `esprima` 1.0.4 tem declaração BSD em array legado. `domhandler` 2.1.0 e `domutils` 1.1.6 não declaram licença em package.json, mas seus arquivos LICENSE instalados contêm as duas condições BSD de redistribuição e disclaimer; não se inferiu licença apenas do pacote pai. Essa revisão explica as classes NOASSERTION sem converter o inventário original em certificação.

OpenSSH/APKs incluem os termos SSH-OpenSSH e das bibliotecas de base. O wrapper Juice e a conta SSH sintética não alteram a licença upstream nem dão licença ao AuthLab. Artefatos e relatórios permanecem privados; código/receitas só podem ser publicados depois dos gates aplicáveis. Nenhuma aprovação jurídica ou de release foi inferida desta análise.

**Runtime Juice corrigido:** SPDX final com **504 entradas e 7 NOASSERTION**. São o descritor OCI, Node 24.24.0 e descritores internos CJS/ESM de component-emitter/engine.io-parser e hashids-esm, classes já explicadas acima. A licença Node copiada da imagem oficial acompanha o binário; o LICENSE MIT upstream acompanha a aplicação. As declarações de raiz dos três módulos npm são MIT. O novo lock npm contém 463 entradas; NeDB mantido, JWT, Handlebars e demais dependências preservam seus textos de licença. `tar` 8.2.3 declara BlueOak-1.0.0; SQLite do Alpine é dinâmico e os termos APK/bibliotecas seguem no inventário. Runtime não contém ferramentas de build, Debian antigo, MarsDB, hbs ou notevil. SCA final zero, sem exceção ou supressão; a revisão técnica não elimina obrigações de notices/fonte correspondente antes de G4 nem confirma a licença do AuthLab.
