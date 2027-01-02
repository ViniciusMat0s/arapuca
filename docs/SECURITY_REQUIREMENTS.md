# Requisitos de segurança — proposta inicial

Os requisitos abaixo derivam do plano mestre e são critérios futuros. Nenhum está marcado como implementado por este documento. A seção 1.2 e as regras de segurança do plano são limites obrigatórios para todas as fases.

| ID | Requisito verificável | Critério de aceite | Estado |
|---|---|---|---|
| SEC-001 | Identidade administrativa | Rotas protegidas rejeitam acesso anônimo; sessões opacas têm expiração absoluta/inativa, rotação e revogação | Implementado; testes ASGI negativos no PROMPT 05; revisão em PostgreSQL pendente |
| SEC-002 | Autorização no servidor | RBAC e autorização por objeto testados; papel enviado pelo cliente é ignorado | Roles/permissões explícitas e verificações no backend implementadas; ampliar cobertura por endpoint nas fases de domínio |
| SEC-003 | MFA administrativo | TOTP, segredo cifrado, replay negado e códigos de recuperação de uso único | Implementado no PROMPT 05; integração/gestão operacional de chave pendentes |
| SEC-004 | CSRF e cookies | Mutação sem token/origem válida é negada; cookie HttpOnly, SameSite e Secure sob HTTPS | Login/logout e restauração após reload usam cookie same-origin e CSRF em memória; endpoint de reemissão valida Origin e responde no-store; TLS/proxy de produção pendentes |
| SEC-005 | Segredos | Nenhum segredo real em Git, frontend, imagem, URL, log, erro ou artefato; secret scan e revisão | `VITE_API_BASE_URL` é somente caminho same-origin não secreto; nenhum segredo client-side ou sessão em Web Storage; Gitleaks staged/histórico será evidência do gate |
| SEC-006 | Alvos permitidos | Tarefas só resolvem identificadores cadastrados e ativos; URL arbitrária é rejeitada | Planejado |
| SEC-007 | SSRF e redirects | Validar IP/porta/IPv4/IPv6/DNS e cada destino efetivo; redirects desabilitados por padrão; testes de bloqueio | Planejado |
| SEC-008 | Isolamento de worker/lab | Worker sem root, socket Docker ou egress irrestrito; teste de rede prova bloqueio externo | Planejado |
| SEC-009 | Limites de execução | Timeout, concorrência, bytes, CPU, memória, tarefas/eventos e cancelamento definidos e testados no servidor | Planejado |
| SEC-010 | Criptografia | Senhas Argon2id; segredo TOTP protegido com AES-GCM e chave runtime; nonce aleatório; tokens opacos armazenados derivados | Senha e TOTP implementados no PROMPT 05; KMS/Vault, rotação e recuperação da chave pendentes |
| SEC-011 | Logs e evidências | Senhas, tokens, cookies completos, chaves e payloads sensíveis são redigidos antes de persistência; teste de captura | URLs de configuração protegidas com `SecretStr`; serialização, erro e log de settings testados; redação geral de eventos/auditoria futura |
| SEC-012 | Auditoria | Ações de login, logout, MFA, recuperação e privilégio registram ator/ação/recurso/resultado | Implementado para fluxos IAM; retenção, correlação e controle de leitura permanecem pendentes |
| SEC-013 | Integridade/supply chain | Dependências com lockfile, imagens sem `latest`, digest em release e scans documentados | Planejado |
| SEC-014 | Falha segura | Falha de validação/autorização/dependência crítica não libera ação; erros ao cliente não expõem stack trace | Planejado |
| SEC-015 | Dados e retenção | Classificação, retenção, exclusão, backup e restauração aprovados antes de persistir dados sensíveis | Pendente de decisão |
| SEC-016 | TLS e origens | TLS adequado na implantação; CORS estrito somente se necessário à topologia; sem portas internas públicas | Vite dev proxy same-origin configurado; TLS/CSP/reverse proxy de produção ainda pendentes |
| SEC-017 | Segurança do escopo | Sem proxies de terceiros, evasão de rate limit, bypass/solução automática de CAPTCHA, mascaramento de origem, brute force, credential stuffing, password spraying ou alvos arbitrários | Obrigatório por projeto; não implementado |
| SEC-018 | Plataforma de execução | Aplicação Python roda nativamente em Windows, macOS e Linux; desenvolvimento Windows sem WSL; serviços Linux e integração isolada na VM Kali designada | Implementado com validação Windows nesta etapa; macOS e Linux ainda não executados |
| SEC-019 | Qualidade de segurança | Testes negativos, análise estática, dependências, segredos e infraestrutura executados quando aplicáveis; falhas e limitações relatadas | PROMPTS 06–07: testes React/axe, typecheck/lint/build/npm audit e testes backend de sessão/CSRF; browser e plataformas adicionais pendentes |
| SEC-020 | Exposição pública | Tratar código, APIs, arquitetura e exemplos como públicos; não depender de obscuridade; permissões mínimas para automação e nenhuma credencial privilegiada em contribuições não confiáveis | Obrigatório por projeto; controles ainda não implementados |
| SEC-021 | Bootstrap administrativo | Bootstrap único e auditável, sem conta/senha padrão; senha digitada fora do código e bootstrap bloqueado após uso | CLI `python -m app.cli bootstrap-admin`, MFA inicial e códigos exibidos uma vez implementados; procedimento de custódia operacional pendente |
| SEC-022 | Licenciamento | Aplicar Apache-2.0 ao código próprio autorizado pelo titular e preservar licenças/avisos de terceiros | Vinicius Matos confirmou autoridade e escolha em 2027-01-02; LICENSE/NOTICE e metadados atualizados; redistribuição binária/G4 possui aceite separado |
| SEC-023 | Revisão de etapa assistida por IA | Cada prompt/PR deve ter revisão técnica Codex registrada com diff, ferramentas aplicáveis, resultados, N/A e risco residual; não descrever como revisão independente nem como garantia | Processo adotado pelo proprietário; revisão Codex obrigatória |
| SEC-024 | Publicação linear por prompt | Após G1 aprovado, criar commit assinado e enviar para a branch de trabalho autorizada; verificar SHA remoto. PR/merge não são exigidos. Não enviar diretamente a `main`/`develop` nem contornar proteções. Falha de assinatura, verificação ou acesso bloqueia publicação | Política adotada pelo proprietário; push automatizado condicionado a G1/G2 |
| SEC-025 | Configuração e fontes de segredos | Ambientes tipados e isolados; staging/lab/produção exigem DB e Redis; segredos somente por ambiente/runtime env ou diretório montado; URLs não são expostas em repr, erros ou logs; nenhuma fonte client-side secreta | `VITE_API_BASE_URL` aceita somente caminho same-origin não secreto; integração Vault e implantação ainda não implementadas |
| SEC-026 | Segurança da interface | Conteúdo externo não é injetado como HTML; mensagens de erro não incluem detalhes internos; filtros e papéis não são autoridade | Sem `dangerouslySetInnerHTML`; API errors são genéricos; autorização permanece no backend; CSP de produção pendente |

