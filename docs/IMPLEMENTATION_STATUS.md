# Estado de implementação e auditoria inicial

**Data da auditoria:** 2026-12-26
**Referência:** `Distributed_AuthLab_Plano_Mestre_Codex.md`, versão 1.0, Partes I a XIV (Parte XV não consta); gates complementados pelas instruções da Etapa 00 e pelo `AGENTS.md` existente
**Estado geral:** a fundação e os Prompts 01–06 estão publicados na branch `feature/codex-review-gate`; o PROMPT 07 foi implementado e publicado; G0–G3 aprovados e SHA remoto confirmado. O frontend usa endpoints reais de autenticação; APIs de recursos e serviços Linux reais permanecem em etapas futuras.

## Atualização da Fase 1 — Prompt 01

**Estado:** implementação documental concluída, commitada com assinatura SSH válida e enviada à branch de trabalho.

| Item | Estado | Dependências | Critério objetivo de aceite |
|---|---|---|---|
| Estrutura `backend/`, `frontend/`, `lab/`, `infrastructure/`, `docs/`, `scripts/`, `security/` e `.github/workflows/` | Implementada com README contextual em diretórios que ainda não têm código | Prompts das fases de implementação | Todos os caminhos existem e cada placeholder explica o escopo e por que não há aplicação ainda |
| README de execução | Atualizado para o estado real | Nenhuma | Não apresenta comandos de aplicação/Compose como executáveis antes de existirem manifests; indica Windows nativo e Kali VM |
| Segurança e contribuição | `SECURITY.md` e `CONTRIBUTING.md` criados | Confirmar canal privado antes de convidar relatos públicos | Escopo defensivo, branches, assinatura, gates e canal de divulgação sem inventar SLA ou contato |
| Changelog | `CHANGELOG.md` criado | Releases futuras | Registra apenas mudanças desta fundação, sem afirmar release de produto |
| Proteção de build context | `.dockerignore` criado; `.gitignore` existente preservado | Nenhuma | Env, segredos, chaves/certificados, dados, caches e builds excluídos; templates demonstrativos permitidos |
| Templates `.env.example` | Não criados, pois não há variáveis de runtime definidas | Decisões de configuração das fases futuras | Nenhum nome de variável inventado ou segredo criado |
| Testes de aplicação/lint/SAST/SCA/IaC | N/A nesta fase documental | Artefatos executáveis e ferramentas das fases futuras | Justificativa registrada; verificações documentais e scanner de segredos executados quando disponíveis |

**Limite de escopo:** nenhuma aplicação, dependência, serviço, workflow de CI, Dockerfile ou Compose foi inicializado. Os documentos existentes de arquitetura, threat model, segurança, ADR e estratégia de testes foram preservados, sem duplicação.

**Verificações do Prompt 01:** `git diff --check` e `git diff --cached --check` passaram; os diretórios requeridos foram confirmados no filesystem. `git check-ignore` confirmou exclusão de `.env`, `.env.local`, `secrets/`, chaves/certificados, SQLite, arquivos/diretórios de dump, `.venv`, `node_modules`, `dist` e logs; `.env.example` não é ignorado. Gitleaks 8.30.1 passou na árvore (`gitleaks dir --redact .`) e no diff staged (`gitleaks stdin --redact`), sem achados. Testes, lint, build, SAST, SCA, IaC e container scan são N/A: não há código, manifests, imagens ou infraestrutura. O executável Gitleaks não está no PATH e foi invocado pelo caminho do pacote WinGet.

**Gates para esta mudança:** G0 **PASS** (branch, base, stage alheio e escopo conferidos); G1 **PASS** (diff revisado, Gitleaks sem achados e verificações aplicáveis passaram; testes de aplicação N/A justificados); G2 **PASS** (destino e histórico verificados; commit assinado `095772a` enviado sem force push); G3 **PASS para publicação** (fetch confirmou `HEAD` local e `origin/feature/codex-review-gate` em `095772afa860dfdc8334ff6dd24716148de49c94`; checks CI N/A porque não há workflow ativo; PR não é necessário pela política vigente); G4 **N/A** (sem release). A atualização de governança foi commitada e enviada separadamente como `3f8200c`.

## Atualização da Fase 2 — Prompt 02

**Estado:** concluída; commit assinado `2db3786` enviado para `feature/codex-review-gate`; SHA remoto verificado.

