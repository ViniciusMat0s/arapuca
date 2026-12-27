# Arquitetura — proposta inicial

**Estado:** proposta baseada no plano mestre; nenhuma arquitetura de runtime foi implementada ou aprovada.
**Uso:** laboratório próprio, dados sintéticos ou ambiente formalmente autorizado, conforme seção 1.2 do plano.

## Premissas

- Desenvolvimento de ferramentas e interface no Windows nativo, sem WSL.
- Serviços Linux e integração real executados na VM Kali; conectividade e mecanismo de implantação nessa VM ainda precisam ser definidos.
- Backend é a fronteira de confiança. Dados do navegador nunca concedem permissão, autorizam alvo ou ampliam limites.
- Só são elegíveis alvos internos previamente cadastrados e autorizados. Não aceitar URL arbitrária de campanha.
- Workers executam tarefas benignas e limitadas dentro do lab; não têm acesso irrestrito à Internet nem ao Docker socket.

## Contexto lógico proposto

```mermaid
flowchart LR
  Operator[Operador] --> UI[Frontend React/TypeScript]
  UI --> API[API FastAPI / fronteira de confiança]
  API --> IAM[Autenticação e autorização]
  API --> DB[(PostgreSQL)]
  API --> Queue[Redis / fila]
  Queue --> Worker[Workers isolados]
  Worker --> Engines[Motores defensivos]
  Engines --> Lab[Alvos sintéticos autorizados]
  Worker --> Events[Eventos sanitizados]
  Events --> Analysis[Análise e classificação]
  Analysis --> Reports[Relatórios autorizados]
  API --> Audit[Auditoria administrativa]
```

Este diagrama é intenção de desenho, não evidência de componentes existentes. O plano não especifica ainda limites completos de confiança, protocolos da fila, autenticação entre serviços, HA ou topologia concreta na Kali.

## Responsabilidades propostas

| Componente | Responsabilidade e limite |
|---|---|
| Frontend | UX, formulários e visualização; nunca autoridade de segurança nem armazenamento de segredos |
| API | Validar sessão, permissão, campanha, alvo cadastrado e limites; falhar fechado quando validação crítica não estiver disponível |
| IAM/RBAC | Identidade, sessões opacas, MFA administrativo e autorização por endpoint e objeto; detalhes dependem de ADRs |
| PostgreSQL | Persistência relacional proposta; sem senha/token em claro; migrations revisadas |
| Redis/fila | Transporte de tarefas assíncronas proposto; proteção e semântica de entrega/retry pendentes |
| Workers | Consumir tarefas autorizadas, aplicar limites e emitir resultados sanitizados; sem privilégios excessivos |
| Motores | Adaptadores para observação defensiva de sistemas de laboratório cadastrados; sem brute force, evasão ou bypass vedados no plano |
| Análise/relatórios | Correlacionar evidências sintéticas, explicar confiança/limitações e aplicar controle de acesso |
| VM Kali | Ambiente designado para serviços Linux e integração real conforme instrução do usuário; bootstrap, hardening e rede ainda pendentes |

## Fluxo de campanha proposto

1. Operador autenticado solicita operação com identificador interno de ambiente/alvo.
2. API verifica permissões, estado do ambiente, protocolo/porta allowlisted, vínculo da campanha e limites do servidor.
3. API registra a transição/auditoria antes de enfileirar tarefa idempotente.
4. Worker revalida escopo recebido, executa cenário predefinido com timeout e limites, e não segue redirects não autorizados.
5. Evidências são minimizadas e redigidas; resultados retornam com IDs de correlação e estado explícito, inclusive inconclusivo.
6. Cancelamento e falha são estados auditáveis; relatórios só são disponibilizados a usuários autorizados.

As etapas acima são propostas; sem API/código não há fluxo implementado.

## Limites e interfaces a definir

- Same-origin/reverse proxy e origem do frontend; CORS só será necessário se a topologia aprovada o exigir.
- Identidade de serviço e autenticação API↔worker/Redis.
- Entrega pelo menos uma vez, idempotência, retries, ordenação, DLQ e cancelamento.
- Resolvedor de `target_identifier`, DNS pinning/revalidação e política de IPv4/IPv6.
- Topologia concreta na Kali para manter `lab_net` sem rota externa e permitir apenas o controle necessário.
- Modelo de dados, retenção, proteção de backups e estratégia de chave externa.

## Observabilidade e segurança

Auditar alterações administrativas, IAM, ambientes, campanhas, execuções e exportações com IDs de correlação. Redigir senha, token, cookie completo, chave e payload sensível antes de persistir/logar. Limites de tamanho, tempo, concorrência e recursos devem ser impostos no backend e no ambiente de execução. Não tratar diagrama, scan ou pipeline como prova de segurança absoluta.

## Frontend (PROMPT 06)

The React/TypeScript application now has public and authenticated layouts, route-level presentation guards, a same-origin `/api` Vite development proxy, login/logout against the existing backend endpoints, and shared empty-state components for resources whose APIs do not yet exist. The backend remains the authorization boundary; frontend route guards are not an access-control mechanism. The CSRF value returned at login exists only in application memory. Session restoration after browser reload and broader query/cache integration are deferred to PROMPT 07. Production reverse-proxy, TLS, CSP, and API-origin behavior remain deployment decisions, not inferred from the development proxy.

## Riscos abertos

O exemplo Compose do plano não constitui implantação funcional: faltam artefatos referenciados, configuração segura de credenciais e roteamento, e não há evidência de isolamento. Este documento não aprova Compose em Windows; execução Linux real deverá ocorrer na Kali depois de hardening e validação.
