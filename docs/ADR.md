# Registro de decisões arquiteturais (ADR)

Este arquivo registra contexto e estado das decisões. **Proposta não significa aprovação.** Decisões só mudam para “Aceita” quando houver responsável, data, alternativas avaliadas e consequência registrada. Nenhuma decisão técnica listada abaixo está aprovada apenas por aparecer no plano.

## ADR-023 — Adaptador SSH com capability por IDs e comandos fechados (PROMPT 11)

- **Estado:** aceita tecnicamente por revisão Codex em 2027-01-02 após suíte Windows/Linux, testes OpenSSH/PostgreSQL reais, isolamento e SCA sem achados. Não é auditoria independente nem aceite de produção.
- **Decisão:** ABC async com retornos/erros tipados e interfaces NetworkAccess/LabSecretStore, desacoplada de DB/orquestrador. Backend centraliza RBAC/ownership/campanha, perfil fechado e quota atômica de ambiente/campanha; adaptador só recebe IDs/capabilities. Uma chave e uma conexão por operação, sem retry, senha ou credenciais alternativas; host pin provisionado independentemente, DNS/IP/peer validados.
- **Laboratório:** novo OpenSSH em projeto privado separado, chave/account sintéticos exclusivos, ForceCommand e duas operações de leitura sanitizada. Preserva OpenSSH banner-only anterior, chaves do operador/assinatura e serviços existentes. Raw logs ficam efêmeros no serviço; só controles/contadores limitados entram em evidências.
- **Alternativas:** shell/SSH remoto arbitrário e subprocesso SSH usando config/agente do operador rejeitados. AsyncSSH 2.26.0 fixado para I/O async e streaming; licença declarada EPL-2.0 OR GPL-2.0-or-later registrada, sem inferir licença final/redistribuição do AuthLab. FTP/RDP somente contratos/ameaças/aceite documentados, sem conectores vazios.
- **Aceite:** suíte nativa Windows/Linux, integração OpenSSH/PostgreSQL reais, configuração inválida, timeout, host pin inválido, negação de auth sem repetição, sanitização, quotas, lint/tipos/SAST/SCA e preservação conferidos. Detalhes e limitações em `NETWORK_ENGINE.md`; evidências/gates em `IMPLEMENTATION_STATUS.md`. Outros protocolos/hosts e produção permanecem fora do aceite.

## ADR-022 — Motor Web de observação por IDs e redução de evidências (PROMPT 10)

- **Estado:** aceita tecnicamente por revisão Codex em 2027-01-02, no escopo autorizado da seção 15, após testes Windows/Linux/PostgreSQL e SCA sem achados. Não equivale a revisão humana independente ou aceite de produção.
- **Decisão:** reutilizar autorização/guard da fase 09, somente GETs de catálogo fechado, quotas persistidas compartilhadas de campanha e ambiente, relógio do banco, redirects zero por padrão e no máximo dois caminhos predefinidos na mesma origem. Sem credenciais ou alteração de origem. Cliente h11 com IP fixado/peer validado, timeout, framing/tamanho limitados e fechamento assíncrono.
- **Alternativas:** HTTP client genérico com URL/redirect/proxy livres foi descartado por ampliar a fronteira SSRF; cookie store compartilhado persistente foi adiado para evitar persistência de segredo e acoplamento a futuros workers. Cookies sintéticos ficam isolados em memória, expiram e são revogados; outro processo/reinício falha fechado, sem reposição de quota.
- **Evidência:** persistir somente status/sinais allowlisted e estrutura de JSON, sem strings/corpos/cookies/Authorization/PII. Resultado inclui análise, confiança explicada, evidências e limitações. 429 sozinho é inconclusivo; eficácia só no cenário de fixture com controles antes/depois e negações repetidas. Não se infere eficácia geral.
- **Integração:** projeto privado próprio na VPS autorizada, API/PostgreSQL sem portas publicadas; sem migração do banco do operador, worker ou credenciais padrão. Dois testes PostgreSQL opt-in usam schemas efêmeros em banco exclusivo. Suíte, migrations reais, concorrência, SCA, scans e revisão registrados no status. Detalhes em `WEB_ENGINE.md`. Sessões distribuídas, outros hosts e release permanecem fora do aceite.

