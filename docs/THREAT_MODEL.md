# Modelo de ameaças — inicial

**Estado:** análise preliminar/proposta. Requer revisão quando componentes, topologia e fluxos reais forem implementados. Não é certificação nem análise exaustiva.

## Modelo de exposição pública

Repositório, código, arquitetura, APIs, exemplos e configurações devem ser considerados públicos. A segurança não pode depender de nomes ocultos, endpoints secretos ou da ausência de documentação. Commits, issues, PRs, fixtures, relatórios e dependências podem conter conteúdo malicioso ou instruções não confiáveis; devem ser revisados como entrada. Segredos, dados reais, incidentes privados, dumps e chaves de assinatura não pertencem ao repositório nem a artefatos públicos. Workflows de contribuição precisam de permissões mínimas e não podem expor credenciais privilegiadas a código externo.

A proposta de licença Apache-2.0 ainda depende de confirmação do titular dos direitos. Até essa confirmação, não há licença concedida e não se deve adicionar `LICENSE` como se a autorização estivesse aprovada.

## Escopo e limites de uso

O Distributed AuthLab é planejado para pesquisa defensiva de autenticação exclusivamente em laboratório próprio, sintético ou formalmente autorizado. Aplicam-se as proibições da seção 1.2 do plano: nada de distribuição de tentativas por proxies/IPs de terceiros, evasão de rate limit, resolução/bypass automatizado de CAPTCHA, mascaramento de origem ou contorno de controles. Workers paralelizam somente auditoria benigna e processamento de evidências dentro de escopo isolado.

O backend Python foi projetado para execução nativa em Windows, macOS e Linux. O desenvolvimento atual usa Windows nativo sem WSL; serviços Linux e integração real de laboratório serão executados na VM Kali. A aplicação multiplataforma não depende de Kali para desenvolvimento. A conexão Windows↔Kali continua uma fronteira operacional a definir.

## Ativos

- Sessões administrativas, credenciais e fatores MFA.
- Tokens de recuperação de senha e códigos de recuperação MFA; somente hashes/derivados ficam no banco, exceto o segredo TOTP cifrado com AEAD.
- Segredos de serviços e chaves de cifragem.
- Configuração e inventário de ambientes/alvos allowlisted.
- Campanhas, eventos, evidências, findings e relatórios.
- Integridade de tarefas, estado de execução e trilhas de auditoria.
- Disponibilidade e isolamento da VM Kali e dos serviços de laboratório.
- Dependências, imagens, lockfiles e artefatos de build.

## Fronteiras de confiança propostas

1. Navegador/operador → API (entrada não confiável).
2. API → PostgreSQL/Redis (credenciais e rede de serviço).
3. Redis/controle → worker (mensagens podem estar atrasadas, duplicadas ou adulteradas se não autenticadas).
4. Worker → alvo de laboratório (destino controlado e permitido; risco de SSRF/rebinding/redirect).
5. Windows de desenvolvimento → VM Kali (rede e credenciais ainda por definir).
6. Serviços internos → logs, backups e relatórios (dados podem vazar via observabilidade/exportação).
7. Build/dependências → artefatos executáveis (risco de supply chain).

## Atores e eventos adversos

O navegador e o DOM são não confiáveis. Entrada de formulários, respostas da API, parâmetros e conteúdo futuro de relatórios são dados. O cliente React usa escape JSX padrão e não usa `dangerouslySetInnerHTML`; HTML de relatório ainda exige desenho de sanitização próprio. Cookies de sessão permanecem HttpOnly e CSRF existe somente no cache em memória e no header da requisição. Após reload, o token é rotacionado por endpoint POST que exige Origin same-origin ou origem explicitamente configurada e cookie de sessão. Uma proteção de rota no cliente controla apresentação, não autoriza requisições. Um XSS bem-sucedido ainda pode agir como o operador mesmo sem ler o cookie; múltiplas abas podem invalidar CSRF por rotação concorrente.