| Tarefa | Estado | Dependências | Critério objetivo de aceite |
|---|---|---|---|
| Camadas FastAPI e health | Implementadas em `app/`; liveness não acessa serviços; readiness consulta PostgreSQL async e Redis com timeout | Python 3.12+, SQLAlchemy/asyncpg e Redis | Rotas de health testadas; readiness só responde pronto quando ambas as dependências passam |
| Configuração e HTTP | `AUTHLAB_` via ambiente, produção exige URLs válidas; erros sanitizados; CORS por allowlist; OpenAPI só em development | Valores de ambiente fornecidos fora do Git | Configuração inválida falha; nenhuma URL/stack/input sensível aparece na resposta |
| Estrutura futura | Pacotes para modelos, schemas, services, audit, engines, orchestrator, workers, analyzers e reporting; sem comportamento fictício | Fases de produto correspondentes | Limites explícitos e nenhum motor/campanha/login implementado |
| Ferramentas e lockfile | `pyproject.toml` e `uv.lock` para Python 3.12+; dependências de teste e segurança declaradas | `uv` e índice de pacotes | `uv sync --locked` e `uv lock --check` passam; dependências fixas no lock |
| Segurança de dependências | pytest atualizado para faixa sem advisory detectado; pip-audit passa | SCA via pip-audit | Nenhuma vulnerabilidade conhecida no ambiente resolvido |

`pytest`: 19 passaram; cobertura 98,29% (mínimo configurado 80%). Ruff, mypy, Bandit e pip-audit passaram. Smoke test com Uvicorn: `/health/live` retornou 200; `/health/ready` retornou 503 seguro sem serviços configurados. A prontidão foi testada com dependências simuladas para os caminhos positivo, falha e timeout; integração real PostgreSQL/Redis na VM Kali permanece pendente. O scan completo do diretório reportou 204 achados redigidos, todos sob `backend/.venv` ignorado; scans isolados de `backend/app`, `backend/tests` e histórico Git não encontraram achados. Celery não foi adicionado porque ainda não há fila/worker a executar; cryptography e Argon2 estão declarados por fazerem parte explícita da stack solicitada, embora os recursos de criptografia/autenticação permaneçam para fases posteriores.

Revisão de licenças/lock: `uv.lock` resolve 80 pacotes; `pip-licenses` leu metadados de 76 distribuições instaladas, sem licenças desconhecidas. `certifi` declara MPL-2.0; alguns pacotes declaram licenças duplas. Isso é inventário técnico, não parecer jurídico. A licença do próprio projeto continua pendente de confirmação do titular.

**Gates da Fase 2:** G0 **PASS**; G1 **PASS** (testes, lint, tipos, Bandit, pip-audit, lock, licença e scanner revisados; N/A real de integração documentado); G2 **PASS** (destino público autorizado e branch de trabalho conferidos; commit SSH assinado `2db3786`, push sem force); G3 **PASS para publicação** (fetch confirmou `HEAD` local e `origin/feature/codex-review-gate` em `2db378699721a68328f4c4b7c05dd696befaa67d`; checks CI N/A, pois não há workflow executável); G4 **N/A** (sem release).

## Atualização da Fase 2 — Prompt 03

**Estado:** concluída; commit assinado `0bf24dd` enviado para `feature/codex-review-gate`; SHA remoto verificado.

| Tarefa | Estado | Dependências | Critério objetivo de aceite |
|---|---|---|---|
| Configuração por ambiente | `development`, `test`, `lab`, `staging`, `production`; lab/staging/production exigem URLs de banco e Redis | Variáveis `AUTHLAB_` | Defaults não secretos; configuração ausente/inválida falha conforme ambiente |
| Segredos em runtime | `SecretStr`, entrada por ambiente ou arquivos Pydantic Settings no diretório montado por `AUTHLAB_SECRETS_DIR` | Provisionamento externo e permissões por ambiente | Valores não aparecem em repr, JSON, logs ou mensagens de validação; variáveis `VITE_*` ignoradas |
| Exemplo e operação | `backend/.env.example` com apenas settings não secretos; `docs/DEPLOYMENT.md` documenta isolamento, precedence, Vault/Docker Secrets futuros | Nenhuma integração com Vault implantada | Nenhuma credencial real, nenhum `.env` local carregado; decisões futuras explicitadas |
| Segurança | `SECURITY_REQUIREMENTS.md` atualizado com SEC-025 e estado parcial de SEC-005/011 | Revisão operacional futura | Controles testáveis, sem alegar store externo ou rotação implementada |

Testes do backend: 36 passaram; cobertura 97,04%. Incluem ambientes, URL inválida sem echo, fonte de arquivos montados, precedência de env, rejeição de `VITE_*`, repr/JSON/log e diretório de segredos inválido. A integração Vault e os serviços reais PostgreSQL/Redis permanecem fora desta fase.

**Gates do Prompt 03:** G0 **PASS**; G1 **PASS** (36 testes, lint, tipos, Bandit, pip-audit, URLs/erros redigidos, lock e scans de arquivos publicáveis); G2 **PASS** (destino e branch de trabalho conferidos; commit assinado `0bf24dd`, push sem force); G3 **PASS para publicação** (fetch confirmou `HEAD` local e `origin/feature/codex-review-gate` em `0bf24dd1ad89c2814ac5ca5448cb6d014bb62beb`; CI N/A sem workflow executável); G4 **N/A** (sem release).

## Escopo e método

