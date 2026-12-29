# Laboratório autorizado e proteção SSRF — PROMPT 09

Escopo: seções 13–14 do plano v1.0, Partes I–XIV. Parte XV integral ausente. O proprietário autorizou explicitamente o laboratório na VPS atual, em projeto separado e sem portas publicadas. Isso não autoriza usar serviços anteriores como alvos, publicar o Juice Shop, alterar o firewall global ou criar workers fictícios.

## Modelo de autorização

O cadastro de ambiente é administrativo, com ownership do administrador autenticado. O acesso continua restrito ao proprietário com permissão correspondente; compartilhamento de ambientes não foi implementado. Cookie de sessão/MFA, CSRF e Origin são verificados nos endpoints de mutação. Não há endpoint para cadastrar URL/hostname/IP livre nem atualizar a política de rede pelo frontend.

| Operação | Endpoint | Controle |
|---|---|---|
| Criar ambiente | `POST /api/admin/environments` | Administrator + `environments:manage`; status inicial disabled |
| Ativar/desativar ambiente | `PATCH /api/admin/environments/{id}` | Mesmo administrador/proprietário |
| Registrar alvo | `POST /api/admin/environments/{id}/targets` | Ambiente ativo e perfil previamente aprovado no servidor; payload só profile_key, authorization_ref e enabled |
| Ativar/desativar alvo | `PATCH /api/admin/environments/{id}/targets/{id}` | Proprietário administrativo; nenhum destino pode ser alterado |
| Listar alvos | `GET /api/environments/{id}/targets` | `environments:read`, owner, ambiente ativo; limite 100, offset não negativo |
| Autorizar/revogar campanha | `PUT /api/admin/campaigns/{id}/target-authorization` | Administrador/proprietário, alvo e ambiente ativos, perfil consistente |
| Observação limitada | `POST /api/lab/probe` | Somente environment_id/target_id/campaign_id; `campaigns:run`, owner, campanha queued/running e lab_authorized |

A migration `6b719a3d82cf` acrescenta perfil/protocolo/estado do alvo, autorização explícita e contador da campanha. Alvos/campanhas existentes ficam sem autorização por padrão; nenhum host legado é aprovado automaticamente. Reversão foi testada somente na base descartável da integração. Nunca executar downgrade na base do operador como teste.

O cadastro/orquestração completa de campanhas pertence à fase correspondente. Os testes criam campanhas sintéticas diretamente na base descartável e usam o endpoint administrativo real para autorizá-las. Não há fila/worker nesta etapa. `TaskTargetReference` é o contrato estrito para os identificadores; futuros executores devem reutilizar `TargetResolver`, sem aceitar host/URL em mensagens.

## Política e transporte

`AUTHLAB_LAB_POLICY_FILE` aponta para JSON protegido pelo operador e montado read-only. Ausente, desabilitado, perfil desconhecido, campo extra ou configuração inválida falham de forma segura. `lab/policy.example.json` vem globalmente desabilitado. Ativar somente em instalação aprovada, com redes sem sobreposição e endereços efetivos conferidos. Alterar a política exige reprovisionamento/reinício do serviço; a API não a modifica.