## ADR-000 — Desenvolvimento Windows nativo e serviços na VM Kali

- **Estado:** Premissa operacional vigente (instrução do projeto, 2026-12-26); detalhes de implementação pendentes.
- **Contexto:** O plano original assume WSL2/Docker Desktop, mas a instrução vigente determina Windows nativo sem WSL e execução de serviços Linux/integração real na VM Kali.
- **Direção:** Ferramentas de desenvolvimento e edição permanecem no Windows; serviços Linux e integração real rodam na VM Kali.
- **A decidir:** transporte/orquestração até Kali, exposição de portas, autenticação, firewall, redes e localização de dados.
- **Consequência:** comandos `wsl --install` e pressupostos de serviço local devem ser substituídos ou rotulados como incompatíveis; não alegar isolamento sem prova de rede.

## ADR-019 — VPS como ambiente adicional de integração da aplicação

- **Estado:** direcionamento autorizado pelo proprietário e executado em 2026-12-28; integração privada da aplicação, sem aceite de produção ou laboratório de alvos.
- **Contexto:** o proprietário informou VPS Hostinger KVM8, identificou o destino na conversa e pediu executar nela antes de novos testes de runtime. A primeira identidade foi recusada; com autorização explícita criou-se uma chave exclusiva fora do repositório. Após o cadastro público confirmado pelo operador, inspeção somente leitura identificou SO/recursos e serviços existentes, antes da implantação separada.
- **Direção:** preservar Windows nativo e os serviços locais; preparar projeto remoto exclusivo `authlab-vps-integration`, dados sintéticos, secrets por instalação, frontend em loopback e acesso por túnel SSH. Não alterar serviços de terceiros nem publicar portas na Internet.
- **Limites:** não altera o escopo defensivo, não transforma a VPS em laboratório de alvos vulneráveis e não comprova egress da `lab_net`. Kali continua reservada à integração de laboratório e isolamento no escopo correspondente. Não declarar a VPS de produção nem a etapa aprovada com SCA/G1 pendentes.
- **Evidência:** chave exclusiva e verificação estrita do host conhecido; Ubuntu 24.04.4 x86_64, Docker 29.6.1/Compose 5.3.0; testes backend/frontend, migrations, persistência e falhas de cache passaram. A comparação dos 12 containers anteriores não encontrou recriação/reinício. As imagens da VPS foram exportadas e verificadas por SHA-256 para SCA no Scout já autenticado no Windows, sem transferir credenciais Docker. Procedimento em `docs/VPS_INTEGRATION.md`.

## ADR-021 — Cadastro fechado de alvos e laboratório separado (PROMPT 09)

- **Estado:** aceita tecnicamente em 2026-12-29 por Codex no escopo autorizado pelo proprietário, após integração real e SCA final sem achados; publicação conforme gates registrados no status.
- **Decisão:** cadastro administrativo por ownership; alvo referencia perfil do operador, sem host/URL livre; campanha requer autorização administrativa explícita. Resolvedor exige RBAC, ambiente/alvo ativos, vínculo da campanha, orçamento atômico em PostgreSQL e estado da política. Transporte fixa IP aprovado, compara peer, mantém verificação TLS e recusa redirects. Contrato de tarefa contém apenas UUIDs; nenhum worker foi criado.
- **Laboratório:** projeto separado `authlab-lab-09`, rede dual stack interna com gateway isolated, sem portas publicadas. Juice Shop fixado por tag/digest com dados sintéticos e senhas aleatórias não exibidas; OpenSSH próprio com APKs fixados, conta bloqueada e sem login/forwarding. Não altera a aplicação anterior, credenciais ou firewall global. A autorização posterior do proprietário cobre estes alvos reais na VPS, substituindo a ausência de autorização registrada no handoff 08-B.
- **Evidência/limites:** testes da API real/PostgreSQL, concorrência do orçamento, namespaces dos dois alvos e IPv4/IPv6 conforme `docs/LAB_SECURITY.md` e `docs/IMPLEMENTATION_STATUS.md`. Recusas do SSH são observadas sem desabilitar proteções. Não comprova isolamento em Kali/outros hosts, proteção contra escape de container ou produção. SCA/SBOM/gates não são inferidos do startup.
- **Correção de dependências:** a imagem oficial Juice 20.5.0 ainda tinha achados. Adotou-se derivação explícita com Node/Alpine fixados, lock npm revisado, SQLite do fornecedor atualizado e substituição real de componentes sem manutenção; não houve exceção/supressão de scanner. Mantêm-se autenticação SQL, interface e armazenamento reais, com validação HTTP e seis testes dos adaptadores. Exercícios CTF dependentes das bibliotecas inseguras não são preservados. Detalhes em `lab/juice-shop/HARDENING.md`.