Foram lidos integralmente o plano mestre e o README. A inspeção inicial incluiu árvore, histórico, configurações, dependências e ferramentas Windows. As atualizações atuais cobrem a fundação HTTP e a configuração segura por ambiente; não implementam comportamento de negócio.

No início da Etapa 00, PR #1 (`feature/phase-00-docs` → `main`) foi merged em 2026-12-26. O commit de trabalho `4c596fc` tem assinatura SSH validada localmente; o merge de GitHub está em `2a0f006`. Naquele momento o PR público mostrava zero reviews e nenhum check configurado. O plano e `AGENTS.md` foram rastreados em `main`; mudanças posteriores de governança e Fases 1–2 estão na branch de trabalho.

### Legenda

- **Não iniciado:** não há implementação verificável.
- **Em preparação:** documentação de base está sendo criada, sem funcionalidades de negócio.
- **Bloqueado por decisão/ambiente:** depende de definição ou recurso externo.
- **Concluído:** somente quando critérios objetivos e evidências forem satisfeitos.

## Mapeamento das Partes I–XV

| Parte | Escopo do plano | Estado real | Dependências | Critério objetivo de aceite da fase |
|---|---|---|---|---|
| I | Preparação do ambiente e repositório | **Em preparação**; ferramentas não configuradas no repo; instrução atual substitui WSL por Windows nativo e VM Kali | Definir versões suportadas; Git; Python/uv e Node/npm no Windows; acesso autorizado à VM Kali para Linux | Estrutura e proteções documentadas; ferramentas/versões registradas; nenhum segredo rastreado; comandos Windows e Kali distinguíveis e reproduzíveis |
| II | Arquitetura e backend | **Base FastAPI/health/config implementada na Fase 2; sem lógica de negócio** | PostgreSQL/Redis da VM Kali para integração real; fases posteriores para modelos e domínio | Health e configuração testados; lint/typecheck/SAST/SCA aprovados; integração real documentada como pendente |
| III | Frontend | **Aplicação e design system inicial implementados localmente no PROMPT 06**; integração de sessão e APIs de recursos parcial/pendente | Contratos da API, Node/npm e APIs de domínio | Build, lint, testes e axe aprovados; estados vazios sem dados inventados; nenhum segredo client-side |
| IV | Infraestrutura e isolamento | **Não iniciado; execução Linux na Kali** | VM Kali, runtime/container engine nela, topologia e política de rede aprovadas | Compose validado na Kali; workers/lab isolados; alvos internos allowlist; testes demonstram ausência de rota externa |
| V | Motores de auditoria | **Não iniciado** | Backend, alvos autorizados, ambiente sintético e contratos | Somente cenários benignos pré-definidos; testes de limite, sanitização e classificação aprovados; sem técnicas excluídas na seção 1.2 |
| VI | Criptografia e proteção de dados | **Não iniciado** | Classificação de dados, KeyProvider/KMS e política de retenção | Criptografia autenticada e rotação verificadas; chave mestra externa; testes negativos aprovados |
| VII | OWASP e MITRE ATT&CK | **Não iniciado** | Escopo implementado e versão/revisão das referências | Matriz rastreável a controles/testes e mapeamento defensivo versionado, sem alegação de certificação |
| VIII | Testes, qualidade e CI/CD | **Não iniciado** | Código, lockfiles, runner CI e ferramentas selecionadas | Suítes e scans aplicáveis passam; metas de cobertura do plano demonstradas; limitações externas registradas |
| IX | Monitoramento e auditoria | **Não iniciado** | Modelo de eventos, armazenamento, acesso e retenção | Eventos críticos auditados, dados sensíveis redigidos e testes de logging aprovados |
| X | Relatórios e interface final | **Não iniciado** | Findings/evidências, RBAC e requisitos de exportação | Exportações autorizadas, sanitizadas e testadas contra conteúdo ativo e injeção CSV |
| XI | Implantação e release | **Não iniciado** | Controles anteriores, ambientes e recuperação | Checklist de release com evidências; backup/restauração e rollback exercitados; sem serviços de lab expostos |
| XII | Ordem e critérios de conclusão | **Não iniciado**; cronograma do plano é estimativa | Conclusão incremental e DoD | Cada versão satisfaz critérios específicos e Definition of Done, não apenas presença de arquivos |
| XIII | Primeira execução | **Não iniciado; comandos do plano não executáveis no estado atual** | Código, manifests, Compose, VM Kali e configuração de rede | Serviços iniciam no ambiente destinado, health checks reais passam e integração é comprovada |
| XIV | Trabalho incremental | **Aplicado como processo**; fase 0 em curso | Revisão e verificação por fase | Não avançar fase com verificações bloqueadoras falhas ou não executadas |
| XV | Governança, threat model público e Security Gates G0–G4 | **Não consta no plano mestre encontrado** (arquivo presente é v1.0 e termina na Parte XIV); os gates foram fornecidos no prompt desta etapa e há instruções correspondentes no `AGENTS.md` existente | Modelo integral da Parte XV ainda não disponível; scanner de segredos; assinatura autorizada; branch/proteções e decisão de publicação | G0–G4 com estados e evidências; G1 aprovado antes de commit assinado; publicação só com G2/G3 aplicáveis e autorizados; G4 apenas em release final autorizada |

