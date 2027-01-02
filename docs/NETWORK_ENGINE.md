# Motor de auditoria de rede — PROMPT 11

Seção 16 do plano v1.0. SSH é o único adaptador implementado. FTP/RDP têm requisitos
abaixo, sem conectores vazios. Não há worker, fila ou avanço ao orquestrador.

## Contrato e autorização

`NetworkAuditAdapter` é uma ABC assíncrona com retornos explícitos:

| Método | Retorno | Efeito |
|---|---|---|
| validate_environment | EnvironmentValidation | Preflight local; não autentica nem comprova alcance remoto |
| inspect_configuration | ConfigurationInspection | Uma conexão, uma chave e um comando predefinido |
| collect_security_events | SecurityEventBatch | Uma conexão e contadores sanitizados de janela limitada |
| close | None | Idempotente, impede novos trabalhos e fecha recursos |

Falhas usam `NetworkAuditError` e códigos estáveis: scope_denied, budget_denied,
secret_unavailable, host_key_mismatch, authentication_failed, timeout, response_limit,
invalid_evidence, connection_failed, adapter_closed e adapter_busy. Cancelamento do
chamador propaga `CancelledError`, com cleanup. Erros não contêm destino, saída remota
ou credenciais. Uma falha de autenticação invalida aquela instância; não há retry.

O adaptador recebe somente escopo por UUID, `NetworkAccess` e `LabSecretStore` injetados;
não importa SQLAlchemy, banco, fila, worker ou orquestrador. A capability de acesso é
construída pelo backend confiável, nunca por JSON do usuário. `create_adapter` contém
allowlist explícita de implementações; não carrega módulos/entry points fornecidos por
requisições. Um plugin futuro exige código revisto, registro explícito e seus testes/gates.

POST `/api/lab/network/audit` recebe environment_id, target_id, campaign_id e operation
(validate/configuration/events), com sessão centralizada e CSRF/Origin. Não aceita
URL, host, porta, protocolo, username, senha, chave, comando ou referência de segredo.
O backend exige ownership/RBAC `campaigns:run`, usuário/ambiente/alvo ativos, associação,
campanha queued/running previamente aprovada e correspondência exata do perfil.
`network_enabled` vem false, assim como a política geral, e cada perfil SSH de inspeção
precisa de `ssh_secret_id` previamente provisionado. O alvo banner-only da fase 09
permanece inalterado e não ganha autorização de inspeção automaticamente.

Reservas atômicas PostgreSQL usam relógio do banco e limite global da campanha,
compartilhado com Web/probes. Ambiente tem contadores próprios de rede: no máximo 100
conexões e intervalo mínimo de um segundo (aumentável até cinco). Falhas gastam quota;
novo objeto/cliente não repõe contadores. Nenhuma API de reposição de orçamento foi
criada. Preflight sem conexão não consome quota nem persiste eventos ilimitados.

## Transporte e segredos

Cada operação revalida autorização antes da conexão, antes do comando e depois da
resposta. Nenhuma transação de banco permanece aberta durante I/O. A política da fase
09 valida RFC1918/ULA, IPv4/IPv6, porta e conjunto DNS exato; proíbe público, loopback,
link-local, metadata e redes não aprovadas. Socket conecta ao IP numérico e confere
IP/porta do peer antes do handshake e após autenticar. Sem fallback a outro IP/origem.

O prazo externo é cinco segundos, incluindo autorização/secret store; conexão e comando
também têm timeout explícito de 0,1–5 segundos. stdout+stderr compartilham teto de
64–16.384 bytes e janela SSH limitada. stderr, exit não zero, JSON inválido ou campos
extras tornam a evidência inválida, sem retornar mensagens remotas. Close gracioso tem
0,25 segundo e aborta a conexão se exceder; sockets e tarefas de leitura são encerrados.

`MountedLabSecretStore` lê um bundle limitado a 16 KiB, por ID fechado, de diretório
absoluto montado read-only. Rejeita symlinks, tipos especiais, traversal, campos extras,
arquivos grandes e permissões de grupo/outros no POSIX. Bundle contém somente private_key
e host_public_key; valores ficam em SecretStr/objeto sem repr de dados. Username fixo:
synthetic-auditor. No Windows, proteger o diretório com ACL exclusiva do operador antes
de utilizá-lo; bits POSIX não comprovam ACL Windows. Não existe integração Vault/KMS
nesta fase, mas a interface permite implementá-la depois, com requisitos próprios.

Chaves Ed25519 são novas por instalação e exclusivas deste laboratório. Host key é
provisionada por canal local confiável no mesmo momento que seu pin público; **não**
é descoberta pela conexão a auditar. Falta/mismatch falha fechado, sem TOFU, accept-new,
known_hosts=None ou relaxamento de algoritmos. Cliente oferece uma única chave; não
carrega .ssh/config, agente SSH, credenciais do operador ou chaves de assinatura Git.
Password, keyboard-interactive, host-based e GSS auth são desativados; autenticação
trivial sem chave também é recusada. Não há senha, enumeração de contas, credenciais
alternativas, brute force, spraying, stuffing, bypass ou repetição após falha.

## OpenSSH sintético e evidências

Projeto dedicado `authlab-network-11`, separado das fases 09/10 e da aplicação do operador.
OpenSSH 10.6_p2-r0 e APKs do lock em Alpine por digest, não root, read-only, capabilities
ALL removidas, no-new-privileges, limites CPU/RAM/PIDs/tmpfs e sem portas publicadas.
Rede audit_net interna dual stack, gateway isolated, sem DNS externo; PostgreSQL fica
somente na rede de controle interna. Não se mudam firewall/DNS/Docker globais.