## ADR-001 — Separação modular API, persistência, fila e workers

- **Estado:** Proposta, derivada do plano.
- **Contexto:** O plano descreve FastAPI, PostgreSQL, Redis/Celery, frontend React e workers isolados.
- **Proposta:** manter API como autoridade de autorização e workers como executores limitados de tarefas previamente validadas.
- **Alternativas/questões:** necessidade real de Celery, autenticação entre serviços, contrato da fila, retries, idempotência, DLQ e cancelamento não foram decididos.
- **Aceite:** ADR revisado após requisitos de concorrência e modelo de falhas; contrato testável antes de implementar workers.

## ADR-002 — Identificador interno e allowlist de alvos

- **Estado:** implementada e aceita tecnicamente no PROMPT 09, em 2026-12-29, revisão Codex no escopo autorizado. Evidência real na VPS autorizada; Kali permanece pendente.
- **Proposta:** tarefa recebe ID interno de alvo; API e worker revalidam cadastro, estado, protocolo, porta e escopo. Não aceitar URL arbitrária.
- **Questões:** fonte de resolução, DNS pinning, IPv4/IPv6, redirects, política de destino privado/público e mudança de IP precisam de especificação.
- **Aceite:** testes negativos de SSRF, rebinding simulado e redirects proibidos; isolamento real validado na Kali.

## ADR-003 — Sessão administrativa e MFA

- **Estado:** Implementado no PROMPT 05; revisão independente do projeto e integração de implantação pendentes.
- **Decisão técnica desta etapa:** Argon2id parametrizado; cookie opaco aleatório, apenas SHA-256 do valor persistido; expiração absoluta/inativa, rotação e revogação; CSRF sincronizado e validação de Origin em POST; TOTP com AES-GCM e códigos de recuperação derivados de uso único; Redis em runtime implantado para rate limit; RBAC validado no backend.
- **Bootstrap:** comando único `python -m app.cli bootstrap-admin`, senha lida por prompt oculto; TOTP inicial e códigos de recuperação são exibidos uma vez. Sem usuário ou senha padrão.
- **Limitações/decisões abertas:** rotação/backup da chave, política de retenção de sessões/auditoria, integração de entrega de e-mail, parâmetros de rate limit por risco e teste real em PostgreSQL/Redis/TLS.

## ADR-014 — Recuperação e bootstrap IAM

- **Estado:** Implementado no PROMPT 05; alternativa operacional não validada em staging.
- **Decisão técnica desta etapa:** tokens de recuperação aleatórios são persistidos como digest, de uso único e expirados; o token é enviado no fragmento da URL de recuperação para evitar inclusão em logs HTTP. Entrega SMTP requer STARTTLS e segredo runtime quando configurado. As respostas da requisição de recuperação são genéricas.
- **Proposta de operação:** usar URL pública HTTPS, conta SMTP dedicada e canal de custódia separado para o TOTP e códigos emitidos no bootstrap. A organização ainda precisa aprovar entrega, retenção e procedimento de perda/rotação da chave.

## ADR-004 — Proteção e gestão de chaves