## Fases e tarefas rastreáveis

| Fase | Tarefas | Estado | Dependências | Aceite |
|---|---|---|---|---|
| 00 — Auditoria e preparação documental | Ler plano disponível; inventariar repo; registrar divergências I–XV; criar documentação e proteções; seguir `AGENTS.md` | **Merged; auditoria Codex pós-merge registrada, com exceção de sequência G3** | Revisão Codex/tooling aplicável; sem dependência de revisão humana independente por decisão do proprietário | Evidências e limitações registrados; cada prompt futuro tem revisão Codex e gates aplicáveis antes de commit assinado e push da branch de trabalho; PR não é padrão |
| 01 — Fundação do repositório | Estrutura, `.dockerignore`, convenções e docs operacionais | **Concluída; commit assinado `095772a` enviado e SHA remoto confirmado** | Fase 00; decisão sobre organização e fluxo Git | Diretórios/arquivos úteis; proteção de segredos validada; sem inicializar aplicações das fases seguintes |
| 02 — Backend e configuração | FastAPI, health endpoints, configuração e qualidade | **Concluída; commit assinado `2db3786` publicado e SHA remoto confirmado** | Fase 01; PostgreSQL/Redis Kali para integração real nas etapas de integração | Health liveness/ready verificáveis; produção falha sem configuração; testes, lint, tipo, SAST e SCA aprovados |
| 03 — Persistência e IAM | PostgreSQL, migrations, autenticação, sessão, MFA e RBAC | Não iniciado | Fase 02; decisões de dados e chave | Migrations revisadas; testes negativos de autenticação/autorização aprovados |
| 04 — Frontend | React, TypeScript, API e sessão visual | **PROMPTS 06–07 implementados e publicados; G0–G3 aprovados** | Backend auth existente; APIs de domínio e PROMPT 07 para reload/query integration | Build, lint/typecheck, testes, axe, lockfile e scans aprovados; limites documentados |
| 05 — Infraestrutura/lab | Containers, redes, alvos e SSRF | Não iniciado; serviços Linux na VM Kali | Acesso e hardening da Kali; modelo de rede | Isolamento provado; serviços sem exposição indevida; testes de destino bloqueado aprovados |
| 06 — Motores e orquestração | Web, network, simulador e workers | Não iniciado | Fases 03 e 05 | Cenários defensivos limitados e rastreáveis; cancelamento/limites verificados |
| 07 — Criptografia e controles | Proteção de dados, OWASP e ATT&CK defensivo | Não iniciado | IAM, KeyProvider e inventário de dados | Testes criptográficos, matriz de rastreabilidade e limites documentados |
| 08 — Qualidade e CI | Suítes, análise estática, dependências, segredos e IaC | Não iniciado | Fases implementadas e runner | Jobs aplicáveis passam sem segredos; scans e exceções têm evidência |
| 09 — Observabilidade e produto | Auditoria, análise, relatórios e integração | Não iniciado | Eventos e RBAC | Fluxos integrados testados, logs sanitizados, exportações protegidas |
| 10 — Release | Staging/produção, recuperação, auditoria e documentação final | Não iniciado | Todas as fases anteriores | Bloqueadores resolvidos e release recomendada com evidências |

## Inconsistências e limitações encontradas

