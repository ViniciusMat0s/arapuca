# Integração privada na VPS

Estado em 2026-12-28: **implantada e validada tecnicamente**, em projeto separado `authlab-vps-integration`. O proprietário autorizou executar e testar na VPS antes de novos testes locais de runtime. Ubuntu 24.04.4 x86_64, 8 vCPU, aproximadamente 32 GB RAM; Docker 29.6.1 e Compose 5.3.0 já estavam instalados. A comparação dos IDs, estados e horários de início dos 12 containers anteriores não encontrou recriação/reinício. Não foram alterados firewall, DNS, SSH, usuários ou configuração global Docker.

O operador cadastrou a chave pública exclusiva autorizada. A identidade privada fica fora do repositório, protegida pela ACL da conta Windows; a chave de assinatura Git foi preservada. A conexão usa identidade explícita, `BatchMode` e verificação estrita do host conhecido. Nunca registrar endereço, usuário remoto, credenciais ou material de chave no repositório.

## Escopo e acesso

Quatro serviços healthy: PostgreSQL, Valkey (nome de serviço `redis`), backend e frontend. Somente o frontend publica `127.0.0.1:18080`; os demais não publicam portas. `restart: "no"` mantém esta implantação como integração privada. Não é hospedagem pública de produção. Windows nativo permanece suportado; Kali/laboratório e outras arquiteturas continuam pendentes. `lab_net` não tem serviço real e seu egress **permanece sem validação**. Nenhum worker fictício ou alvo foi criado.

O hPanel/Gerenciador Docker pode ser usado para acompanhar o projeto Compose, containers e logs. Não criar outra implantação pelo catálogo nem importar o repositório como substituto desta composição. Credenciais de registry não dão acesso SSH. Ao consultar logs, não copiar dados privados ou segredos para chat/Git.

O arquivo `infrastructure/compose.vps-integration.yml` remove a porta direta do backend e define a porta loopback do frontend. A implantação validada também usa o override de avaliação Valkey e seu volume próprio; não acessa volumes Redis anteriores. Executar comandos somente no diretório exclusivo autorizado:

```bash
compose_vps() {
  docker compose -p authlab-vps-integration \
    -f docker-compose.yml \
    -f infrastructure/compose.valkey-evaluation.yml \
    -f infrastructure/compose.vps-integration.yml "$@"
}
compose_vps config --quiet
compose_vps ps
python3 scripts/validate-vps-runtime.py
```

No PowerShell, substituindo o alias/identidade pelos já autorizados e mantendo a sessão aberta:

```powershell
ssh -N -o BatchMode=yes -o StrictHostKeyChecking=yes -o ExitOnForwardFailure=yes -L 127.0.0.1:18080:127.0.0.1:18080 ALIAS_SSH_CONFIRMADO
```

Acessar `http://127.0.0.1:18080` no navegador local. O HTTP inicial percorre o túnel cifrado; configurações de desenvolvimento, TLS público, cookies Secure e recuperação SMTP de produção não foram validados. Depois de fechar o túnel será necessário abri-lo novamente.

## Provisionamento e validação executados

O código revisado foi transferido por SSH, sem `.git`, `.env`, secrets, caches ou dados locais. `scripts/package-vps-source.py` empacota arquivos versionáveis, rejeita caminhos sensíveis/symlinks, normaliza `.sh` para LF e gera `SOURCE_MANIFEST.sha256`. Antes de empacotar, executar Gitleaks com saída redigida e os controles `scripts/validate-secret-scan.py`; conferir SHA-256 do pacote no destino e o manifesto extraído. Esse pacote privado não é release nem aprovação para publicação.

```powershell
backend/.venv/Scripts/python.exe scripts/package-vps-source.py --output "$env:TEMP/authlab-vps-source.tar.gz"
```

Os secrets novos foram gerados **na VPS** com `bash scripts/bootstrap-compose-secrets.sh --compose-linux`, em sessão root. Diretório `0700`, arquivos `0440`/GID numérico 10001, sem criar grupos/usuários no host. Backend UID/GID 10001 e PostgreSQL UID 70 com grupo suplementar leem somente seus arquivos montados. O bootstrap recusa sobrescrita. Não repetir para trocar chaves de uma instalação existente sem plano de rotação.

Builds reais foram executados na VPS com as receitas finais: Python 3.12.16/Alpine, PostgreSQL 17.12 em Alpine limpa sem `gosu`, Nginx 1.30.9 via APK fixado e Valkey 8.1.13 com tag/digest exatos. Imagens exportadas foram transferidas para o Scout autenticado no Windows e verificadas por SHA-256 antes da análise: quatro scans CVE sem achados. Nenhuma credencial Docker foi transferida à VPS. Inventário e limites de redistribuição em `CONTAINER_LICENSES.md`; IDs, testes e gates em `IMPLEMENTATION_STATUS.md`.

Passaram: 73 testes backend (82,33% cobertura), 22 frontend, build/lint/tipos/SAST/audits, migrations em PostgreSQL real incluindo upgrade/downgrade/upgrade em base descartável, health/proxy, `redis.asyncio`, limites concorrentes/TTL, persistência após recriação e falha fechada na parada real do cache. O script de runtime confirmou portas, usuários, capabilities, mounts, limites, filesystem read-only, UI/readiness 200 e anônimo 401. Não substitui testes de autenticação interativos do operador nem prova isolamento do laboratório.

## Primeiro administrador e próximos passos

Nenhum administrador padrão foi criado. O proprietário deve executar o bootstrap **interativamente em seu terminal SSH**, sem transcript, gravação ou compartilhamento dos valores exibidos. No diretório do projeto, após definir `compose_vps` como acima:

```bash
read -r -p 'E-mail do administrador: ' ADMIN_EMAIL
read -r -p 'Nome de exibição: ' ADMIN_NAME
compose_vps exec backend python -m app.cli bootstrap-admin --email "$ADMIN_EMAIL" --display-name "$ADMIN_NAME"
unset ADMIN_EMAIL ADMIN_NAME
```

O comando solicita senha com entrada oculta e mostra URI TOTP/códigos de recuperação uma vez. Guardar diretamente no autenticador/local seguro; nunca enviar esses valores ao assistente ou Git. O bootstrap falha se já houver usuários. A criação do administrador não foi executada nesta validação.

Migração/rollback Redis existente, Kali/laboratório, egress, outras arquiteturas, produção e redistribuição binária/G4 permanecem fora do aceite atual. Não remover volumes, abrir portas públicas ou alterar serviços anteriores para prosseguir. O AuthLab ainda depende de confirmação de licença pelo titular.

Referências: [SSH Hostinger](https://www.hostinger.com/support/5723772-how-to-connect-to-your-vps-via-ssh-at-hostinger/), [Gerenciador Docker](https://www.hostinger.com/support/12040789-hostinger-docker-manager-for-vps-simplify-your-container-deployments/), [publicação de portas Docker](https://docs.docker.com/engine/network/port-publishing/), [proteção do daemon](https://docs.docker.com/engine/security/protect-access/).
