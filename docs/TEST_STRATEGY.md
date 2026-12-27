# Estratégia de testes — inicial

**Estado:** estratégia proposta. O repositório ainda não contém aplicação, dependências, testes ou serviços. Nenhuma cobertura está alegada.

## Princípios

- Cada critério de segurança precisa de um teste ou evidência manual identificável.
- Usar somente dados sintéticos e alvos de laboratório próprios/autorizados.
- Testes de unidade não substituem integração real; mocks não comprovam isolamento de rede, comportamento de serviços ou compatibilidade da VM Kali.
- Limites de autorização, destino, taxa e volume são testados negativamente e aplicados no backend/worker.
- Não considerar etapa concluída com teste relevante não executado; registrar motivo ambiental e risco.

## Camadas e critérios

| Camada | Alvo | Exemplos de aceite |
|---|---|---|
| Unitária | Validadores, serviços, estados, redatores, analisadores | Casos válidos e inválidos; estados e limites; nenhuma informação sensível permanece em saída |
| Integração | API, PostgreSQL, Redis, worker e secret provider | Dependências reais em ambiente descartável; timeout, falha, transação, retry e cancelamento observáveis |
| Contrato | API↔frontend, API↔fila, worker↔eventos | Payload versionado; compatibilidade; mensagem inválida rejeitada; idempotência verificada |
| Segurança | IAM, SSRF, isolamento, criptografia e logs | Não autenticado/sem permissão/IDOR negados; destino proibido bloqueado; ciphertext adulterado rejeitado; segredo redigido |
| End-to-end | Fluxos de campanha em lab | Ambiente sintético, campanha autorizada, execução limitada, cancelamento, resultado e relatório com trilha auditável |
| Plataforma | Kali e rede | Compose/serviços sobem na Kali; egress proibido falha; somente portas previstas acessíveis a partir do Windows |

## IAM administrativo (PROMPT 05)

- Testes ASGI devem provar login genérico, ausência de sessão, expiração absoluta/inativa, revogação, rotação de sessão, CSRF e Origin obrigatórios.
- Cobrir TOTP inválido/replay, códigos de recuperação de uso único, segredo TOTP cifrado, recuperação de senha genérica/de uso único, rate limit, MFA obrigatório para administrador, RBAC, IDOR e elevação de privilégio.
- Unitários com SQLite/relógio e SMTP/Redis controlados verificam caminhos de falha; eles não comprovam concorrência de PostgreSQL, entrega de e-mail, persistência Redis nem configuração TLS real.
- Depois de implementar o frontend e deployment, verificar cookie same-origin, proxy HTTPS e operação nos três sistemas. O teste atual ocorreu em Windows nativo; macOS/Linux permanecem pendentes.
| Supply chain | Dependências/imagens/config | Lockfile reproduzível; scan de dependências, segredos, containers e IaC; exceções com validade e responsável |

## Casos obrigatórios derivados do plano

- Autenticação ausente, expirada ou revogada; papel insuficiente; acesso horizontal/vertical e elevação de privilégio.
- CSRF ausente/inválido; cookie e expiração; MFA/código de recuperação inválidos/reutilizados.
- Alvo desconhecido/desativado, porta/protocolo não permitidos, URL arbitrária, IPv4/IPv6, DNS rebinding simulado e redirect a destino bloqueado.
- Timeout, resposta grande, payload grande, concorrência, indisponibilidade de banco/Redis, retry, idempotência e cancelamento.
- Integridade AEAD: chave/AAD/nonce/ciphertext incorretos e rotação/versionamento; sem segredos nos erros/logs.
- XSS/HTML e injeção de fórmula CSV nas exportações; autorização de download; dados de relatório sanitizados.
- Falha de rede worker→alvo externo e tentativa de acesso fora da allowlist na VM Kali.

## Ferramentas previstas, não instaladas

O plano cita pytest, pytest-cov, Ruff, mypy, Bandit, pip-audit, Semgrep, Gitleaks, Trivy, OWASP ZAP, Checkov e ferramentas frontend. Aplicabilidade e instalação devem ser decididas por fase; não há atualmente manifests ou código para executá-las. `uv`, Docker, pytest, Ruff, Gitleaks e Trivy não foram encontrados no PATH desta sessão.

## Metas e evidência

O plano propõe cobertura inicial de 80% geral e 90% nos módulos críticos de autorização, criptografia e validação de alvos. Essas metas só passam a ser mensuráveis quando houver código e testes; não substituem assertions de propriedades de segurança. Guardar comando, versão de ferramenta, resultado e limitações no CI/relatório da fase.

## Execução por plataforma

- **Windows nativo:** verificações de documentação, Git e ferramentas realmente instaladas; não usar WSL.
- **VM Kali:** serviços Linux, Compose, containers, integração real, testes de rede e isolamento. O procedimento de acesso e execução ainda depende de decisão operacional.
- Não iniciar infraestrutura ou aplicar migrations em dados persistentes sem ambiente descartável identificado.