1. **Ambiente divergente:** o plano assume Windows 11 com WSL2/Docker Desktop e inclui `wsl --install`; a instrução atual determina Windows nativo sem WSL e execução de serviços Linux/integração real na VM Kali. Comandos e documentação precisam ser separados por host e validados nessa VM.
2. **Compose não é executável como apresentado:** referências a `./backend` e `./frontend` sem Dockerfiles; serviços `web-lab` e `network-lab` aparecem na tabela, mas não no YAML; caminho `secrets/db_password.txt` não existe; variáveis/URL do backend não consomem a senha do Postgres; Redis não tem autenticação configurada; `worker` não recebe `DATABASE_URL`; frontend não declara proxy para `/api`; workers e `lab_net` não têm configuração suficiente para demonstrar o isolamento alegado.
3. **Comandos de inicialização prematuros:** `uv sync --locked`, `npm install` e `docker compose ...` dependem de manifests/lockfiles/Dockerfiles/Compose que ainda não existem. `uv init --package` depende de `uv` e seu comportamento deve ser verificado na versão fixada. `npm install` não é instalação reprodutível para CI; quando houver lockfile, avaliar `npm ci`.
4. **Dependências e versões:** o README lista tecnologias planejadas, não dependências instaladas. Não há `pyproject.toml`, `uv.lock`, `package.json`, lock npm ou imagens definidas no repo. O exemplo de CI usa tags mutáveis de Actions e reconhece que SHA precisa ser verificado.
5. **Configuração de saúde:** exemplo retorna `ready` sem verificar PostgreSQL/Redis. A futura prontidão precisa refletir dependências reais e ter timeout.
6. **Escopo da autorização:** `README.md` reforça laboratório e proibições, compatível com a seção 1.2. O plano menciona T1110 e simulações; qualquer evolução permanece limitada a contas/dados sintéticos, cenários controlados e observação defensiva. A linguagem e os controles devem impedir que distribuição de workers seja usada para evasão ou tentativa contra alvos arbitrários.
7. **Decisões ainda abertas:** versões exatas da stack; protocolo de execução na Kali e acesso Windows↔Kali; topologia de redes; API/frontend same-origin e proxy; estratégia de autenticação/MFA/CSRF; KMS/Vault; retenção e dados; fila e semântica de tarefas; imagens/digests; CI e política de branches; licença e canal privado de vulnerabilidades.
8. **README:** apresenta arquitetura e stack planejadas em tempo futuro, o que está coerente com ausência de código; árvore ilustrativa usa `arise/`, diferente do nome Distributed AuthLab/ARAPUCA; há sinais de texto com codificação incorreta em alguns trechos renderizados. O README foi preservado nesta fase.
9. **Parte XV ausente:** o plano mestre encontrado declara versão 1.0 e termina na Parte XIV. O `AGENTS.md` existente referencia “plano mestre v1.2” e Parte XV, mas esse modelo não está presente no repositório. As regras G0–G4 recebidas no prompt foram usadas para a auditoria; não foi inventado conteúdo para representar a Parte XV integral.
10. **Código público/licença/bootstrap:** código, exemplos e configuração devem ser tratados como públicos, sem depender de obscuridade; o threat model registra isso. Apache-2.0 é apenas proposta sujeita à confirmação do titular dos direitos. Bootstrap administrativo deve ser único, explícito, sem credencial padrão e com segredo fornecido fora do repositório; mecanismo/UX continuam pendentes.

## Estados dos Security Gates nesta execução

| Gate | Estado | Evidência / justificativa |
|---|---|---|
| G0 — escopo, baseline, branch e riscos | **PASS** | Escopo defensivo e estado Git inspecionados; branch de trabalho, base `main` e remoto existentes verificados; plano e `AGENTS.md` revisados. |
| G1 — diff, segredo, qualidade, licença/lockfiles e assinatura | **PASS com ressalva registrada** | Gitleaks 8.30.1 não encontrou achados no working tree, stage ou histórico. Commit `4c596fc` tem assinatura SSH válida. O `git diff --check` sinalizou quatro espaços Markdown intencionais nas linhas 4–7 do plano mestre, preservadas. Testes/lint/SAST/SCA/IaC são N/A para a alteração exclusivamente documental, sem manifests ou infraestrutura. |
| G2 — destino e push | **PASS** | Branch de trabalho foi enviada ao remoto `origin`; PR #1 publicou o diff. `origin/main` foi atualizado e conferido por fetch; sem force push. |
| G3 — PR, revisão e checks | **EXCEPTION — review pós-merge** | PR #1 foi merged pelo proprietário antes da revisão Codex e sem review/check do GitHub. A auditoria técnica Codex pós-merge desta execução cobre os arquivos documentais, assinatura, Gitleaks e limitações. Essa exceção de sequência permanece explícita. Pela decisão ADR-011, etapas futuras usam revisão Codex documentada antes do merge; não se exige revisor humano independente por padrão. |
| G4 — release | **N/A — não é fase de release** | Nenhuma tag, artefato ou publicação de release criada. |

## Fluxo vigente após ADR-011

- Cada prompt é uma unidade: revisão Codex e verificações aplicáveis; commit assinado; push ao branch de trabalho linear já autorizado; confirmação do SHA remoto. PR/merge não são obrigatórios.
- A branch de trabalho não substitui `main`; esta decisão não autoriza push direto para `main`/`develop` nem bypass de proteções.
- Se a chave pedir passphrase que não possa ser fornecida interativamente pelo proprietário, ou se assinatura/push/scans falharem, Codex mantém as alterações locais e marca o gate BLOCKED.
- A política Codex-review inicial (`d6d8750`), a atualização de publicação direta (`3f8200c`) e a Fase 1 (`095772a`) estão commitadas, assinadas e enviadas na branch `feature/codex-review-gate`. Foi necessário selecionar o `ssh-keygen.exe` nativo do Windows (`C:/Windows/System32/OpenSSH/ssh-keygen.exe`), porque a tentativa inicial com o programa default não consumiu a chave carregada no agent. A assinatura dos commits foi verificada; fetch confirmou o remoto em `095772afa860dfdc8334ff6dd24716148de49c94`. Não há workflow de CI ativo; o único arquivo em `.github/workflows/` é o README reservado para fase futura.

## Verificações desta fase