## Regras de aplicação

- O backend é a fronteira de confiança. Frontend pode validar para UX, mas backend repete validações e decide autorização.
- Escopo não confirmado ou falha de controle crítico deve interromper a operação.
- Nunca criar fallback com credenciais, chaves ou permissões padrão.
- Não registrar nem exportar material secreto recuperável.
- Testes dinâmicos atingem exclusivamente serviços sintéticos locais/de laboratório formalmente autorizados.
- Um scan sem achados não prova ausência de vulnerabilidades; cobertura precisa de evidência funcional e limites explícitos.

## Pendências para fechar os critérios

Formalizar política de retenção; definir integração de Vault/KeyProvider e rotação; aprovar topologia Windows↔Kali e egress; selecionar autenticação de serviços; definir severidade e processo de exceções. Registrar decisões em `ADR.md` antes de adotar valores específicos.

## Persistence additions (PROMPT 04)

- Persist synthetic credentials and simulated session tokens only as one-way hashes; do not store plaintext credentials, token values, or key bytes.
- Resolve object authorization in backend services. Repository list methods require an explicit authorization predicate; frontend filters are not a security boundary.
- Keep audit metadata bounded and sanitized. Evidence content is external to relational rows and addressed by opaque storage reference plus digest.
- Apply schema migrations explicitly. Review destructive downgrade SQL and use disposable databases for rollback validation.