- **Estado:** Pendente de decisão.
- **Contexto:** O plano propõe AES-256-GCM e envelope encryption, mas não escolhe KMS/secret store.
- **Proposta:** chave mestra fora do banco, frontend, Git, logs e imagens; interface KeyProvider antes de integração concreta.
- **Questões:** Vault versus serviço disponível, backup/recuperação, rotação, identidade de serviço e operação offline na Kali.
- **Aceite:** provedor e threat model aprovados; plano de rotação/restauração testado.

## ADR-005 — Persistência, retenção e ambientes

- **Estado:** Pendente de decisão.
- **Proposta do plano:** PostgreSQL e separação development/staging/production; persistir apenas dados necessários.
- **Questões:** residência dos dados, períodos de retenção/exclusão, backup, dados de teste e se staging/produção fazem parte do escopo inicial.
- **Aceite:** classificação de dados e `DATA_RETENTION.md` aprovados antes de armazenar evidências sensíveis.

## ADR-006 — Frontend/API e configuração de origem

- **Estado:** implementada nos PROMPTS 06–07; topologia de produção pendente.
- **Contexto:** backend usa cookie HttpOnly e CSRF; o plano indica `/api` e `credentials: same-origin`; Compose e produção ainda não definem um proxy validado.
- **Decisão local:** o cliente usa `/api` same-origin por padrão, `credentials: same-origin`, proxy Vite para desenvolvimento e `VITE_API_BASE_URL` opcional que aceita somente caminho relativo sem segredo. O cliente usa timeout/AbortController e TanStack Query; dados de sessão e CSRF existem apenas no cache em memória. `/auth/me` restaura a identidade; `POST /auth/session/csrf` valida Origin e emite novo CSRF após reload.
- **Ainda pendente:** reverse proxy de produção, TLS, CSP e origens precisam de decisão e teste no ambiente real.

## ADR-015 — Design system e estados de dados ausentes

- **Estado:** Implementação inicial no PROMPT 06; proposta visual sujeita a revisão de produto.
- **Contexto:** os endpoints de environments, targets, campaigns, workers, analysis, findings e reports ainda não existem.
- **Decisão local:** usar React 19, TypeScript, Vite, React Router, TanStack Query, React Hook Form/Zod, Recharts lazy, Lucide e Tailwind CSS, com dependências exatas em `frontend/package-lock.json`. Páginas sem contrato exibem estado vazio e não recebem registros de demonstração.
- **Direção visual proposta:** base escura de baixa distração, acento menta, tipografia de sistema, tabelas compactas e estados acessíveis. Breakpoints atuais são 1050, 760 e 420 pixels.
- **Aceite posterior:** validar fluxo visual com usuários, navegador real, teclado/leitor de tela e todos os endpoints antes de declarar a interface final.

## ADR-016 — Restauração segura do token CSRF no cliente

- **Estado:** adotada localmente no PROMPT 07; requer revisão de segurança contínua.
- **Contexto:** o backend retorna CSRF no login, guarda apenas seu digest e exige header em operações de estado. `/auth/me` restaura a identidade após reload, mas não retorna CSRF; persistir o token no navegador violaria os requisitos.
- **Decisão:** `POST /auth/session/csrf` exige cookie de sessão válido e Origin same-origin ou explicitamente configurada em CORS, troca atomicamente o digest CSRF e responde `Cache-Control: no-store`. O frontend solicita esse token após `/auth/me` e mantém valor apenas no cache TanStack Query em memória. A rotação invalida o token anterior.
- **Limites:** reload simultâneo em múltiplas abas pode invalidar um token CSRF de outra aba; sincronização entre abas não foi implementada. CSP e validação com navegador/proxy de produção permanecem pendentes.

## ADR-017 — Baseline local de containers