- Inspeção Git/árvore: concluída; PR #1 adicionou `.gitignore`, `AGENTS.md`, plano mestre e seis documentos em `docs/`.
- `git status`, `git ls-files` e histórico recente: consultados.
- Ferramentas detectadas por presença: `git`, `py`, `node`, `npm`, `wsl`; `uv`, Docker/Compose, TruffleHog, detect-secrets, Ruff, mypy, pytest, Bandit, pip-audit, Semgrep, Checkov, Trivy e Syft não encontrados no PATH. Gitleaks 8.30.1 está instalado sob o diretório local de pacotes WinGet, mas o diretório não está no PATH.
- Build, testes de aplicação, lint, Compose, integração com serviços, SAST/SCA/IaC e isolamento não são executáveis/aplicáveis ainda: artefatos de aplicação não existem. Nenhum serviço foi iniciado.
- `git diff --check` relata quatro espaços finais de quebra Markdown no plano mestre; não foram removidos para preservar o documento existente.
- Gitleaks 8.30.1: scans de diretório, diff staged e histórico passaram com exit code 0; saída mantida redigida.
- PR #1 foi merged; não havia checks nem review GitHub. A revisão Codex pós-merge constatou que o conteúdo desta etapa é documental, sem implementação de produto, e registrou as limitações acima.
- `git check-ignore`: `.env`, `.env.local`, secrets, certificado PEM, SQLite, `.venv`, `node_modules`, `logs` e `dist` são ignorados; `.env.example` e `.env.dev.example` continuam permitidos.
- A fase 00 está merged com exceção de sequência G3 registrada. A política de publicação direta e a Fase 1 estão publicadas em branch de trabalho. A Fase 1 não certifica segurança do produto.

## PROMPT 04 — Persistência, identidade e autorização

**Estado:** implementação local; sem commit/push nesta auditoria ainda. A migration inicial contém as 18 tabelas solicitadas e `role_permissions` (junção RBAC necessária). O modelo e os relacionamentos estão em `docs/DATA_MODEL.md`. Repositórios de listagem exigem predicado de autorização do serviço; há teste de FK, check, paginação, RBAC e rollback de transação.

**Aceite local:** `uv run pytest -q` — 42 aprovados, cobertura 98,59%; migration Alembic upgrade/downgrade validada em SQLite descartável; Ruff, mypy de `app/`, Bandit e pip-audit passaram. PostgreSQL real não estava disponível; compatibilidade específica PostgreSQL segue pendente para a fase de integração.

**Pendências:** verificar a migration em PostgreSQL descartável e validar macOS em máquina/CI correspondente. Não executar downgrade em base com dados. Propostas de ownership, compartilhamento, HMAC de tokens e armazenamento/retention de evidência permanecem abertas em `docs/DATA_MODEL.md`.

### Revisão final / gates PROMPT 04

- Testes Windows nativo: `uv run pytest -q` — **41 passed**, cobertura **98,59%**; Alembic upgrade/downgrade em SQLite temporário.
- `ruff check .`: **PASS**. `mypy app`: **PASS**, 24 arquivos. `bandit -r app -q`: **PASS**, sem achados. `pip-audit -r` sobre export do `uv.lock`: **PASS**, sem vulnerabilidades conhecidas. `uv lock --check`: **PASS**.
- Gitleaks 8.30.1 em fontes, migrations, manifests, lockfile e docs da etapa: **PASS**, nenhum segredo. Scan amplo da árvore local acusou itens no `.venv` ignorado (204); nenhum dos arquivos versionáveis da etapa acusou achados. Não stagei arquivos.
- **G0 PASS. G1 PASS com pendências registradas:** migration e rollback passaram em SQLite descartável; PostgreSQL real e macOS não foram testados e permanecem pendentes para integração/plataforma. Essa lacuna não limita o runtime a Linux nem exige Kali para desenvolver a aplicação.
- **G2 pendente até commit assinado e push. G3 N/A** (sem PR no fluxo vigente). **G4 N/A**, sem release. Base da branch `feature/codex-review-gate`: `814d1871b01576c0d055caf742a9968256559162`.

Correção após a última inclusão de teste: o resultado final é **42 passed**, cobertura **98,59%**, e `ruff check .` passou novamente. Os checks Bandit/pip-audit/Gitleaks listados acima foram executados; não houve achados nas fontes nem no histórico Git (10 commits). PostgreSQL específico fica pendente para a fase de integração, conforme ADR-013.

### Publicação PROMPT 04 — resultado final

- Commit assinado `1077f980b2f32068549563640cd27d22926f9324` enviado à branch `feature/codex-review-gate` no remoto autorizado `origin` (`ViniciusMat0s/arapuca`). Verificação posterior confirmou HEAD local e remoto no mesmo SHA.
- G2: **PASS**. G3: **PASS** para o fluxo direto vigente; nenhum PR criado e não há CI ativo para esta etapa. G4: **N/A**, nenhuma release.
- A aplicação deve rodar em Windows/macOS/Linux; esta etapa foi executada em Windows. A validação PostgreSQL real e a validação macOS seguem pendentes para integração/plataforma; não são alegadas como aprovadas.