| Ameaça | Consequência | Controles propostos / evidência futura |
|---|---|---|
| Usuário sem privilégio ou sessão roubada | Acesso a campanha, alvo ou relatório alheio | Sessão segura, MFA administrativo, RBAC por objeto, CSRF e testes negativos |
| XSS ou dependência frontend comprometida | Leitura/uso de CSRF em memória ou ação em sessão do operador | JSX escaping padrão, sem `dangerouslySetInnerHTML`, dependências lockadas/auditadas, CSP de implantação pendente; XSS pode agir como usuário mesmo sem ler o cookie HttpOnly |
| Roubo/replay de sessão ou abuso de recuperação | Sequestro de conta ou persistência após troca de senha | Cookie HttpOnly/SameSite, derivado SHA-256 persistido, expiração absoluta/inativa, revogação, rotação, rate limit e tokens de uso único; rever em implantação TLS/DB real |
| Compromisso de fator MFA ou chave de cifragem | Acesso administrativo ou exposição de segredo TOTP | TOTP obrigatório no bootstrap do administrador; AES-GCM sob chave runtime externa; códigos de recuperação armazenados como digest; rotação de chave ainda pendente |
| Cliente manipula `role`, autorização, target ou limites | Elevação de privilégio ou acesso fora do escopo | Recalcular tudo no backend; IDs internos allowlisted; nunca confiar em flags do cliente |
| URL/hostname malicioso, DNS rebinding ou redirect | SSRF, acesso à rede/metadata ou alvo externo | Sem URL arbitrária; resolução controlada; validar IP/porta e cada salto; egress restrito; testes em lab |
| Worker/operador comprometido | Acesso lateral, execução sem limite ou fuga do lab | Menor privilégio, isolamento, limites, sem Docker socket, egress deny-by-default |
| Tarefa repetida, fora de ordem ou cancelada tarde | Ações duplicadas/estado inconsistente | Idempotência, transições válidas, timeout, cancelamento e testes concorrentes |
| Segredo em Git, imagem, log ou relatório | Comprometimento de ambiente e dados | Ignore/secret scanning, secret store, redação central e testes de vazamento |
| Falha/compromisso de dependência/imagem | Execução de código malicioso | Lockfiles, revisão, scanner, proveniência e imagem por digest na release |
| Código gerado ou revisão assistida por IA perde um defeito | Bug ou vulnerabilidade chega ao merge mesmo com texto de revisão convincente | Diff review pelo Codex, scans e testes aplicáveis; classificar indisponibilidade/N/A e manter risco residual explícito; não tratar revisão IA como prova |
| Sobrecarga/entrada ou resposta grande | DoS e esgotamento de memória/CPU | Limites de bytes, requests, concorrência, tempo e recursos |
| Adulteração de evidência ou log | Decisão/report enganoso e perda de rastreabilidade | Controle de acesso, integridade, backups e retenção; hash chain só adicional |
| Isolamento Kali incompleto | Acesso externo ou exposição de lab vulnerável | Topologia e regras de rede explícitas, teste de egress e portas; não presumir isolamento pelo nome da rede |

## Abuso e requisitos de contenção

- Operações de autenticação devem ser cenários sintéticos predefinidos, com volume, taxa e tempo limitados; nenhum mecanismo de tentativa automatizada de credenciais contra sistemas reais.
- `target_identifier` é configuração interna, não URL fornecida pelo usuário. Worker revalida tarefa e destino.
- Falha de autorização, resolução, estado do lab ou política de rede encerra a tarefa sem fallback permissivo.
- Não seguir redirects por padrão; não aceitar mudança de destino sem nova validação.
- Evidências armazenam o mínimo necessário, sem senhas, tokens ou cookies completos.
- Operações administrativas e mudanças de escopo geram auditoria protegida.

## Riscos residuais e perguntas

- Não se conhece topologia, sistema operacional/configuração da Kali, acesso remoto, firewall ou rota Windows↔Kali.
- IAM administrativo inicial está implementado e tem testes ASGI negativos em SQLite; compatibilidade PostgreSQL, execução macOS/Linux, integração SMTP real, Redis real e deployment TLS ainda não foram verificados.
- Provedor de chave, retenção/descarte, backup, operador de confiança e resposta a incidente estão pendentes.
- O modelo deve ser atualizado com diagramas de implantação, dados reais de fluxo e análise STRIDE/abuse cases antes de motores e workers.
- A revisão de direitos autorais/autoria e a política de contribuição pública ainda não foram concluídas.