- **Estado:** baseline histórica do PROMPT 08, validada no Windows; runtime/cache atuais substituídos pelas ADR-018–020. Kali e decisão sobre worker/lab pendentes.
- **Proposta:** Compose de desenvolvimento com PostgreSQL, Redis, FastAPI e Nginx/frontend; portas de aplicação limitadas a loopback, redes separadas `control_net` e `lab_net` interna, e arquivos de segredo montados em runtime. Imagens usam tags exatas, ainda sem digest.
- **Segredo PostgreSQL:** URL sem senha mais `AUTHLAB_DATABASE_PASSWORD_FILE`, lido no backend e passado a asyncpg por `connect_args`; nunca concatenado à URL nem configurado em variável de ambiente com valor secreto.
- **Pendente:** build/startup/health/persistência passaram no Windows com Docker Desktop; repetir em Kali e outras plataformas suportadas. `backend/app/workers/` ainda não possui entrypoint executável; broker, protocolo, retries, idempotência, cancelamento e capacidades de rede exigem decisão. Nenhum serviço está ligado a `lab_net`, que por isso não é criada pelo Compose; egress não está comprovado.
- **Licença de dependência:** Redis 7.4.x usa licenças RSALv2/SSPL, não OSI-approved. A compatibilidade com a distribuição open source proposta precisa ser decidida; avaliar Valkey ou outra alternativa antes de declarar a stack integralmente open source.
- **Limite:** baseline para desenvolvimento; não representa configuração de produção. Produção requer revisão de TLS, CSP, identidade de serviço, egress, digests, SBOM, rotação/custódia de segredos e hardening específico.

## ADR-018 — Candidatura de Valkey para substituir Redis 7.4 (PROMPT 08-A)