## PROMPT 05 — Autenticação, sessões, MFA e RBAC

**Estado:** implementado localmente; revisão G1 e publicação ainda não concluídas. Arquivos incluem modelos e migration para sessões, TOTP, códigos de recuperação, tokens de reset e marcador de bootstrap; serviços/API para Argon2id, cookies opacos, CSRF, expiração/revogação, MFA, rate limit, recuperação de acesso, auditoria e permissões explícitas; CLI de bootstrap único; testes ASGI e CLI.

**Verificações executadas no Windows nativo:** Ruff format/check passou; mypy `app` passou em 34 arquivos; suíte pytest **66 passed**, cobertura branch **82,08%** (limiar 80%). Migration upgrade/downgrade em SQLite descartável foi executada pela suíte. Não foram configurados nem testados PostgreSQL/Redis/SMTP reais; macOS e Linux não foram executados. `uv` não está no PATH nesta sessão; comandos equivalentes foram executados pelos programas já instalados em `backend/.venv/Scripts`.

**Limitações e decisões pendentes:** frontend ainda não consome o fragmento de URL de recuperação; entrega SMTP não foi validada com provedor real; rate limit distribuído precisa ser verificado com Redis; configuração TLS e operação por proxy precisam de validação de implantação; rotação/recuperação da chave AES-GCM e retenção de sessões/auditoria continuam pendentes. Um administrador que perdeu o TOTP pode autenticar com um código de recuperação, mas a substituição do fator administrativo ainda não tem fluxo de autoatendimento; exige-se procedimento operacional controlado antes de staging. A chave de cifragem não tem valor padrão e bootstrap exige injeção em runtime.

O pedido de recuperação de senha retorna mensagem genérica e dispara a entrega por tarefa posterior à resposta HTTP; falha de entrega invalida o token e gera auditoria. Isso reduz o canal de enumeração por tempo de SMTP; continuam necessários testes de comportamento sob proxy e carga real.

### Revisão final / security gates PROMPT 05

- **G0 PASS:** escopo defensivo, branch `feature/codex-review-gate`, base `eb145d54ada644b20efa11a445e398360a6e5ecb`, upstream correspondente e conjunto de caminhos da etapa conferidos; sem alterações alheias.
- **G1 PASS:** 66 testes passaram, cobertura branch 82,08%; Ruff, mypy (34 arquivos), Bandit e pip-audit passaram. Gitleaks 8.30.1 não encontrou vazamentos nos caminhos da etapa nem nos 12 commits locais. `git diff --cached --check` sem erro. Dependências não foram alteradas; `uv.lock` foi escaneado, mas `uv lock --check` não pôde ser executado porque `uv` não está no PATH. Revisão verificou dados sintéticos, nenhum valor secreto e migration reversível em SQLite descartável.
- **Limitações G1:** PostgreSQL, Redis, SMTP real, macOS e Linux ainda não foram executados; sem frontend a recuperação não é end-to-end; procedimento para substituir TOTP administrativo perdido e rotação/recuperação da chave precisam ser decididos antes de staging. Esses limites não foram descritos como testes aprovados.
- **G2 PASS:** commit `66ed96a8914f14f366b05c6f584d26d33751795f` assinado via SSH (ED25519, fingerprint `SHA256:MH3BfXYPr+CaMYKD9mHa9/Ty604lq5QFGogVAyflQA0`) enviado sem force push para `origin/feature/codex-review-gate`. Fetch posterior confirmou HEAD local e remoto no mesmo SHA. Destino: repositório GitHub `ViniciusMat0s/arapuca`, branch de trabalho autorizada; `main` não foi alterada.
- **G3 PASS pelo fluxo direto vigente:** sem PR; SHA remoto verificado. Não há workflow/checks GitHub configurados para esta branch; a revisão e checks locais listados em G1 são a evidência disponível. Nenhum controle foi contornado. **G4 N/A:** nenhuma release solicitada ou criada.

## PROMPT 06 — Interface React, TypeScript e design system

**Estado:** frontend inicial implementado em `frontend/`; ainda não há APIs de domínio para alimentar ambientes, targets, campanhas, workers, análises, findings ou reports. Essas páginas mostram estado vazio explícito sem dados sintéticos inventados. A interface cobre login/logout existentes, navegação autenticada, dashboard vazio, tabelas/filtros/paginação desabilitada sem API, formulários, mensagens de erro e layout responsivo. Restauração de sessão após reload e integração de consultas ficam para PROMPT 07.

**Stack e segurança:** React/TypeScript/Vite, Router, TanStack Query, React Hook Form, Zod, Recharts, Lucide, Tailwind, Vitest/Testing Library e axe. Dependências exatas estão em `frontend/package.json` e `package-lock.json`. Vite usa proxy same-origin para `/api` e `/health`; nenhuma configuração `VITE_*` ou segredo client-side. Cookies usam `credentials: same-origin`, token CSRF existe somente em memória React, sem `localStorage`/`sessionStorage`; autorização segue exclusivamente no backend. API errors são genéricos e não mostram detalhes internos.