Cada perfil fixa hostname, protocolo (`http`, `https`, `ssh`), porta, redes privadas e conjunto exato de IPs. A resolução deve retornar exatamente o conjunto aprovado: resposta vazia, mista, endereço novo ou rebinding são rejeitados. Endereços públicos, loopback, link-local, multicast, unspecified, formas IPv4 alternativas, IPv4 mapeado em IPv6 e metadados cloud são bloqueados. RFC1918/ULA não bastam: o IP precisa estar no conjunto e rede do perfil. Incluem-se bloqueios dos endpoints IPv6 de metadados AWS e [Google Cloud](https://docs.cloud.google.com/compute/docs/metadata/querying-metadata?hl=en).

O socket usa família explícita e IP numérico, sem segunda consulta ao hostname. O peer é comparado ao IP aprovado antes de enviar dados e depois da criação do stream. HTTPS mantém validação de certificado e hostname/SNI; não há opção insecure. Não são usados proxies do ambiente. A sondagem HTTP envia apenas `GET /`, sem credenciais/cookies do operador; redirects 3xx são sempre recusados, sem seguir Location. Habilitação de redirects não é suportada. SSH lê somente o banner, sem enviar credenciais ou executar autenticação/comandos.

Há deadline total de no máximo 5 segundos, cabeçalhos limitados a 16 KiB, corpo de no máximo 64 KiB e orçamento persistente de no máximo 100 sondagens por campanha (padrão 20). A reserva é `UPDATE ... WHERE probe_count < limite ... RETURNING`, atômica entre processos. Falhas consomem orçamento; não há retry automático. Autorização/estado são revalidados após a reserva. Revogação impede novos dispatches; uma operação já enviada pode terminar dentro do deadline. Respostas da API só expõem protocolo/status/contagem de bytes, sem corpo, endereços ou erros internos. Auditoria registra IDs/ações/resultados sanitizados.

## Containers e rede

`lab/compose.yml` usa projeto exclusivo `authlab-lab-09`. Não combinar com o Compose da aplicação existente. Dois serviços reais: Juice Shop e OpenSSH. Ambos sem portas publicadas, rootfs read-only, capabilities ALL removidas, no-new-privileges, usuário não root e limites de CPU/RAM/PIDs. Nenhum Docker socket ou volume de dados do host é montado. Apenas resolv.conf protegido; áreas de escrita necessárias são tmpfs limitados.

A rede dual stack é `internal` com gateway IPv4/IPv6 `isolated`; [a documentação Docker](https://docs.docker.com/engine/network/port-publishing/#gateway-modes) explica que esse modo também evita endereço no bridge do host. Requer Engine com suporte efetivo, validado na VPS Docker 29.6.1. Os alvos têm DNS externo desativado; perfis usam entradas /etc/hosts instaladas no consumidor autorizado. O backend da integração usa o DNS interno Docker para seu PostgreSQL e só os hosts fixados para os alvos. Containers de alvo não são conectados à rede de controle.

Juice Shop [v20.5.0](https://github.com/juice-shop/juice-shop/releases/tag/v20.5.0) é a origem da derivação AuthLab, fixada por digest. A imagem final é `distributed-authlab-juice-shop:20.5.0-09-fixed`, reconstruída em Node 24.24.0/Alpine 3.25.1, com lock npm e APKs revisados, componentes sem manutenção substituídos e SCA final sem achados. Mantém aplicação/interface, autenticação SQL e armazenamento reais; não preserva exercícios CTF que dependam das bibliotecas inseguras. Mudanças, testes e limites em [HARDENING.md](../lab/juice-shop/HARDENING.md). Isso não é uma auditoria da aplicação inteira nem autorização para produção.

O wrapper prepara dados em tmpfs, substitui identidades por `example.invalid` e gera senhas/respostas de recuperação aleatórias não exibidas. Chaves JWT de 3072 bits e CTF também são novas e efêmeras; não são embutidas na imagem. Não há credenciais padrão para login. Recursos de mídia remota/OAuth/instrutor ficam desabilitados na configuração local. Não executar desafios de exploração nesta fase.

OpenSSH é imagem própria em Alpine 3.25.1 por digest; todos os APKs em `lab/openssh/apk.lock`, incluindo servidor/keygen 10.6_p2-r0, resolvidos no repositório assinado. Conta `synthetic` bloqueada, sem authorized_keys, senha/KbdInteractive/root/forwarding/túnel desabilitados, shell/ForceCommand sem execução. Host key efêmera criada dentro do tmpfs. O serviço serve como alvo real de banner/configuração, sem login habilitado. Não reutiliza chaves SSH do operador ou do Git. MaxStartups/penalidades do servidor são preservados; recusas nessas condições não equivalem a falha do contador global da API.

## Integração e reprodução

`lab/compose.integration.yml` acrescenta PostgreSQL e API reais, privados, com dados/secrets exclusivamente sintéticos e rede de controle própria. Não é o backend que atende a UI do operador. Primeiro construir a imagem PostgreSQL revisada da fase 08, gerar secrets novos (`bootstrap-compose-secrets.sh --compose-linux` em Linux rootful) e provisionar a política fora do código, conforme caminho do mount. Não copiar secrets existentes. O exemplo assume pasta exclusiva com `source/` e `policy.json` no nível superior.

```bash
docker build -t distributed-authlab-postgres:17.12-08b -f infrastructure/postgres.Dockerfile .
lab() { docker compose -p authlab-lab-09 -f lab/compose.yml -f lab/compose.integration.yml --profile integration "$@"; }
lab config --quiet
lab build
lab up -d --wait --wait-timeout 180
lab exec -T integration-api python -m alembic upgrade head
python3 scripts/validate-lab-network.py
lab exec -T integration-api python - < scripts/validate-lab-api.py
```

O validador API exige base descartável sem usuários, cria identidade aleatória somente em memória e usa sessão/MFA/CSRF reais. Não executar na base do operador. Reexecutar só após reset explicitamente limitado à base descartável própria; o script recusa sobrescrever usuários existentes. O validador de rede inspeciona projeto exato e testa os namespaces dos dois alvos reais por containers de teste efêmeros, não workers: ausência de rotas padrão v4/v6, bloqueio de destinos de documentação e da rede do banco, DNS externo bloqueado e controles positivos SSH internos IPv4/IPv6. Não envia solicitações a terceiros nem consulta metadados reais.

O modo isolado e esses testes não constituem fronteira contra comprometimento do host/Docker, escape de container ou administrador malicioso. Evidência da VPS não substitui Kali/macOS/outros Engines. SCA/SBOM, gates, IDs de imagens, tentativas corrigidas e estado de publicação devem ser lidos em `IMPLEMENTATION_STATUS.md`; container saudável não significa SCA aprovada. Sem G1, manter código e relatórios privados e preservar a aplicação vigente.