- **Estado:** Aceita tecnicamente em 2026-12-28 para novas instalações de desenvolvimento e integração privada; responsável pela revisão: Codex, no escopo solicitado pelo proprietário. Compatibilidade, startup, limites, health, persistência e falha de cache foram validados no Docker Desktop Windows e na VPS Linux amd64; SCA final sem achados. Não aprova migração de Redis existente, outras arquiteturas ou produção. Containers/volumes Redis locais foram preservados.
- **Motivo:** Redis 7.4.x usa RSALv2 ou SSPLv1, nenhuma OSI-approved, conforme a [fonte oficial Redis](https://redis.io/legal/licenses/). Isso exige avaliação para a distribuição open source pretendida. Redis 8 oferece também AGPLv3; essa opção não altera a licença da série 7.4.
- **Candidata:** `valkey/valkey:8.1.13-alpine3.25`, tag exata publicada na [release oficial 8.1.13](https://valkey.io/download/releases/v8-1-13/). O [COPYING dessa versão](https://github.com/valkey-io/valkey/blob/8.1.13/COPYING) declara BSD-3-Clause, incluindo avisos do código herdado. Preservar copyright, condições e disclaimer na redistribuição; não usar nomes dos titulares como endosso. A licença do projeto AuthLab continua aguardando confirmação do titular; a licença do servidor não cobre automaticamente todos os pacotes da imagem.
- **Multiarch observado:** `docker buildx imagetools inspect` confirmou `linux/amd64`, `linux/arm64`, `linux/arm/v7` e `linux/ppc64le`; digest do índice observado `sha256:082126f460d612af52b7266ca1b20e870a2f03487c680fabd1d6c053f6d2d6b1`. Tag não é imutável. Só `linux/amd64` foi executado nesta etapa, no Engine Linux do Docker Desktop Windows, sem uso de shell WSL.
- **Aplicação:** Compose padrão com tag exata e digest Valkey, mantendo serviço `redis`, URL `redis://redis:6379/0` e cliente Python; executáveis `valkey-server`/`valkey-cli`. O volume novo é `valkey_data`; volumes Redis legados não são referenciados, reutilizados ou removidos. O override de avaliação usa volume próprio. Não houve importação de AOF/RDB Redis 7.4; migração/rollback de instalações antigas exigem plano separado.
- **Evidência local:** build e quatro serviços healthy; `redis.asyncio` 6.4.0, PING, readiness e proxy Nginx; Lua INCR/EXPIRE concorrente com dois clientes (3 permissões em 12 chamadas), negação e expiração do limite; persistência de marcador e contador após `down` sem `-v` e novo `up`; logs confirmaram carga do AOF. Parada real do Valkey produziu readiness 503 e erro no limiter, sem permissão de fallback. Migrations PostgreSQL chegaram ao head `27658bb96bf9` e persistiram. Servidor Valkey executou como UID 999; `tini` permaneceu root no entrypoint herdado.
- **Alternativas:** manter Redis 7.4 preserva a instalação atual, mas deixa a decisão de licença aberta; Valkey oferece BSD-3-Clause com compatibilidade medida para os comandos atuais; Redis 8/AGPLv3 exigiria avaliação específica de obrigações e compatibilidade. Não foi feito downgrade para Redis antigo nem adicionada fila/worker.
- **Aceite atual:** revisão de inventário em `docs/CONTAINER_LICENSES.md`, SCA sem achados nas quatro imagens finais, testes Windows prévios e integração na VPS conforme ADR-019. Bases usam digests e pacotes fixados. **Pendentes fora desse aceite:** Kali/laboratórios, macOS/outras arquiteturas, migração de instalações existentes, redistribuição binária e G4. O AuthLab aguarda confirmação de licença do titular; não declarar a stack integralmente licenciada. `lab_net` continua sem serviço real e sem validação de egress.

## ADR-020 — Runtime mínimo e pacotes fixados

- **Estado:** adotada tecnicamente em 2026-12-28 na integração privada; revisão Codex, sem alegação de auditoria independente.
- **Problema:** SCA continuou associando o helper Go removido à imagem PostgreSQL derivada; Nginx em Alpine 3.24 manteve achados após os patches disponíveis. Não foram usados filtros de severidade ou supressões CVE para aprovar resultados.
- **Decisão:** preservar PostgreSQL 17.12 upstream em estágio de origem, remover `gosu` ali e copiar `/usr/local` para Alpine 3.25.1 limpa, sem carregar as camadas antigas. Runtime completo em `infrastructure/postgres-apk.lock`; processo UID 70. Frontend preserva Nginx 1.30.9 pelo pacote Alpine assinado, com runtime completo em `infrastructure/frontend-apk.lock`. Não misturar repositórios Alpine de séries diferentes.
- **Validação:** PostgreSQL em volume novo como usuário sem root, upgrade/downgrade/upgrade; UI/proxy/401 anônimo e hardening efetivo. Backend/frontend/PostgreSQL/Valkey finais tiveram zero resultados CVE no Scout amd64.
- **Consequências:** revisar atualizações de locks/digests; imagens de checks são ferramentas efêmeras, sem publicação. Proveniência/SBOM de release pertencem ao G4. Zero achados não garante ausência de vulnerabilidades.

## ADR-007 — Versões, lockfiles e cadeia de suprimentos

- **Estado:** Pendente de decisão.
- **Contexto:** plano nomeia stacks e exemplos de tags, sem arquivos de dependência. CI alerta que Actions devem usar SHAs verificados.
- **Questões:** matriz de versões Python/Node, estratégia de atualização, pin de imagens/digests e ferramentas obrigatórias.
- **Aceite:** manifests e lockfiles reproduzíveis; imagens/releases verificáveis; atualizações com responsável e processo.

## ADR-008 — CI, branches e licença

- **Estado:** Pendente de decisão.
- **Contexto:** README não define licença; plano sugere branches e GitHub Actions, mas repo não tem workflows nem política de proteção configurada.
- **Questões:** host CI, branch protection, revisão obrigatória, licença e canal privado de vulnerabilidades.
- **Aceite:** decisões aprovadas antes de publicação ou automação que dependa delas.

## ADR-009 — Licença do código próprio

- **Estado:** aceita pelo titular em 2027-01-02. Na conversa, o proprietário confirmou titularidade/autoridade, autorizou Apache-2.0 para o código próprio e informou o nome público **Vinicius Matos**. A decisão se baseia nessa declaração; não se apresenta como parecer jurídico independente ou auditoria externa de autoria.
- **Decisão:** aplicar o texto canônico Apache License 2.0 em `LICENSE`, aviso em `NOTICE`, README, política de contribuição e metadados dos projetos. Fonte oficial: https://www.apache.org/licenses/LICENSE-2.0.txt ; SHA-256 do texto obtido: `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`.
- **Escopo:** código próprio. Dependências/artefatos derivados mantêm licenças/avisos próprios, incluindo AsyncSSH EPL-2.0 OR GPL-2.0-or-later e pacotes de containers. Não reetiquetar terceiros como Apache nem apagar seus avisos. Inventário em `CONTAINER_LICENSES.md`; redistribuição binária/G4 continua com aceite próprio.
- **Consequências:** a pendência histórica de escolha da licença do código próprio está resolvida. Isso não conclui produção, funcionalidades futuras, auditoria final ou release. Contribuições novas exigem autoridade para sua submissão e preservação de direitos de terceiros.

## ADR-010 — Bootstrap do primeiro administrador

- **Estado:** Proposta; decisão de mecanismo pendente.
- **Requisito:** inicialização única e explícita, sem credenciais padrão ou segredo embutido. Um segredo deve ser fornecido fora do repositório, usado de forma controlada, não registrado em logs e invalidado/removido após bootstrap. A criação deve gerar evento de auditoria.
- **Alternativas a avaliar:** comando CLI executado por operador local versus fluxo administrativo protegido de primeira inicialização. Não escolher até revisar o threat model e a operação Windows/Kali.
- **Aceite:** procedimento testado em ambiente descartável, replay negado, segredo ausente/inválido falha fechado e trilha auditável sem material secreto.

## ADR-011 — Revisão técnica e publicação por etapa

- **Estado:** Aceita pelo proprietário em 2026-12-26; aplicar às etapas futuras.
- **Contexto:** o fluxo anterior pedia aprovação independente, mas o proprietário quer que o estudo seja conduzido por prompts e revisão técnica do Codex.
- **Decisão:** cada prompt concluído recebe revisão técnica documentada pelo Codex, com testes, lint, SAST, SCA, IaC, scanners e revisão manual do diff conforme aplicabilidade. Após G1 aprovado, Codex cria commit assinado e envia ao GitHub diretamente na branch de trabalho linear já autorizada. PR/merge não são etapas obrigatórias. Revisão humana independente não é requisito padrão.
- **Limites:** não chamar revisão de IA de independente nem de garantia de segurança. Não ignorar falhas, expor passphrase, contornar proteções do GitHub ou checks configurados. Se assinatura ou acesso ao remoto não puderem ser usados, manter local e reportar bloqueio. Não publicar direto em `main`/`develop`; manter o histórico das etapas numa branch de trabalho.
- **G3:** verificar após push que o SHA remoto corresponde ao commit revisado e registrar checks aplicáveis; PR só quando o proprietário solicitar. G4 continua exigido para release.
- **PR #1:** foi merged antes desta decisão, sem review GitHub e sem checks. A revisão Codex desta etapa é pós-merge; registrar como exceção de sequência, sem reescrever o histórico.
- **Aceite futuro:** revisão técnica concluída antes do commit, scans/testes aplicáveis registrados, commit assinado, push ao branch autorizado e G0–G4 rastreáveis sem PR/merge obrigatório.

## ADR-012 — Modelo relacional inicial (proposta)

Estado: proposta em implementação, aguardando validação em PostgreSQL descartável. UUID, RBAC por tabelas de junção e ownership por ambiente foram escolhidos para a migration inicial. `role_permissions` é uma tabela adicional necessária ao relacionamento pedido. A autorização inicial exige propriedade do ambiente e permissão correspondente; compartilhamento/tenant não foi decidido. Chaves permanecem fora do banco e apenas versões/referências são registradas. Rever após integração PostgreSQL na Kali.

## ADR-013 — Plataformas de execução da aplicação

Estado: direção aprovada pelo proprietário nesta etapa. A aplicação deverá executar nativamente em Windows e macOS além de Linux, conforme compatibilidade das dependências. WSL não é requisito. Kali é um ambiente de laboratório para serviços Linux isolados e validação end-to-end posterior; não é o único runtime suportado nem pré-requisito para desenvolvimento. A validação desta etapa foi feita em Windows; macOS ainda precisa ser verificado em CI ou máquina correspondente.