**Verificações Windows nativo:** `npm ci` — PASS (340 pacotes, zero vulnerabilidades reportadas na instalação); `npm run typecheck` — PASS; `npm run lint` — PASS; `npm test` — PASS (3 arquivos, 15 testes, incluindo axe e fluxos HTTP); `npm run build` — PASS; `npm audit --audit-level=low` — PASS (zero vulnerabilidades conhecidas). Build gerou chunks principais e de gráfico sem aviso de tamanho. Nenhum teste foi executado em macOS/Linux, navegador real, leitor de tela, backend integrado, banco/Redis, nem contra APIs de domínio inexistentes. Responsividade foi revisada por CSS, não por dispositivo físico. SAST dedicado para JavaScript e scanner de licença não foram usados; npm audit cobre advisories de dependência, não licença nem qualidade geral.

**Gates:** G0 PASS — branch `feature/codex-review-gate`, base remota conferida no início, sem alterações prévias alheias; escopo PROMPT 06. G1 PASS — testes, typecheck, lint, build, npm audit, Gitleaks em frontend/docs/histórico/diff staged e revisão do diff concluídos. SAST JavaScript dedicado e scanner completo de licenças não estão instalados; N/A/limitação registrada. G2 PASS — commit SSH assinado `291c089f09007c5397cd099764e999d083a58efd`, branch de trabalho autorizada, repositório público confirmado, histórico a enviar com um commit e nenhum dado privado identificado; push sem force e fetch confirmou SHA remoto idêntico. G3 PASS pelo fluxo direto autorizado: SHA remoto verificado, nenhum PR criado e nenhum workflow/check GitHub ativo. G4 N/A — sem release. Não foram adicionados dados reais, credenciais ou material secreto.

## PROMPT 07 — Cliente de API e integração de autenticação

**Estado:** implementação concluída e publicada; G0–G3 aprovados. O cliente HTTP tipado centraliza base path same-origin (`VITE_API_BASE_URL`, caminho relativo não secreto), serialização JSON, `credentials: same-origin`, timeout padrão de 10 s, AbortController, cancelamento, mapeamento de status e erros sem detalhes do servidor. TanStack Query restaura sessão via `/api/auth/me`, mantém identidade/CSRF apenas em memória, limpa consultas de outros principais em login/logout e limpa estado em 401 de solicitações autenticadas sem transformar 401 de login em loop de redirecionamento. Login e logout usam os endpoints existentes.

**Ajuste indispensável no backend:** o endpoint existente `/auth/me` não retorna CSRF e o token anterior não podia ser recuperado após reload sem armazenamento web. Foi criado `POST /api/auth/session/csrf`, que exige cookie válido e Origin mesma origem ou explicitamente configurada em CORS, troca atomicamente o digest CSRF e responde `Cache-Control: no-store`. Token antigo é invalidado. Não foi alterado o cookie de sessão nem a fronteira de autorização.

**Verificações Windows nativo:** frontend `npm run typecheck`, `npm run lint`, `npm test` (3 arquivos, 22 aprovados), `npm run build` e `npm audit --audit-level=low` (zero vulnerabilidades conhecidas) — PASS. Backend `.venv/Scripts/python.exe -m pytest -q` — 70 aprovados, cobertura 82,28%; Ruff check/format, mypy (34 arquivos) e Bandit — PASS. Testes cobrem timeout, cancelamento, rede, 401, 403, JSON/204, header CSRF, restauração, sessão expirada sem loop, origem ausente/maliciosa, rotação/invalidação do token anterior e ausência de sessão.

**Riscos/limitações:** integração real navegador→Vite proxy→FastAPI não foi executada; backend foi testado com TestClient/SQLite e frontend com mocks. macOS/Linux, navegador real, produção/TLS/CSP e API de domínio permanecem pendentes. A rotação CSRF ao abrir uma segunda aba pode invalidar o token em memória da primeira; sincronização entre abas não existe e deve ser decidida/testada antes de uso multiaba. G1 PASS — testes frontend/backend, typecheck, lint, build, npm audit, Ruff, mypy, Bandit, Gitleaks em backend/frontend/docs/histórico/diff staged e revisão do diff concluídos. SAST JavaScript dedicado e scanner completo de licenças não foram executados; npm audit cobre advisories, não licença. G2 PASS — commits SSH assinados `2100f106fe6f61ba9a802d096b3bd46ced151bc6` (integração) e `5ca8aebf16466114361dd314e265c91947aac0b3` (limpeza de cache), branch de trabalho `feature/codex-review-gate`, repositório público autorizado; push sem force e fetch confirmou o SHA remoto `5ca8aebf16466114361dd314e265c91947aac0b3`. G3 PASS pelo fluxo direto vigente: SHA remoto confirmado, sem PR e sem workflow/checks GitHub ativos. G4 N/A, sem release.