A conta sintética tem hash impossível `*`, não senha vazia/conhecida, e AuthenticationMethods
publickey. Authorized key tem restrict; servidor força authlab-snapshot. Sem PTY, shell
livre, SFTP, forwarding, túnel, agent forwarding ou user RC/env. MaxAuthTries=1,
MaxSessions=1 e MaxStartups restrito. As chaves vêm de mounts, não do build da imagem.

Só existem dois comandos exatos: `authlab-inspect-v1 configuration` e
`authlab-inspect-v1 events`. O primeiro analisa `sshd -T` para a conta sintética e retorna
nove valores booleanos/inteiros permitidos. Não substitui auditoria de Match por rede,
contas reais, arquivos de autorização ou todo o host. Configuração fraca é registrada
como controle não observado; o motor não reconfigura nem tenta contornar o servidor.
O contexto de conexão completo vem de SSH_CONNECTION fornecido pelo daemon e validado
como endereços/portas, sem eval ou saída desses valores. O hostname de contexto é o
identificador sintético fixo; este cenário não contém Match Host e não audita rDNS.
A conta usa /var/empty existente e read-only, sem home gravável ou arquivos do operador.

O segundo conta aceites/recusas publickey e abertura/fechamento de sessões nos últimos
65.536 bytes do log efêmero do serviço. Linhas/usuários/IPs/fingerprints/comandos e
payloads brutos nunca saem nesse retorno. Contagens podem se repetir entre coletas,
ter linhas parciais, perder eventos em rotação/truncamento e incluir a própria coleta.
Não são um SIEM nem um cursor incremental. Log fonte fica privado no tmpfs limitado
de 16 MiB; a quota pequena do laboratório limita atividade. Retenção/rotação de produção
não foi implementada nem presumida.

Persistência em TestEvent contém somente modelos fechados, contexto UUID/correlação,
UTC, controles/contadores e limitações estáticas. `worker_id=null`. Falhas reservadas
geram auditoria com código, sem material secreto. Logs estruturados usam IDs/operação/
resultado; logs brutos de transporte AsyncSSH não propagam ao logger da aplicação,
mesmo com DEBUG. Não se persiste corpo de erro, config completo, chave ou log remoto.

## Protocolos futuros: requisitos antes de implementar

| Protocolo | Requisitos e ameaças | Critérios mínimos de aceite |
|---|---|---|
| FTP/FTPS | Somente alvo e conta sintética aprovados, preferência por FTPS com certificado/pin provisionado; FTP claro deve ser cenário isolado explicitamente autorizado. Riscos: senha em claro, downgrade TLS, FXP/FTP bounce, destinos PORT/PASV arbitrários e egress pela conexão de dados. Nenhuma transferência, navegação ou comando livre por padrão. | ADR/licenças/versão fixada aprovados; controle e canal de dados presos ao mesmo alvo/IP/porta allowlisted; TLS inválido/downgrade recusados antes de credenciais; sem FXP/anon fallback; orçamento e byte caps nos dois canais; servidor real isolado, testes negativos de redirect de canal/PASV, timeout, auth falha única, sanitização e fechamento. |
| RDP | Somente laboratório sintético registrado, conta mínima e credencial no store; TLS/certificado validado antes de autenticar, NLA/CredSSP com biblioteca mantida. Riscos: downgrade, credential delegation, MITM, canais virtuais, clipboard/drives/printers e gravação de tela/PII. Sem desktop interativo ou enumeração de contas nesta fase futura inicial. | ADR/modelo de ameaça e transporte/certificados revisados; autenticação única sem fallback/retry; canais e redirecionamentos desativados; nenhuma delegação/captura de dados reais; limits/cleanup e testes reais de certificado inválido, NLA/timeout/auth negada, escopo e egress. Nenhum downgrade para passar testes. |

Não há módulos adaptadores FTP/RDP executáveis nem seleção desses protocolos por API.

## Testes e limites do aceite

`python -m pytest -q`, Ruff, mypy e Bandit no backend. Testes Windows/Linux usam servidor
SSH real AsyncSSH na própria interface privada, chaves efêmeras e somente a conta fixa;
não modificam serviço SSH do host. Incluem falha de chave esperada sem retry, host pin
incorreto antes de auth, configuração malformada/fraca, stdout/stderr grande, timeout,
cancelamento, contrato/escopo e API até SSH real controlado.

Três testes opt-in `AUTHLAB_NETWORK_OPENSSH_TEST=1` exigem a instalação privada real:
ambiente test, banco exclusivo authlab_network_test, policy e secrets montados. Usam
schemas UUID efêmeros e o OpenSSH efetivo, com chave negada uma vez e quotas PostgreSQL
sob concorrência. Sem instalação são SKIP explícitos. Migrations são exercitadas em
banco novo, sem downgrade de bancos anteriores. A imagem antiga continua intocada.

Dependência nova: [AsyncSSH 2.26.0](https://pypi.org/project/asyncssh/2.26.0/), fixada no
lock com hashes oficiais; usa cryptography/typing_extensions já presentes.
Expressão declarada: EPL-2.0 OR GPL-2.0-or-later; não é licença permissiva genérica,
não define a licença do AuthLab e não aprova redistribuição binária/G4. Consulte os
termos upstream e o inventário antes de qualquer distribuição. A implementação usa a
[API oficial](https://asyncssh.readthedocs.io/en/latest/api.html) sem modificar protocolos.
Resultados efetivamente executados/SCA/gates constam no status. Kali/macOS, produção,
FTP/RDP e resistência ofensiva não recebem aceite por estes testes.
