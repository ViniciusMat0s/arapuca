# Containers e Compose local

Esta configuração é um baseline de desenvolvimento. Não é uma topologia de produção: não inclui TLS, CSP, rotação automatizada de segredos, image digests de release nem controles de egress validados.

## Serviços presentes

- `postgres` e o serviço `redis` (Valkey, mantendo protocolo/URL do cliente) só estão na `control_net`, sem portas publicadas.
- `backend` e `frontend` usam portas host ligadas a `127.0.0.1`.
- O Nginx serve os assets React e encaminha `/api/` e `/health/` ao backend pela rede Compose; o browser continua same-origin e não precisa de CORS.
- `postgres_data` e `valkey_data` são os volumes persistentes da composição padrão. Volumes Redis legados ficam fora do modelo atual e não são removidos ou migrados automaticamente. Backend/frontend usam filesystem read-only com `/tmp` em tmpfs.
- `lab_net` é `internal: true`, mas ainda não há alvo de laboratório nem worker conectado. O serviço worker foi omitido porque `backend/app/workers` não contém entrypoint executável e ADR-001 deixa fila, protocolo, retry/idempotência e cancelamento em aberto. Não se incluiu um processo no-op com aparência de worker.

## Execução em Windows, macOS e Linux

Os comandos de inicialização abaixo destinam-se a **instalações novas**. Uma instalação antiga com Redis 7.4 exige plano próprio de migração/rollback; não reutilize seu volume com Valkey nem execute `up` como migração implícita. Os serviços antigos desta estação foram preservados durante a validação na VPS.

Compose é um caminho opcional para rodar os serviços de desenvolvimento em qualquer host com Docker Engine e Docker Compose. O backend e frontend também mantêm execução nativa conforme seus READMEs. WSL não é requisito para desenvolvimento nativo no Windows. Kali é um alvo Linux de integração do projeto, não um requisito de instalação ou execução para usuários.

No Windows PowerShell, crie secrets locais com ACL limitada à sua conta:

```powershell
.\scripts\bootstrap-compose-secrets.ps1
docker compose config --quiet
docker compose build
docker compose up -d
docker compose ps
```

No Linux com Docker Engine rootful, os secrets por arquivo mantêm as permissões do arquivo de origem. Use o modo de leitura por grupo dos containers (GID 10001), pois backend UID 10001 e PostgreSQL UID 70 não podem ler arquivos `0600` pertencentes ao root. Esse modo exige root somente para criar os arquivos e definir seu grupo; não cria usuário/grupo no host. Docker Desktop/macOS e Docker rootless precisam de verificação própria de permissões.

```bash
sudo bash scripts/bootstrap-compose-secrets.sh --compose-linux
docker compose config --quiet
docker compose build
docker compose up -d
docker compose ps
```

Ambos os scripts recusam sobrescrever um diretório `secrets/` não vazio e não imprimem os valores. No modo `--compose-linux`, o diretório fica `0700` e os arquivos `0440`, com grupo numérico 10001, montados somente nos serviços consumidores. Fora desse modo, o Bash mantém `0600`; PowerShell restringe a ACL à conta local. Os arquivos `secrets/db_password.txt` e `secrets/auth_encryption_key.txt` são ignorados por Git e pelo contexto de build. Não os copie para issues, logs ou imagens.

Antes do primeiro login, aplique a migration e faça o bootstrap administrativo seguro:

```bash
docker compose run --rm backend python -m alembic upgrade head
docker compose run --rm backend python -m app.cli bootstrap-admin --email "admin@example.invalid" --display-name "Lab Administrator"
```

Substitua o endereço sintético. A senha é digitada em prompt oculto. A URL PostgreSQL enviada ao container não contém senha; o backend lê o arquivo montado e fornece o valor somente ao driver asyncpg por `connect_args`. PostgreSQL recebe o mesmo segredo por `POSTGRES_PASSWORD_FILE`.

Abra `http://127.0.0.1:3000`. Healthchecks são consultáveis por `docker compose ps`; `docker compose logs --tail=100 frontend backend postgres redis` mostra logs sanitizados. `docker compose down` preserva volumes. Não use `down -v` em dados que deseja manter.

## Testes e limitações

Imagens usam tags de versão exata com atualização periódica revisada; tags por si só não garantem imutabilidade, então release futuro exige digest e SBOM. Build, `docker compose config`, startup, health e persistência devem ser testados nos hosts Docker suportados; egress e integração Linux precisam de evidência no ambiente de laboratório autorizado, incluindo Kali. O serviço de worker e os alvos de laboratório não estão implementados nesta etapa. Não declare isolamento de rede comprovado até executar os testes no host autorizado.

## Valkey — decisão e avaliação isolada dos PROMPTS 08-A/08-B

O Compose principal usa `valkey/valkey:8.1.13-alpine3.25` com digest do índice após validação Windows/VPS e revisão técnica ADR-018. O manifest inclui amd64, arm64, arm/v7 e ppc64le; só amd64 foi executado. O aceite é para instalações novas de desenvolvimento/integração privada, sem aprovar migração Redis, produção, outras arquiteturas ou redistribuição binária. Não concede licença ao AuthLab. Inventário em `CONTAINER_LICENSES.md`.

O override `infrastructure/compose.valkey-evaluation.yml` requer Compose 2.24.4 ou superior por usar `!override`. Use sempre o projeto **`authlab-valkey-08a`** e ambos os arquivos. Ele cria PostgreSQL e volume Valkey próprios, remove as portas publicadas e conserva o endpoint interno `redis://redis:6379/0`. Os secrets locais já provisionados são montados; não são recriados. Nunca aplique esse override ao projeto principal nem conecte o Valkey ao volume Redis existente. A leitura de AOF/RDB gerados pelo Redis 7.4 não foi testada; migrar dados e voltar ao Redis exigem plano e cópia isolada próprios.

Na raiz do repositório, PowerShell Windows (Docker CLI no PATH e secrets previamente provisionados):

```powershell
$compose08a = @('-p', 'authlab-valkey-08a', '-f', 'docker-compose.yml', '-f', 'infrastructure/compose.valkey-evaluation.yml')
$runId08a = [guid]::NewGuid().ToString()
docker compose @compose08a config --quiet
docker compose @compose08a up -d --build --wait --wait-timeout 120
docker compose @compose08a exec -T backend python -m alembic upgrade head
Get-Content -Raw -Encoding utf8 scripts/validate-valkey.py | docker compose @compose08a exec -T backend python - write $runId08a
docker compose @compose08a down
docker compose @compose08a up -d --wait --wait-timeout 120
Get-Content -Raw -Encoding utf8 scripts/validate-valkey.py | docker compose @compose08a exec -T backend python - verify $runId08a
docker compose @compose08a stop redis
Get-Content -Raw -Encoding utf8 scripts/validate-valkey.py | docker compose @compose08a exec -T backend python - unavailable $runId08a
docker compose @compose08a up -d --wait --wait-timeout 120
docker compose @compose08a down
```

Pare no primeiro exit code não zero (`$LASTEXITCODE`); não trate uma linha posterior bem-sucedida como aprovação de todo o procedimento. O UUID deve ser o mesmo nas três fases; use um UUID novo a cada execução completa.

Equivalente Bash para a VM Kali/host Linux autorizado. A integração equivalente passou na VPS com seu projeto/override próprio; **Kali permanece não executada**:

```bash
set -euo pipefail
compose08a() { docker compose -p authlab-valkey-08a -f docker-compose.yml -f infrastructure/compose.valkey-evaluation.yml "$@"; }
run_id_08a="$(python3 -c 'import uuid; print(uuid.uuid4())')"
compose08a config --quiet
compose08a up -d --build --wait --wait-timeout 120
compose08a exec -T backend python -m alembic upgrade head
compose08a exec -T backend python - write "$run_id_08a" < scripts/validate-valkey.py
compose08a down
compose08a up -d --wait --wait-timeout 120
compose08a exec -T backend python - verify "$run_id_08a" < scripts/validate-valkey.py
compose08a stop redis
compose08a exec -T backend python - unavailable "$run_id_08a" < scripts/validate-valkey.py
compose08a up -d --wait --wait-timeout 120
compose08a down
```

O script usa o cliente e o `RedisRateLimiter` reais da imagem backend; testa PING, versão, readiness, concorrência Lua com dois clientes, excesso negado, TTL/expiração e AOF habilitado. Após recriar containers, exige o marcador e o limite persistidos. Com Valkey parado exige readiness 503 e erro de dependência no limiter; não aceita fallback permissivo. Não executa tentativas de autenticação nem cria usuário, worker ou alvo. O `down` final preserva os volumes descartáveis da avaliação. Nenhum container de avaliação permanece em execução após o procedimento.

O projeto de avaliação não conecta serviços à `lab_net`. Essa rede continua não instanciada; **egress do laboratório permanece sem validação até existir um serviço de laboratório real**. A avaliação de cache não comprova isolamento de laboratório.

## SCA local após autenticação no Docker Desktop

Na tentativa inicial de 2026-12-28, Scout 1.28.0 exigiu login. Após autenticação pelo operador no Docker Desktop, Valkey passou e seis imagens antigas apresentaram achados, bloqueando 08-A. O fechamento 08-B corrigiu os runtimes, construiu e testou na VPS e analisou as quatro imagens finais exportadas: zero resultados CVE, exit 0, sem filtros de severidade ou supressões. Os totais/IDs sanitizados estão em `IMPLEMENTATION_STATUS.md`; relatórios detalhados continuam privados. Nenhuma credencial foi solicitada, exibida ou transferida. Para repetir nas imagens finais locais, execute na raiz, PowerShell:

```powershell
$images08a = @(
  'distributed-authlab-backend:08b',
  'distributed-authlab-frontend:08b',
  'distributed-authlab-postgres:17.12-08b',
  'valkey/valkey:8.1.13-alpine3.25'
)
foreach ($image08a in $images08a) {
  docker image inspect $image08a --format '{{.Id}}'
  docker scout cves "local://$image08a" --exit-code
  Write-Output "CVE exit code: $LASTEXITCODE"
}
```

`local://` evita fallback para outra imagem do registry; não garante análise offline. As imagens acima são o runtime final 08-B; caches/imagens antigas preservados não fazem parte do aceite dessa versão. Confira IDs e repita a análise após rebuild. As imagens da VPS foram exportadas, transferidas por SSH e verificadas por SHA-256 antes do Scout Windows autenticado; nenhuma credencial Docker foi copiada ao servidor. Erro, análise ausente ou achado sem resolução/revisão bloqueia o aceite. Relatórios brutos continuam privados.

Scout `sbom` pode gerar inventário local sem o login exigido por `cves`. Para cada imagem, guarde o resultado fora dos arquivos a publicar, por exemplo:

```powershell
docker scout sbom local://valkey/valkey:8.1.13-alpine3.25 --format spdx --output "$env:TEMP/authlab-08a-valkey.spdx.json"
```

SBOM gerado não equivale a SCA CVE aprovada, inventário de licenças integralmente revisado ou proveniência verificada. Preserve avisos e obrigações de todos os componentes redistribuídos; confirme a licença do próprio AuthLab com o titular antes de concedê-la.
