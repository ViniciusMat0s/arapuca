# Distributed AuthLab
## Plano mestre de arquitetura, desenvolvimento seguro e implementação

**Versão do documento:** 1.0  
**Data:** 26/12/2026  
**Escopo:** pesquisa e auditoria defensiva em laboratório controlado  
**Plataforma de desenvolvimento assumida:** Windows 11, WSL2, Docker Desktop  
**Stack principal:** Python, FastAPI, React, TypeScript, PostgreSQL, Redis e Docker

---

## 1. Visão geral do projeto

O Distributed AuthLab será uma plataforma de pesquisa para avaliar mecanismos de autenticação e controles defensivos em ambientes explicitamente autorizados. A ideia central é estudar como aplicações reconhecem sessões, clientes sintéticos e padrões de falha de autenticação, além de medir a eficácia de controles como rate limiting, bloqueio progressivo, CAPTCHA e correlação de eventos.

A plataforma terá uma arquitetura distribuída, com API central, banco de dados, fila de tarefas, workers isolados, motores de auditoria, analisador de evidências e geração de relatórios.

### 1.1 Objetivos

- Pesquisar o comportamento de mecanismos de autenticação em laboratório.
- Simular clientes e sessões independentes, com identidade rastreável.
- Avaliar políticas defensivas sem contornar controles de sistemas reais.
- Medir e documentar a eficácia de rate limits, bloqueios, desafios e alertas.
- Produzir evidências reproduzíveis e relatórios técnicos.
- Adotar engenharia de software segura desde a concepção.

### 1.2 Limites de segurança e uso

Esta implementação é voltada a ambientes próprios, sintéticos ou formalmente autorizados. Não inclui mecanismos para distribuir tentativas de senha por proxies ou IPs de terceiros, evitar rate limits, resolver CAPTCHAs automaticamente, mascarar a origem de ataques ou contornar controles de autenticação.

A distribuição de workers será utilizada para paralelizar tarefas benignas de auditoria e processamento de evidências dentro de uma rede de laboratório isolada. O comportamento de defesa será observado e medido, não burlado.

### 1.3 Princípios de projeto

1. **Backend como fronteira de confiança:** nenhuma decisão de segurança dependerá do frontend.
2. **Menor privilégio:** cada usuário, serviço e worker terá somente as permissões necessárias.
3. **Defesa em profundidade:** autenticação, autorização, isolamento, criptografia, monitoramento e testes serão combinados.
4. **Segurança por padrão:** configurações permissivas não serão habilitadas automaticamente.
5. **Rastreabilidade:** operações administrativas e campanhas serão auditáveis.
6. **Desenvolvimento incremental:** cada fase terá entregáveis e critérios de aceite.
7. **Falha segura:** quando uma validação ou dependência crítica falhar, a operação deverá ser interrompida.
8. **Escopo explícito:** workers somente poderão acessar alvos cadastrados e autorizados.

---

## 2. Normas e referências

Não existe norma capaz de garantir que uma aplicação seja invulnerável. O objetivo é estabelecer requisitos verificáveis, controles em profundidade, testes contínuos e um processo de resposta a vulnerabilidades.

| Referência | Aplicação |
|---|---|
| NIST SSDF — SP 800-218 | Processo de desenvolvimento seguro |
| OWASP ASVS 5.0 | Requisitos técnicos verificáveis |
| OWASP Top 10 2025 | Classificação de riscos de aplicações Web |
| OWASP API Security Top 10 | Riscos específicos de APIs |
| MITRE ATT&CK | Modelagem de ameaças e cenários defensivos |
| OWASP SAMM | Maturidade do processo de desenvolvimento |
| SLSA | Integridade da cadeia de suprimentos |
| NIST SP 800-57 | Gestão de chaves criptográficas |

### 2.1 Níveis de referência

- Utilizar OWASP ASVS nível 2 como objetivo inicial de verificação, acrescentando requisitos de nível 3 para componentes críticos.
- Incorporar as práticas do NIST SSDF: preparar a organização, proteger o software, produzir software seguro e responder a vulnerabilidades.
- Utilizar OWASP Top 10 como classificação de riscos, não como certificação.
- Mapear comportamentos adversários relevantes no MITRE ATT&CK para orientar detecção e mitigação.

Referências oficiais:

- NIST SSDF: https://csrc.nist.gov/pubs/sp/800/218/final
- OWASP ASVS: https://owasp.org/www-project-application-security-verification-standard/
- OWASP Top 10: https://owasp.org/www-project-top-ten/
- OWASP API Security: https://owasp.org/www-project-api-security/
- MITRE ATT&CK: https://attack.mitre.org/
- OWASP SAMM: https://owasp.org/www-project-samm/
- SLSA: https://slsa.dev/
- NIST SP 800-57: https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final

---

## 3. Requisitos não funcionais e critérios de segurança

| ID | Requisito | Critério de aceite |
|---|---|---|
| SEC-001 | Autenticação administrativa | Não permitir acesso anônimo |
| SEC-002 | Autorização | Verificação de permissões no backend |
| SEC-003 | Criptografia | Dados sensíveis criptografados em repouso |
| SEC-004 | Transporte | HTTPS e TLS adequado na implantação |
| SEC-005 | Segredos | Nenhuma chave privada no frontend ou repositório |
| SEC-006 | Isolamento | Workers sem acesso irrestrito à Internet |
| SEC-007 | Alvos autorizados | Lista de alvos de laboratório permitidos |
| SEC-008 | Auditoria | Registro de operações administrativas |
| SEC-009 | Disponibilidade | Limites de tarefas, memória e CPU |
| SEC-010 | Recuperação | Backup e teste de restauração |
| SEC-011 | Integridade | Dependências e imagens verificadas |
| SEC-012 | Monitoramento | Logs, alertas e rastreabilidade |
| SEC-013 | Dados | Retenção e descarte definidos |
| SEC-014 | Desenvolvimento | Revisão de código e CI obrigatórios |

### 3.1 Regra arquitetural fundamental

O frontend nunca será considerado uma fronteira de segurança.

Exemplo de payload não confiável:

```json
{
  "role": "admin",
  "target": "https://example.com",
  "authorized": true
}
```

O backend não poderá confiar nesses valores. O servidor deverá:

1. Identificar o usuário pela sessão autenticada.
2. Consultar suas permissões no banco.
3. Verificar se o alvo está cadastrado e autorizado.
4. Confirmar se a operação é permitida para aquela campanha.
5. Aplicar limites de execução independentemente dos dados enviados pelo navegador.

Essa regra deverá ser aplicada a todas as rotas.

---

# PARTE I — PREPARAÇÃO DO AMBIENTE

## 4. Instalação das ferramentas

Premissa: Windows 11 como ambiente principal, com Docker Desktop e WSL2. Essa configuração facilita uma futura migração para Linux.

### 4.1 Instalar WSL2

Abra o PowerShell como administrador:

```powershell
wsl --install
```

Reinicie o computador quando solicitado. Depois:

```powershell
wsl --update
wsl --status
```

Instale ou utilize Ubuntu pelo WSL.

Documentação: https://learn.microsoft.com/pt-br/windows/wsl/install

### 4.2 Instalar Git

Download: https://git-scm.com/downloads/win

Verifique:

```powershell
git --version
```

Configure a identidade:

```powershell
git config --global user.name "Seu Nome"
git config --global user.email "seu-email@example.com"
```

Use um endereço de e-mail apropriado para os commits do projeto.

### 4.3 Instalar Docker Desktop

Download: https://www.docker.com/products/docker-desktop/

Habilite o backend WSL2 durante a instalação.

Verifique:

```powershell
docker --version
docker compose version
```

Teste:

```powershell
docker run --rm hello-world
```

### 4.4 Instalar Python

Instale Python 3.12 ou uma versão compatível com as dependências fixadas no projeto:

https://www.python.org/downloads/windows/

Verifique:

```powershell
py --version
```

### 4.5 Instalar Node.js

Instale a versão LTS:

https://nodejs.org/

Verifique:

```powershell
node --version
npm --version
```

### 4.6 Instalar Visual Studio Code

Download: https://code.visualstudio.com/

Extensões recomendadas:

- Python
- Pylance
- Docker
- ESLint
- Prettier
- GitLens
- YAML
- REST Client

Instale também o gerenciador de projetos Python `uv`:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Verifique:

```powershell
uv --version
```

---

## 5. Criar o repositório

No PowerShell:

```powershell
mkdir distributed-authlab
cd distributed-authlab
git init
git branch -M main
```

Crie a estrutura inicial:

```powershell
$directories = @(
    "backend",
    "frontend",
    "lab",
    "infrastructure",
    "docs",
    "scripts",
    "security",
    ".github/workflows"
)

foreach ($directory in $directories) {
    New-Item -ItemType Directory -Force $directory
}
```

Crie os documentos:

```powershell
New-Item README.md
New-Item SECURITY.md
New-Item CONTRIBUTING.md
New-Item CHANGELOG.md
New-Item docs/ARCHITECTURE.md
New-Item docs/THREAT_MODEL.md
New-Item docs/SECURITY_REQUIREMENTS.md
New-Item docs/ADR.md
New-Item docs/TEST_STRATEGY.md
New-Item docs/DEPLOYMENT.md
New-Item docs/DISASTER_RECOVERY.md
New-Item docs/DATA_RETENTION.md
```

### 5.1 Criar `.gitignore`

Na raiz, crie `.gitignore`:

```gitignore
# Python
__pycache__/
*.py[cod]
.venv/
.pytest_cache/
.mypy_cache/
.ruff_cache/

# Node
node_modules/
dist/
coverage/

# Environment
.env
.env.*
!.env.example

# Secrets
*.pem
*.key
*.p12
*.pfx
secrets/
vault/

# Database
*.sqlite3
postgres-data/

# Logs
*.log
logs/

# IDE
.vscode/
.idea/

# OS
.DS_Store
Thumbs.db
```

Crie também `.dockerignore`:

```dockerignore
.git
.env
.env.*
.venv
node_modules
__pycache__
.pytest_cache
*.pem
*.key
secrets
logs
coverage
```

Não coloque arquivos de produção, chaves, certificados ou dumps de banco no Git.

### 5.2 Fluxo Git

- `main`: versões estáveis.
- `develop`: integração.
- `feature/*`: novas funcionalidades.
- `fix/*`: correções.
- `security/*`: correções de segurança.

Exemplo:

```powershell
git checkout -b feature/project-foundation
```

Não desenvolva diretamente na branch principal.

---

# PARTE II — ARQUITETURA E BACKEND

## 6. Arquitetura lógica

O projeto será dividido em componentes independentes:

```text
distributed-authlab/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── engines/
│   │   │   ├── web/
│   │   │   └── network/
│   │   ├── orchestrator/
│   │   ├── workers/
│   │   ├── analyzers/
│   │   ├── audit/
│   │   └── reporting/
│   ├── tests/
│   ├── pyproject.toml
│   └── Dockerfile
│
├── frontend/
├── lab/
├── infrastructure/
├── security/
├── docs/
└── docker-compose.yml
```

### 6.1 Responsabilidades

| Camada | Responsabilidade |
|---|---|
| API | Receber solicitações |
| Core | Configurações e regras globais |
| Models | Entidades do banco |
| Schemas | Validação de dados |
| Services | Regras de negócio |
| Engines | Adaptadores de protocolos |
| Orchestrator | Gerenciamento de campanhas |
| Workers | Execução de tarefas autorizadas |
| Analyzers | Interpretação de evidências |
| Audit | Registro de operações |
| Reporting | Relatórios |

Os motores não devem acessar diretamente o banco de dados sem passar pelas interfaces e serviços definidos.

## 7. Inicializar o backend

Entre na pasta:

```powershell
cd backend
uv init --package
```

Adicione dependências:

```powershell
uv add fastapi "uvicorn[standard]" pydantic pydantic-settings
uv add sqlalchemy asyncpg alembic
uv add redis celery
uv add httpx cryptography
uv add argon2-cffi
uv add structlog
```

Dependências de desenvolvimento:

```powershell
uv add --dev pytest pytest-asyncio pytest-cov
uv add --dev ruff mypy bandit
uv add --dev pip-audit
```

Gere o lockfile e sincronize:

```powershell
uv lock
uv sync --locked
```

O arquivo `uv.lock` deverá ser versionado.

### 7.1 Aplicação inicial

Crie `backend/app/main.py`:

```python
from fastapi import FastAPI

app = FastAPI(
    title="Distributed AuthLab",
    version="0.1.0",
    docs_url="/api/docs",
    redoc_url=None,
)

@app.get("/health/live")
async def liveness():
    return {"status": "alive"}

@app.get("/health/ready")
async def readiness():
    return {"status": "ready"}
```

Crie `backend/app/__init__.py` vazio.

Execute:

```powershell
uv run uvicorn app.main:app --reload
```

Acesse:

- http://127.0.0.1:8000/health/live
- http://127.0.0.1:8000/api/docs

A documentação interativa deverá ser desabilitada em produção ou protegida por autenticação e controles de acesso.

## 8. Configuração e gestão de segredos

Crie `backend/app/core/config.py`:

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Distributed AuthLab"
    environment: str = "development"

    database_url: str
    redis_url: str

    session_cookie_name: str = "__Host-authlab"
    session_ttl_seconds: int = 1800

    model_config = SettingsConfigDict(
        env_file=None,
        extra="ignore",
    )


settings = Settings()
```

A configuração deverá vir do ambiente ou de um gerenciador de segredos.

Cada ambiente terá segredos independentes:

- Desenvolvimento
- Testes
- Laboratório
- Produção

Nunca reutilize uma chave entre ambientes.

Para desenvolvimento, use arquivos locais fora do Git e com permissões restritas. Para produção, utilize um gerenciador de segredos, como HashiCorp Vault:

https://developer.hashicorp.com/vault/docs

Também é possível utilizar Docker Secrets em implantações compatíveis.

Nunca coloque segredos em:

- Código JavaScript.
- Variáveis `VITE_*`.
- Arquivos `.env` enviados ao navegador.
- Repositório Git.
- Imagens Docker.
- Logs.
- Mensagens de erro.
- URLs de requisições.

Uma chave de API utilizada pelo backend deve permanecer no servidor e ser carregada somente quando necessária.

## 9. Banco de dados

Utilizaremos PostgreSQL:

https://www.postgresql.org/docs/

### 9.1 Modelo inicial

Tabelas previstas:

```text
users
roles
permissions
user_roles

environments
targets
campaigns
campaign_tasks
workers

synthetic_accounts
simulated_sessions
test_events

findings
evidence
reports

audit_logs
encryption_key_versions
```

### 9.2 Relacionamentos conceituais

```text
USER
 ├── USER_ROLE
 │    └── ROLE
 │         └── PERMISSION
 └── AUDIT_LOG

ENVIRONMENT
 └── TARGET
      └── CAMPAIGN
           ├── CAMPAIGN_TASK
           ├── TEST_EVENT
           ├── FINDING
           └── REPORT
```

### 9.3 Regras obrigatórias

- Usar UUID para identificadores públicos.
- Usar consultas parametrizadas.
- Implementar migrations com Alembic.
- Criar índices para consultas frequentes.
- Definir chaves estrangeiras.
- Aplicar controle de acesso por objeto.
- Não armazenar senhas de contas de laboratório em texto puro.
- Não registrar tokens em logs.

Para gerar uma migration:

```powershell
uv run alembic revision --autogenerate -m "create initial schema"
```

Revise a migration antes de aplicar:

```powershell
uv run alembic upgrade head
```

Nunca aceite automaticamente migrations geradas sem revisão.

## 10. Autenticação e autorização

O sistema administrativo terá autenticação própria.

Recomendações:

- Hash de senhas com Argon2id.
- Sessões opacas e aleatórias.
- Cookies `HttpOnly`, `Secure` e `SameSite`.
- Rotação de sessão após login e mudanças de privilégio.
- Expiração por inatividade.
- Proteção CSRF.
- MFA para administradores.
- Recuperação de acesso com fluxo seguro.
- Revogação imediata de sessões.

Para uma aplicação web própria, prefira sessões armazenadas no servidor a JWTs de longa duração no `localStorage`.

JWT não é criptografia: normalmente seu conteúdo pode ser lido por quem possui o token. A assinatura protege a integridade, não a confidencialidade.

### 10.1 RBAC

Perfis iniciais:

| Perfil | Permissões |
|---|---|
| Administrator | Gerenciar plataforma |
| Researcher | Criar e executar campanhas permitidas |
| Analyst | Consultar resultados |
| Auditor | Consultar registros de auditoria |

A autorização será aplicada no backend, em cada endpoint e em cada operação sobre recursos. A visibilidade de botões no React não é um controle de autorização.

---

# PARTE III — FRONTEND

## 11. Criar o frontend

Na raiz do projeto:

```powershell
npm create vite@latest frontend -- --template react-ts
cd frontend
```

Instale dependências:

```powershell
npm install
npm install react-router-dom
npm install @tanstack/react-query
npm install recharts
npm install lucide-react
npm install zod
npm install react-hook-form
npm install @hookform/resolvers
npm install tailwindcss @tailwindcss/vite
```

Siga a documentação do Tailwind para configurar o plugin do Vite:

https://tailwindcss.com/docs/installation/using-vite

Execute:

```powershell
npm run dev
```

### 11.1 Estrutura de páginas

```text
frontend/src/
├── app/
├── components/
├── layouts/
├── pages/
│   ├── Login/
│   ├── Dashboard/
│   ├── Environments/
│   ├── Targets/
│   ├── Campaigns/
│   ├── Workers/
│   ├── Analysis/
│   ├── Findings/
│   └── Reports/
├── services/
├── hooks/
├── schemas/
├── types/
└── styles/
```

### 11.2 Regras de segurança do frontend

- Não armazenar tokens de sessão no `localStorage`.
- Não incluir segredos em variáveis públicas do Vite.
- Não utilizar `dangerouslySetInnerHTML` com conteúdo não confiável.
- Validar dados para melhorar a experiência, repetindo as validações no servidor.
- Aplicar CSP no servidor.
- Utilizar HTTPS.
- Configurar CORS com origens explícitas.
- Não renderizar HTML de relatórios sem sanitização.
- Não expor mensagens internas de exceções.

### 11.3 Cliente de API

Crie `frontend/src/services/api.ts`:

```typescript
const API_BASE = "/api";

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });

  if (!response.ok) {
    throw new Error("Não foi possível concluir a solicitação.");
  }

  return response.json() as Promise<T>;
}
```

O tratamento de erros não deverá apresentar detalhes internos do servidor ao usuário.

Para operações que alteram estado, implemente proteção CSRF e valide a origem da requisição no backend.

---

# PARTE IV — INFRAESTRUTURA E ISOLAMENTO

## 12. Docker Compose

Serviços previstos:

| Serviço | Função |
|---|---|
| frontend | Interface |
| backend | API |
| postgres | Banco de dados |
| redis | Filas |
| worker-01/02/03 | Execução de auditorias |
| web-lab | Aplicação de teste |
| network-lab | Serviço de rede de teste |

### 12.1 Redes

A arquitetura terá duas redes:

- `control_net`: comunicação entre frontend, API, banco e Redis.
- `lab_net`: comunicação entre motores e serviços de laboratório.

A rede do laboratório será interna, sem rota externa. Os serviços administrativos não receberão acesso irrestrito aos alvos.

### 12.2 Esqueleto de Docker Compose

Crie `docker-compose.yml` na raiz:

```yaml
services:
  postgres:
    image: postgres:17
    restart: unless-stopped
    environment:
      POSTGRES_DB: authlab
      POSTGRES_USER: authlab
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - postgres_data:/var/lib/postgresql/data
    networks:
      - control_net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U authlab -d authlab"]
      interval: 10s
      timeout: 5s
      retries: 5
    security_opt:
      - no-new-privileges:true

  redis:
    image: redis:7
    restart: unless-stopped
    command:
      - redis-server
      - --appendonly
      - "yes"
    volumes:
      - redis_data:/data
    networks:
      - control_net
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5

  backend:
    build:
      context: ./backend
    restart: unless-stopped
    environment:
      ENVIRONMENT: development
      DATABASE_URL: postgresql+asyncpg://authlab@postgres/authlab
      REDIS_URL: redis://redis:6379/0
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    networks:
      - control_net
    ports:
      - "127.0.0.1:8000:8000"
    security_opt:
      - no-new-privileges:true

  worker:
    build:
      context: ./backend
    command: ["python", "-m", "app.workers.main"]
    restart: unless-stopped
    environment:
      REDIS_URL: redis://redis:6379/0
      ENVIRONMENT: development
    depends_on:
      redis:
        condition: service_healthy
    networks:
      - control_net
      - lab_net
    read_only: true
    tmpfs:
      - /tmp
    security_opt:
      - no-new-privileges:true

  frontend:
    build:
      context: ./frontend
    restart: unless-stopped
    ports:
      - "127.0.0.1:3000:80"
    networks:
      - control_net

networks:
  control_net:
    driver: bridge

  lab_net:
    driver: bridge
    internal: true

volumes:
  postgres_data:
  redis_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

**Importante:** esse arquivo é um esqueleto de desenvolvimento, não uma configuração pronta para produção. Antes de executar, será necessário:

- Criar os Dockerfiles.
- Criar a senha do banco.
- Implementar a conexão real com PostgreSQL.
- Configurar o proxy reverso e a comunicação frontend/API.
- Restringir a comunicação dos workers.
- Configurar healthchecks e limites de recursos.
- Fixar imagens por digest nas versões de entrega.

O campo `deploy.replicas` não deve ser tratado como garantia de que o Docker Compose local iniciará réplicas em todas as configurações. Para desenvolvimento, declare workers individualmente ou utilize `docker compose up -d --scale worker=3`, após validar a configuração.

### 12.3 Criar diretório de segredos

Na raiz:

```powershell
New-Item -ItemType Directory -Force secrets
```

Gerar uma senha aleatória:

```powershell
$bytes = New-Object byte[] 32
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes)

$password = [Convert]::ToBase64String($bytes)
[System.IO.File]::WriteAllText(
    "$PWD/secrets/db_password.txt",
    $password
)

$rng.Dispose()
```

Restrinja o acesso ao arquivo conforme as permissões do Windows. Ele é exclusivamente local e jamais deve ser versionado.

### 12.4 Segurança dos containers

Todos os serviços deverão adotar:

- Usuário não root.
- Sistema de arquivos somente leitura sempre que possível.
- `no-new-privileges`.
- Remoção de capabilities desnecessárias.
- Limites de CPU e memória.
- Imagens oficiais verificadas.
- Dependências fixadas.
- Volumes mínimos.
- Ausência de Docker socket nos workers.

Não monte `/var/run/docker.sock` dentro dos workers. O acesso ao socket concede controle elevado sobre o host.

Referência: https://docs.docker.com/engine/security/

## 13. Isolamento dos alvos de laboratório

O sistema não poderá receber uma URL arbitrária do usuário e executar requisições contra ela.

Será criado um cadastro de alvos permitidos. Exemplo:

```json
{
  "name": "Web Lab",
  "environment": "local",
  "target_identifier": "web-lab",
  "protocol": "http",
  "allowed_ports": [3000],
  "enabled": true
}
```

O campo `target_identifier` será resolvido por configuração interna, não por uma URL livre fornecida pelo frontend.

### 13.1 Política de autorização dos alvos

O backend deverá verificar:

1. Se o ambiente está cadastrado.
2. Se o ambiente está ativo.
3. Se o serviço pertence à rede de laboratório.
4. Se o protocolo está permitido.
5. Se a porta está autorizada.
6. Se a campanha está vinculada ao ambiente.
7. Se o pesquisador possui permissão.
8. Se os limites da campanha não foram excedidos.

Não confie apenas em hostname: DNS rebinding, redirecionamentos HTTP e endereços IPv4/IPv6 alternativos precisam ser considerados.

O cliente HTTP deverá bloquear redirecionamentos para destinos não autorizados, endereços públicos, metadados de cloud e destinos privados que não estejam explicitamente cadastrados. Essa proteção é essencial contra SSRF.

## 14. Ambientes de pesquisa

### 14.1 Laboratório Web

Utilize OWASP Juice Shop:

https://owasp.org/www-project-juice-shop/

O Juice Shop é uma aplicação intencionalmente vulnerável para treinamento e testes. Utilize uma imagem com versão fixada e mantenha o serviço restrito ao laboratório. Não publique suas portas na Internet.

Objetivos de teste:

- Autenticação.
- Gestão de sessões.
- Políticas de bloqueio.
- Tratamento de erros.
- Registros de eventos.

### 14.2 Laboratório de rede

Utilize um container próprio com OpenSSH:

https://www.openssh.com/

Crie contas exclusivamente sintéticas, com permissões mínimas. A primeira versão deverá verificar configurações e comportamento de políticas, sem executar quebra automatizada de credenciais.

### 14.3 Validar isolamento

```powershell
docker compose ps
docker network ls
docker network inspect distributed-authlab_lab_net
```

Os serviços de laboratório deverão permanecer isolados de destinos externos.

---

# PARTE V — MOTORES DE AUDITORIA

## 15. Web Authentication Engine

O motor Web será o primeiro a ser desenvolvido. Sua responsabilidade é observar e analisar o comportamento de autenticação.

### 15.1 Componentes

```text
engines/web/
├── client.py
├── models.py
├── response_parser.py
├── session_manager.py
├── event_collector.py
├── policy_analyzer.py
└── tests/
```

### 15.2 Responsabilidades

**client.py**
- Comunicação HTTP.
- Timeout obrigatório.
- Limite de resposta.
- Validação de destino.
- Tratamento de erros.

**response_parser.py**
- Interpretação de códigos HTTP.
- Leitura controlada de cabeçalhos.
- Identificação de respostas JSON.
- Normalização de erros.

**session_manager.py**
- Gestão de sessões sintéticas.
- Identificação de cookies.
- Expiração.
- Revogação.

**event_collector.py**
- Registro de eventos.
- Timestamp.
- Identificador de campanha.
- Identificador de cliente simulado.

**policy_analyzer.py**
- Análise de respostas.
- Identificação de bloqueios.
- Identificação de rate limits.
- Classificação de evidências.

### 15.3 Modelo de evento

```json
{
  "event_id": "uuid",
  "campaign_id": "uuid",
  "environment_id": "uuid",
  "worker_id": "uuid",
  "simulated_client_id": "uuid",
  "event_type": "authentication_policy_observed",
  "timestamp": "2026-12-26T13:00:00Z",
  "result": "rate_limit_observed",
  "http_status": 429,
  "evidence_id": "uuid"
}
```

Não inclua senhas, cookies completos, tokens ou cabeçalhos de autorização nos eventos.

### 15.4 Critérios de classificação

Não classifique automaticamente qualquer HTTP 429 como uma defesa eficaz. O analisador deverá considerar contexto, resposta, persistência, escopo aparente da limitação, correlação com outros eventos e possíveis falsos positivos.

Resultados possíveis:

```text
PROTECTION_NOT_OBSERVED
PROTECTION_OBSERVED
PROTECTION_INSUFFICIENT
PROTECTION_EFFECTIVE_IN_TEST
INCONCLUSIVE
```

`PROTECTION_EFFECTIVE_IN_TEST` significa somente que a proteção funcionou nos cenários testados. Não é garantia de resistência contra todos os ataques.

## 16. Network Authentication Engine

O motor de rede terá arquitetura de plugins:

```text
engines/network/
├── base.py
├── ssh/
│   ├── adapter.py
│   ├── configuration_analyzer.py
│   └── tests/
├── ftp/
│   ├── adapter.py
│   └── tests/
└── rdp/
    ├── adapter.py
    └── tests/
```

### 16.1 Interface comum

```python
from abc import ABC, abstractmethod


class NetworkAuditAdapter(ABC):

    @abstractmethod
    async def validate_environment(self):
        pass

    @abstractmethod
    async def inspect_configuration(self):
        pass

    @abstractmethod
    async def collect_security_events(self):
        pass

    @abstractmethod
    async def close(self):
        pass
```

A interface permite adicionar protocolos sem acoplar o orquestrador a uma implementação específica.

### 16.2 Ordem de implementação

1. SSH.
2. FTP.
3. RDP.

Comece pelo SSH, que permite estudar autenticação, configuração, logs e políticas de acesso. O adaptador deverá trabalhar com contas sintéticas e configurações conhecidas do laboratório.

## 17. Session & Client Simulator

Esse módulo implementará a hipótese de pesquisa por meio de clientes sintéticos controlados e observáveis.

### 17.1 Estrutura de cliente

```json
{
  "client_id": "uuid",
  "campaign_id": "uuid",
  "session_id": "uuid",
  "device_profile_id": "uuid",
  "origin_profile_id": "lab-client-01",
  "status": "active"
}
```

### 17.2 Propriedades

Cada cliente terá:

- Identificador único.
- Sessão independente.
- Cookie jar próprio.
- Dispositivo simulado.
- Estado de execução.
- Eventos associados.

A origem de cada cliente será rastreável. O recurso não será usado para mascarar ou contornar controles de segurança.

### 17.3 Experimentos

| Experimento | Objetivo |
|---|---|
| Sessão única | Estabelecer comportamento de referência |
| Sessões independentes | Verificar correlação |
| Dispositivos simulados | Verificar reconhecimento de identidade |
| Bloqueio por conta | Avaliar persistência do bloqueio |
| Expiração de sessão | Avaliar revogação |
| CAPTCHA simulado | Avaliar exigência de desafio |

O CAPTCHA será representado por um desafio controlado do laboratório. Não serão implementados solucionadores automáticos nem bypass de CAPTCHA.

## 18. Distributed Lab Orchestrator

O orquestrador organizará e distribuirá experimentos.

### 18.1 Fluxo

```text
Pesquisador
    |
    v
Backend API
    |
    v
Validação de autorização
    |
    v
Campaign Manager
    |
    v
Task Queue
    |
    v
Workers
    |
    v
Lab Environment
    |
    v
Event Collector
    |
    v
Analysis Engine
    |
    v
Reports
```

### 18.2 Estados de campanha

```text
DRAFT
  |
  v
VALIDATING
  |
  v
APPROVED
  |
  v
QUEUED
  |
  v
RUNNING
  |
  +----> COMPLETED
  |
  +----> FAILED
  |
  +----> CANCELLED
```

Cada mudança de estado deverá ser registrada.

### 18.3 Controles obrigatórios

- Limite de workers.
- Limite de CPU.
- Limite de memória.
- Timeout global.
- Timeout por tarefa.
- Número máximo de eventos.
- Tamanho máximo de evidências.
- Cancelamento de tarefas.
- Idempotência.
- Registro de execução.

O frontend não determinará diretamente a quantidade de workers ou o volume de tarefas sem validação e limites no backend.

### 18.4 Comunicação

Os workers receberão tarefas por uma fila Redis.

O backend deverá validar a campanha, registrar a tarefa, publicar uma mensagem, monitorar a execução, receber o resultado e atualizar o estado.

Os workers não terão permissão para criar campanhas ou modificar permissões administrativas.

---

# PARTE VI — CRIPTOGRAFIA E PROTEÇÃO DE DADOS

## 19. Estratégia criptográfica

Não criptografe tudo indiscriminadamente. Identifique quais dados precisam de confidencialidade, quais precisam de integridade e quais não devem ser armazenados.

### 19.1 Classificação dos dados

| Dado | Tratamento |
|---|---|
| Senha administrativa | Hash Argon2id |
| Senha sintética de teste | Segredo descartável, armazenamento mínimo |
| Chave de API | Gerenciador de segredos |
| Token de sessão | Aleatório, armazenado como hash |
| Cookies de laboratório | Armazenamento temporário protegido |
| Dados pessoais | Criptografia autenticada |
| Logs | Redação de informações sensíveis |
| Relatórios | Controle de acesso e criptografia quando necessário |
| Chaves privadas | Fora do banco e fora do frontend |

### 19.2 Algoritmos

| Finalidade | Algoritmo |
|---|---|
| Hash de senha | Argon2id |
| Criptografia de dados | AES-256-GCM |
| Derivação de chave | HKDF-SHA-256 |
| Hash de integridade | SHA-256 |
| Transporte | TLS 1.2+; preferir TLS 1.3 |
| Tokens aleatórios | CSPRNG do sistema operacional |

AES-GCM fornece confidencialidade e autenticação dos dados. Não reutilize o mesmo nonce com a mesma chave.

### 19.3 Envelope encryption

Para dados sensíveis, utilize criptografia por envelope:

```text
Dado original
    |
    v
Data Encryption Key (DEK)
    |
    v
AES-256-GCM
    |
    v
Dado criptografado
    |
    v
DEK protegida por chave mestra
    |
    v
Key Management System
```

A chave mestra não ficará no banco de dados.

Cada registro deverá possuir versão da chave, identificador da chave, nonce, ciphertext, tag de autenticação e metadados necessários para recuperação.

### 19.4 Exemplo de implementação AES-GCM

No backend:

```powershell
uv add cryptography
```

Crie `backend/app/core/crypto.py`:

```python
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class DataCipher:

    def __init__(self, key: bytes):
        if len(key) != 32:
            raise ValueError("A chave deve possuir 32 bytes.")

        self._cipher = AESGCM(key)

    def encrypt(self, plaintext: bytes, context: bytes) -> dict:
        nonce = os.urandom(12)

        ciphertext = self._cipher.encrypt(
            nonce,
            plaintext,
            context,
        )

        return {
            "nonce": nonce,
            "ciphertext": ciphertext,
        }

    def decrypt(
        self,
        nonce: bytes,
        ciphertext: bytes,
        context: bytes,
    ) -> bytes:

        return self._cipher.decrypt(
            nonce,
            ciphertext,
            context,
        )
```

O `context` será um dado de autenticação adicional (AAD), por exemplo, um identificador imutável do registro e sua finalidade.

Esse código é um componente criptográfico de base, não um sistema completo de gerenciamento de chaves.

A implementação de produção deverá adicionar:

- KMS ou Vault.
- Rotação de chaves.
- Versionamento.
- Recuperação segura.
- Auditoria de utilização.
- Proteção contra exposição de exceções.
- Testes de criptografia e adulteração.

### 19.5 Rotação de chaves

A aplicação deverá aceitar versões diferentes de chaves durante a migração.

1. Tornar a nova chave ativa para novas gravações.
2. Manter as chaves antigas disponíveis para leitura.
3. Recriptografar dados antigos em processo controlado.
4. Verificar a integridade.
5. Revogar a chave antiga somente após confirmar a migração.

---

# PARTE VII — OWASP E MITRE ATT&CK

## 20. Matriz de proteção OWASP Top 10 2025

| Categoria | Risco | Controles do AuthLab |
|---|---|---|
| A01 Broken Access Control | Acesso indevido a recursos | RBAC, autorização por objeto, testes IDOR |
| A02 Security Misconfiguration | Configuração insegura | Hardening, revisão Docker, headers |
| A03 Software Supply Chain Failures | Dependências comprometidas | Lockfiles, SBOM, assinatura, SCA |
| A04 Cryptographic Failures | Vazamento de dados | AES-GCM, TLS, Argon2id, KMS |
| A05 Injection | SQL, comandos e outras injeções | ORM, parametrização, validação |
| A06 Insecure Design | Falhas arquiteturais | Threat modeling, ADRs, revisão |
| A07 Authentication Failures | Falhas de autenticação | Sessões seguras, MFA, rate limit |
| A08 Software or Data Integrity Failures | Alteração indevida | Assinaturas, validação de artefatos |
| A09 Security Logging and Alerting Failures | Falta de detecção | Logs estruturados e alertas |
| A10 Mishandling of Exceptional Conditions | Tratamento inadequado de erros | Timeouts, limites, falha segura |

A nomenclatura corresponde à edição 2025. O mapeamento de controles é uma proposta de engenharia para o sistema.

### 20.1 A01 — Broken Access Control

Implementar:

- RBAC.
- Autorização por recurso.
- Verificação de propriedade.
- Princípio do menor privilégio.
- Proteção de rotas administrativas.
- Testes de acesso horizontal e vertical.

Teste obrigatório: um usuário Analyst não poderá executar uma campanha, mesmo enviando manualmente uma requisição à API.

### 20.2 A02 — Security Misconfiguration

Implementar:

- Remover endpoints de debug em produção.
- Desabilitar documentação pública.
- Configurar headers de segurança.
- Restringir CORS.
- Desabilitar serviços desnecessários.
- Executar containers sem root.
- Evitar exposição de portas internas.

### 20.3 A03 — Software Supply Chain Failures

Implementar:

- Dependências fixadas.
- Lockfiles versionados.
- Análise de vulnerabilidades.
- SBOM.
- Verificação de imagens.
- Revisão de atualizações.
- Proveniência dos artefatos.

Ferramentas:

- Syft: https://github.com/anchore/syft
- Grype: https://github.com/anchore/grype
- Dependabot: https://docs.github.com/en/code-security/dependabot

### 20.4 A04 — Cryptographic Failures

Implementar:

- AES-GCM.
- Argon2id.
- TLS.
- Gerenciamento centralizado de chaves.
- Segredos fora do Git.
- Rotação de chaves.
- Eliminação de informações sensíveis dos logs.

### 20.5 A05 — Injection

Implementar:

- Consultas parametrizadas.
- SQLAlchemy ORM.
- Validação com Pydantic.
- Proibição de `eval`.
- Proibição de comandos shell construídos com dados do usuário.
- Sanitização de relatórios.
- Limites de entrada.

### 20.6 A06 — Insecure Design

Implementar:

- Threat modeling.
- Revisões arquiteturais.
- ADRs.
- Análise de abuso.
- Validação dos alvos.
- Isolamento dos workers.
- Limites de execução.
- Aprovação de campanhas.

### 20.7 A07 — Authentication Failures

Implementar:

- Argon2id.
- MFA administrativo.
- Cookies seguros.
- Proteção CSRF.
- Expiração de sessão.
- Bloqueio progressivo.
- Rate limiting.
- Auditoria de login.

### 20.8 A08 — Software or Data Integrity Failures

Implementar:

- Assinatura de releases.
- Verificação de dependências.
- Migrações versionadas.
- Verificação de integridade de relatórios.
- Controle de alterações administrativas.

### 20.9 A09 — Security Logging and Alerting Failures

Implementar:

- Logs estruturados.
- Eventos de autenticação.
- Eventos administrativos.
- Correlação por campanha.
- Alertas.
- Retenção definida.
- Proteção contra alteração dos registros.

### 20.10 A10 — Mishandling of Exceptional Conditions

Implementar:

- Timeouts.
- Limites de memória.
- Limites de tamanho de requisição.
- Circuit breakers.
- Tratamento de falhas de Redis.
- Tratamento de falhas do banco.
- Cancelamento de tarefas.
- Mensagens genéricas ao usuário.

Não prometa cobertura absoluta do Top 10. Cada requisito deverá ter evidência de implementação e testes.

## 21. Mapeamento MITRE ATT&CK

O MITRE ATT&CK será utilizado para orientar cenários de pesquisa e capacidade de detecção.

A primeira referência será T1110 — Brute Force:

- T1110.001 — Password Guessing.
- T1110.002 — Password Cracking.
- T1110.003 — Password Spraying.
- T1110.004 — Credential Stuffing.

Referência: https://attack.mitre.org/techniques/T1110/

### 21.1 Uso defensivo do ATT&CK

| Técnica | Pesquisa defensiva |
|---|---|
| T1110.001 | Identificar padrões de falha de autenticação |
| T1110.002 | Avaliar políticas de armazenamento e resistência de hashes em laboratório |
| T1110.003 | Verificar correlação de eventos entre contas sintéticas |
| T1110.004 | Avaliar mecanismos de detecção de credenciais reutilizadas com dados fictícios |

Crie um campo `attack_mapping` nas descobertas:

```json
{
  "technique_id": "T1110",
  "technique_name": "Brute Force",
  "evidence": "authentication_failure_correlation",
  "confidence": "medium"
}
```

O mapeamento deverá ser revisado e versionado conforme a versão do ATT&CK.

O ATT&CK descreve comportamentos adversários e não é uma certificação de segurança de software.

---

# PARTE VIII — TESTES E QUALIDADE

## 22. Estratégia de testes

Nenhuma funcionalidade será considerada concluída apenas porque funciona manualmente.

| Tipo | Objetivo |
|---|---|
| Unitários | Testar funções isoladas |
| Integração | Testar comunicação entre componentes |
| Contrato | Verificar compatibilidade entre módulos |
| Segurança | Encontrar vulnerabilidades |
| End-to-end | Validar fluxos completos |

### 22.1 Testes unitários

No backend:

```powershell
uv run pytest
```

Com cobertura:

```powershell
uv run pytest --cov=app --cov-report=term-missing
```

Metas iniciais:

- Pelo menos 80% de cobertura geral.
- Pelo menos 90% nos módulos de autorização, criptografia e validação de alvos.
- Testes negativos para operações sensíveis.

Cobertura de código não significa cobertura de segurança. Os testes devem verificar comportamentos e propriedades, não somente executar linhas.

### 22.2 Testes de integração

Verificar:

- API e PostgreSQL.
- API e Redis.
- Backend e workers.
- Workers e ambiente de laboratório.
- Sistema de autenticação.
- Registro de auditoria.

### 22.3 Testes de contrato

Cada módulo deverá possuir contratos documentados.

```text
CampaignService
    create_campaign()
    validate_campaign()
    start_campaign()
    cancel_campaign()

WorkerService
    register_worker()
    heartbeat()
    execute_task()
    report_result()

AnalysisService
    process_event()
    correlate_events()
    create_finding()
```

Mudanças nesses contratos exigirão testes de compatibilidade.

### 22.4 Testes de segurança

Ferramentas recomendadas:

| Ferramenta | Utilização |
|---|---|
| Bandit | Análise estática Python |
| Ruff | Qualidade e problemas de código |
| Semgrep | Regras de segurança |
| pip-audit | Vulnerabilidades Python |
| Gitleaks | Vazamento de segredos |
| Trivy | Análise de containers |
| OWASP ZAP | Testes Web |
| Checkov | Configuração de infraestrutura |

Documentação:

- Bandit: https://bandit.readthedocs.io/
- Semgrep: https://semgrep.dev/docs/
- pip-audit: https://pypi.org/project/pip-audit/
- Gitleaks: https://github.com/gitleaks/gitleaks
- Trivy: https://trivy.dev/
- OWASP ZAP: https://www.zaproxy.org/docs/
- Checkov: https://www.checkov.io/

### 22.5 Executar análise estática

No backend:

```powershell
uv run ruff check .
uv run mypy app
uv run bandit -r app
uv run pip-audit
```

No frontend:

```powershell
npm run lint
npm audit
```

No Docker:

```powershell
docker compose config
```

O resultado de cada análise deverá ser registrado no pipeline de integração contínua.

### 22.6 Testes de segurança obrigatórios

**Autorização**

- Acesso sem autenticação.
- Acesso com usuário sem privilégio.
- Tentativa de acessar recurso de outro usuário.
- Alteração de parâmetros de autorização.
- Tentativa de executar operação administrativa.

**Criptografia**

- Verificação de confidencialidade.
- Verificação de integridade.
- Alteração de ciphertext.
- Nonce incorreto.
- Chave incorreta.
- Rotação de chaves.

**Isolamento**

- Worker tentando acessar destino não cadastrado.
- Worker tentando acessar serviços externos.
- Redirecionamento HTTP para destino proibido.
- Tentativa de ultrapassar os limites de execução.

**Disponibilidade**

- Entrada excessivamente grande.
- Resposta HTTP excessivamente grande.
- Timeout.
- Falha do Redis.
- Falha do PostgreSQL.
- Cancelamento de campanha.
- Worker indisponível.

**Frontend**

- XSS armazenado e refletido.
- CSRF.
- CSP.
- Manipulação de respostas.
- Exposição de informações sensíveis.
- Acesso direto a endpoints administrativos.

## 23. Pipeline CI/CD

Utilize GitHub Actions:

https://docs.github.com/en/actions

Crie `.github/workflows/backend-ci.yml`:

```yaml
name: Backend Security CI

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main, develop]

permissions:
  contents: read

jobs:
  backend:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Install uv
        uses: astral-sh/setup-uv@v5

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install dependencies
        working-directory: backend
        run: uv sync --locked

      - name: Ruff
        working-directory: backend
        run: uv run ruff check .

      - name: Type checking
        working-directory: backend
        run: uv run mypy app

      - name: Bandit
        working-directory: backend
        run: uv run bandit -r app

      - name: Tests
        working-directory: backend
        run: uv run pytest --cov=app --cov-report=term-missing

      - name: Dependency audit
        working-directory: backend
        run: uv run pip-audit
```

Observações:

- Fixe as versões das Actions por SHA de commit verificado antes de usar em produção.
- O pipeline não deve receber segredos de produção em PRs de colaboradores.
- Crie um segundo workflow para o frontend.
- Acrescente Gitleaks, Semgrep, Trivy e análise de IaC.
- Configure proteção de branches.
- Exija revisão de código.
- Bloqueie releases quando existirem vulnerabilidades críticas sem tratamento aprovado.

Um pipeline verde não é prova de que o software é seguro.

## 24. Gestão de vulnerabilidades

Crie `SECURITY.md` com:

- Canal de comunicação de vulnerabilidades.
- Processo de divulgação responsável.
- Prazo de triagem.
- Processo de correção.
- Critérios de severidade.
- Política de versões suportadas.

Adote classificação baseada em CVSS:

https://www.first.org/cvss/

Fluxo de resposta:

```text
Vulnerabilidade identificada
          |
          v
Registro privado
          |
          v
Triagem e classificação
          |
          v
Análise de impacto
          |
          v
Correção
          |
          v
Teste de regressão
          |
          v
Release
          |
          v
Comunicação e documentação
```

Não publique detalhes exploráveis de uma vulnerabilidade ainda não corrigida.

---

# PARTE IX — MONITORAMENTO E AUDITORIA

## 25. Logs estruturados

Utilize Structlog. Cada evento administrativo deverá possuir estrutura semelhante a:

```json
{
  "timestamp": "2026-12-26T13:00:00Z",
  "actor_id": "uuid",
  "action": "campaign.created",
  "resource_id": "uuid",
  "result": "success",
  "correlation_id": "uuid"
}
```

Não armazene:

- Senhas.
- Tokens.
- Cookies completos.
- Chaves criptográficas.
- Conteúdo sensível de requisições.

### 25.1 Eventos obrigatórios

| Evento | Importância |
|---|---|
| Login bem-sucedido | Alta |
| Login recusado | Alta |
| Alteração de privilégio | Crítica |
| Criação de campanha | Alta |
| Execução de campanha | Alta |
| Cancelamento de campanha | Alta |
| Alteração de ambiente | Crítica |
| Exportação de relatório | Alta |
| Alteração de chave | Crítica |

### 25.2 Integridade dos logs

Para registros importantes, pode-se implementar encadeamento de hashes:

```text
HASH(EVENTO 1)
       |
       v
HASH(EVENTO 2 + HASH EVENTO 1)
       |
       v
HASH(EVENTO 3 + HASH EVENTO 2)
```

Isso permite identificar alterações posteriores nos registros. Não substitui armazenamento externo protegido, controle de acesso e backups.

### 25.3 Monitoramento

Na evolução da plataforma, adicione:

- Prometheus: https://prometheus.io/docs/introduction/overview/
- Grafana: https://grafana.com/docs/
- OpenTelemetry: https://opentelemetry.io/docs/

Indicadores:

- Workers ativos.
- Filas pendentes.
- Campanhas em execução.
- Tempo médio de execução.
- Falhas.
- Erros HTTP.
- Uso de memória.
- Uso de CPU.
- Eventos de segurança.

---

# PARTE X — RELATÓRIOS E INTERFACE FINAL

## 26. Reporting Engine

O relatório deverá possuir:

1. Identificação da campanha.
2. Ambiente analisado.
3. Escopo autorizado.
4. Período da auditoria.
5. Motores utilizados.
6. Workers envolvidos.
7. Metodologia.
8. Resultados.
9. Evidências.
10. Limitações.
11. Classificação de riscos.
12. Recomendações.

### 26.1 Classificação de descobertas

| Severidade | Significado |
|---|---|
| Critical | Comprometimento de alto impacto |
| High | Risco elevado |
| Medium | Risco moderado |
| Low | Risco limitado |
| Informational | Observação técnica |

Cada descoberta deverá possuir descrição, evidência, impacto, probabilidade, recomendação, referências e grau de confiança.

Não gere descobertas críticas automaticamente apenas porque um mecanismo não foi observado.

### 26.2 Exportação

Formatos:

- PDF.
- JSON.
- CSV.

Relatórios devem ter acesso restrito e não conter segredos recuperáveis.

---

# PARTE XI — IMPLANTAÇÃO E LIBERAÇÃO

## 27. Ambientes de implantação

Mantenha três ambientes separados:

| Ambiente | Finalidade |
|---|---|
| Development | Desenvolvimento |
| Staging | Homologação |
| Production | Versão estável |

A promoção entre ambientes deverá ocorrer por artefatos imutáveis, testados e identificados por digest.

Não reconstrua uma imagem diferente em produção sem passar novamente pelo processo de verificação.

## 28. Checklist antes da primeira release

- [ ] Autenticação administrativa implementada.
- [ ] MFA para administradores.
- [ ] RBAC implementado no backend.
- [ ] Proteção CSRF.
- [ ] Política de sessão.
- [ ] Criptografia de dados sensíveis.
- [ ] Rotação de chaves.
- [ ] Segredos fora do Git.
- [ ] HTTPS configurado.
- [ ] Isolamento de rede.
- [ ] Workers sem privilégios elevados.
- [ ] Validação de alvos no backend.
- [ ] Proteção SSRF.
- [ ] Limites de execução.
- [ ] Auditoria de operações.
- [ ] Logs sem segredos.
- [ ] Backup testado.
- [ ] Testes automatizados.
- [ ] Análise estática.
- [ ] Análise de dependências.
- [ ] Análise de imagens Docker.
- [ ] Teste de autorização.
- [ ] Teste de recuperação.
- [ ] Documentação atualizada.
- [ ] Plano de resposta a incidentes.

---

# PARTE XII — ORDEM DE DESENVOLVIMENTO E CRITÉRIOS DE CONCLUSÃO

## 29. Cronograma de execução

Estimativa para desenvolvimento individual, com aproximadamente duas horas diárias:

| Fase | Período estimado | Entregas |
|---|---|---|
| 01 — Preparação e arquitetura | Semana 1 | Ambiente, Git, requisitos, ADRs e threat model |
| 02 — Backend e banco | Semanas 2–3 | FastAPI, PostgreSQL, migrations, autenticação e autorização |
| 03 — Frontend | Semana 4 | Dashboard, páginas, comunicação e sessões |
| 04 — Infraestrutura | Semana 5 | Docker, isolamento, serviços e laboratório |
| 05 — Motores de auditoria | Semanas 6–7 | Web Engine e Network Engine |
| 06 — Simulador e orquestrador | Semanas 8–9 | Clientes sintéticos, sessões e workers |
| 07 — Análise e relatórios | Semana 10 | Correlação, findings e exportação |
| 08 — Hardening e release | Semanas 11–12 | Testes, correções, documentação e versão 1.0 |

O prazo é uma estimativa, não uma garantia. A conclusão de todos os módulos e da validação de segurança pode exigir mais tempo.

## 30. Critérios de aceite por versão

| Versão | O que precisa funcionar |
|---|---|
| 0.1 | Backend, frontend e banco funcionando |
| 0.2 | Login, sessões e RBAC |
| 0.3 | Laboratório isolado |
| 0.4 | Web Engine |
| 0.5 | Network Engine |
| 0.6 | Session Simulator |
| 0.7 | Workers e orquestração |
| 0.8 | Analysis Engine |
| 0.9 | Relatórios e monitoramento |
| 1.0 | Hardening, testes e documentação |

### 30.1 Definition of Done

Uma funcionalidade só poderá ser considerada concluída quando:

1. Possuir requisito documentado.
2. Possuir implementação.
3. Possuir testes.
4. Passar pela revisão de código.
5. Não introduzir vulnerabilidades críticas conhecidas.
6. Possuir logs adequados.
7. Ter tratamento de erros.
8. Possuir documentação.
9. Ter critérios de segurança atendidos.
10. Ser aprovada na integração contínua.

---

## 31. Documentação que acompanha o projeto

A documentação é parte do produto, não algo a ser escrito somente no final.

| Arquivo | Conteúdo |
|---|---|
| README.md | Instalação e visão geral |
| ARCHITECTURE.md | Arquitetura técnica |
| THREAT_MODEL.md | Ameaças e mitigação |
| SECURITY_REQUIREMENTS.md | Requisitos de segurança |
| ADR.md | Decisões arquiteturais |
| TEST_STRATEGY.md | Estratégia de testes |
| CONTRIBUTING.md | Processo de contribuição |
| SECURITY.md | Divulgação de vulnerabilidades |
| CHANGELOG.md | Histórico de versões |
| DEPLOYMENT.md | Implantação |
| DISASTER_RECOVERY.md | Recuperação de desastres |
| DATA_RETENTION.md | Retenção e descarte de dados |

Para diagramas, utilize Mermaid:

https://mermaid.js.org/

Diagrama inicial:

```mermaid
flowchart TD
    A[Frontend] --> B[API Gateway]
    B --> C[Authentication]
    C --> D[Authorization]
    D --> E[Campaign Manager]
    E --> F[Redis Queue]
    F --> G[Workers]
    G --> H[Web Engine]
    G --> I[Network Engine]
    H --> J[Lab]
    I --> J
    G --> K[Event Collector]
    K --> L[Analysis Engine]
    L --> M[Reports]
    B --> N[PostgreSQL]
```

---

# PARTE XIII — PRIMEIRA EXECUÇÃO

## 32. Comandos para iniciar o projeto

Depois de completar a configuração inicial e preencher os arquivos necessários, a rotina de desenvolvimento será:

### Terminal 1 — Backend

```powershell
cd distributed-authlab/backend
uv sync --locked
uv run uvicorn app.main:app --reload
```

### Terminal 2 — Frontend

```powershell
cd distributed-authlab/frontend
npm install
npm run dev
```

### Terminal 3 — Infraestrutura

Na raiz:

```powershell
docker compose config
docker compose build
docker compose up -d
docker compose ps
```

### Verificação dos serviços

```powershell
docker compose logs --tail=100
```

Para interromper:

```powershell
docker compose down
```

Não utilize `docker compose down -v` durante o desenvolvimento normal, pois isso remove volumes e pode apagar dados persistentes.

### Observação sobre o Compose

O arquivo apresentado é um esqueleto arquitetural, não uma configuração definitiva. Ainda será necessário implementar Dockerfiles, proxy do frontend, acesso do backend à senha do PostgreSQL, configuração real do Celery e instâncias dos workers. A versão final deverá validar dependências e permissões antes de subir os serviços.

---

# PARTE XIV — MODELO DE TRABALHO INCREMENTAL

## 33. Processo para cada fase

Para evitar gerar muito código com IA sem validar a arquitetura, o desenvolvimento será feito uma fase por vez.

1. Especificar a fase e seus requisitos.
2. Definir arquivos e alterações.
3. Implementar os componentes.
4. Executar no computador.
5. Analisar erros e resultados.
6. Executar os testes.
7. Corrigir o que for necessário.
8. Revisar segurança e documentação.
9. Aprovar a fase antes de avançar.

Isso é especialmente importante nas partes de criptografia, autorização, isolamento e orquestração.

## 34. Primeira entrega: AuthLab v0.1

**Objetivo:** deixar a fundação do projeto funcionando localmente.

Entregáveis:

- Repositório organizado.
- Ambiente Python.
- Backend FastAPI.
- Frontend React.
- PostgreSQL.
- Redis.
- Docker Compose.
- Arquivos de configuração.
- Primeiro pipeline CI.
- Documentação inicial.
- Primeiros testes automatizados.

**Critério de conclusão:** iniciar o sistema localmente, acessar o dashboard, consultar a API e validar a comunicação com banco e Redis, sem expor serviços ou segredos indevidamente.

A recomendação é não começar pelos motores de autenticação ou pelos workers. Comece pela fundação segura: corrigir uma falha arquitetural depois que os motores estiverem prontos será muito mais caro.

---

# 35. Referências oficiais consolidadas

## Engenharia e segurança

- NIST SSDF: https://csrc.nist.gov/pubs/sp/800/218/final
- OWASP ASVS: https://owasp.org/www-project-application-security-verification-standard/
- OWASP Top 10: https://owasp.org/www-project-top-ten/
- OWASP API Security: https://owasp.org/www-project-api-security/
- MITRE ATT&CK: https://attack.mitre.org/
- MITRE T1110: https://attack.mitre.org/techniques/T1110/
- OWASP SAMM: https://owasp.org/www-project-samm/
- SLSA: https://slsa.dev/
- NIST SP 800-57: https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final
- FIRST CVSS: https://www.first.org/cvss/

## Ferramentas e documentação técnica

- WSL: https://learn.microsoft.com/pt-br/windows/wsl/install
- Git: https://git-scm.com/
- Docker: https://docs.docker.com/
- Python: https://www.python.org/
- Node.js: https://nodejs.org/
- FastAPI: https://fastapi.tiangolo.com/
- PostgreSQL: https://www.postgresql.org/docs/
- Redis: https://redis.io/docs/
- React: https://react.dev/
- Vite: https://vite.dev/
- Tailwind CSS: https://tailwindcss.com/docs
- HashiCorp Vault: https://developer.hashicorp.com/vault/docs
- OWASP Juice Shop: https://owasp.org/www-project-juice-shop/
- OpenSSH: https://www.openssh.com/
- GitHub Actions: https://docs.github.com/en/actions
- Bandit: https://bandit.readthedocs.io/
- Semgrep: https://semgrep.dev/docs/
- pip-audit: https://pypi.org/project/pip-audit/
- Gitleaks: https://github.com/gitleaks/gitleaks
- Trivy: https://trivy.dev/
- OWASP ZAP: https://www.zaproxy.org/docs/
- Checkov: https://www.checkov.io/
- Prometheus: https://prometheus.io/docs/introduction/overview/
- Grafana: https://grafana.com/docs/
- OpenTelemetry: https://opentelemetry.io/docs/
- Mermaid: https://mermaid.js.org/

---

## Conclusão

Este documento estabelece o plano mestre do Distributed AuthLab: uma plataforma de pesquisa distribuída, com clientes sintéticos, campanhas controladas, motores de auditoria, análise de evidências e relatórios.

A prioridade é construir uma base segura, auditável e reproduzível. A distribuição de tarefas deve servir à pesquisa em laboratório e à avaliação de controles defensivos, mantendo escopo autorizado, isolamento de rede e rastreabilidade em todas as etapas.

A versão 1.0 somente deverá ser considerada pronta depois que os requisitos de segurança, os testes, a documentação e os critérios de aceite tiverem sido verificados.


---

# CADERNO DE EXECUÇÃO — PROMPTS PROFISSIONAIS PARA O CODEX

Este caderno transforma o plano arquitetural em tarefas executáveis pelo Codex. Cada prompt foi separado para que o desenvolvimento seja incremental, verificável e fácil de revisar.

## Como utilizar

1. Abra o repositório `distributed-authlab` no Codex.
2. Execute os prompts na ordem apresentada. Não envie todos de uma vez.
3. Ao iniciar cada prompt, permita que o Codex leia os arquivos existentes e o histórico Git relevante.
4. Exija que o Codex implemente, teste e documente a etapa. Não aceite apenas um plano ou arquivos vazios.
5. Revise o resumo, os testes e o diff antes de avançar.
6. Se uma etapa falhar, peça correção dentro da mesma etapa. Não avance com testes quebrados.
7. Faça um commit após cada etapa aprovada.

### Regras permanentes para todos os prompts

- O documento mestre é a especificação funcional e arquitetural. Preserve seus objetivos, nomenclaturas e limites.
- Trabalhe somente no repositório aberto. Não apague, substitua ou reformate arquivos sem necessidade.
- Antes de alterar código, inspecione a estrutura, leia os arquivos relacionados e identifique o que já existe.
- Não invente funcionalidades fora do escopo. Quando houver ambiguidade ou conflito, explique e proponha a menor decisão segura antes de implementá-la.
- Prefira versões estáveis e compatíveis. Fixe dependências e imagens; não use `latest`.
- Nunca coloque segredos, credenciais, tokens ou dados reais nos arquivos, testes, logs ou commits.
- Não implemente força bruta, credential stuffing, password spraying, rotação de proxies, evasão de rate limit, bypass ou resolução automática de CAPTCHA, ocultação de origem ou execução contra alvos arbitrários.
- Toda comunicação de auditoria deve ficar limitada a serviços sintéticos e alvos cadastrados explicitamente no laboratório.
- Não confie em validações do frontend. Toda regra de autorização, escopo, limite e segurança deve ser aplicada no backend.
- Inclua testes positivos, negativos, de abuso e de regressão para toda funcionalidade sensível.
- Não declare uma tarefa concluída se testes relevantes não foram executados. Informe claramente qualquer limitação ambiental.
- Ao finalizar, apresente: resumo do que foi implementado, arquivos alterados, decisões técnicas, comandos executados, resultados dos testes, riscos remanescentes e próximo passo recomendado.

---

## FASE 0 — Preparação e auditoria inicial

### PROMPT 00 — Ler o plano e preparar o repositório

```text
Atue como Principal Software Engineer, arquiteto de sistemas distribuídos e especialista em AppSec. Você está trabalhando no projeto Distributed AuthLab, uma plataforma defensiva para pesquisa de autenticação exclusivamente em laboratório próprio, sintético ou formalmente autorizado.

Sua primeira tarefa é preparar o repositório sem implementar funcionalidades de negócio.

1. Leia integralmente o arquivo Distributed_AuthLab_Plano_Mestre.md (ou o documento mestre equivalente presente no repositório).
2. Inspecione a estrutura atual, arquivos, dependências, Git status e configurações existentes.
3. Compare o estado real do repositório com as Partes I a XIV do plano.
4. Identifique inconsistências, comandos incompatíveis, dependências ausentes, riscos de segurança e decisões ainda não definidas.
5. Não sobrescreva trabalho existente e não remova arquivos sem justificativa.
6. Crie ou atualize docs/IMPLEMENTATION_STATUS.md com fases, tarefas, estado, dependências e critérios objetivos de aceite.
7. Crie docs/ARCHITECTURE.md, docs/THREAT_MODEL.md, docs/SECURITY_REQUIREMENTS.md, docs/ADR.md e docs/TEST_STRATEGY.md com conteúdo inicial coerente com o plano. Não invente decisões como se já tivessem sido aprovadas: marque-as como propostas quando necessário.
8. Confirme que .gitignore protege arquivos de ambiente, chaves, certificados, banco, caches, builds e segredos.
9. Não crie ainda a aplicação completa. Faça somente a preparação documental e correções mínimas indispensáveis.
10. Execute verificações disponíveis e informe limitações.

Critérios de aceite:
- O plano foi lido e mapeado.
- O estado real do repositório está documentado.
- Não há segredos adicionados.
- As decisões pendentes estão explícitas.
- O diff é pequeno, coerente e revisável.

Ao concluir, apresente o relatório de auditoria e indique exatamente qual prompt deve ser executado em seguida.
```

## FASE 1 — Fundação do repositório e ambiente

### PROMPT 01 — Estrutura, Git e arquivos de proteção

```text
Atue como engenheiro de plataforma sênior. Implemente a fundação do repositório Distributed AuthLab conforme as seções 5, 5.1 e 5.2 do plano mestre.

Antes de codificar, inspecione o repositório e preserve tudo que já estiver correto.

Implemente:
- Estrutura backend/, frontend/, lab/, infrastructure/, docs/, scripts/, security/ e .github/workflows/.
- README.md com visão geral, pré-requisitos e instruções reais de execução.
- SECURITY.md, CONTRIBUTING.md e CHANGELOG.md.
- Documentos arquiteturais previstos no plano, sem duplicar documentos já existentes.
- .gitignore e .dockerignore completos para Python, Node, Docker, IDE, caches, builds, bancos, logs e segredos.
- Convenção de branches e orientações de commits.
- Arquivos .env.example somente com nomes de variáveis e valores demonstrativos não secretos, se forem necessários.

Requisitos:
- Não inicialize aplicações ou dependências que pertencem a prompts posteriores.
- Nunca gere credenciais reais.
- Garanta que secrets/, .env, chaves privadas, certificados e dumps não sejam versionados.
- Evite criar arquivos vazios sem propósito.
- Atualize docs/IMPLEMENTATION_STATUS.md.

Valide a estrutura, revise o Git status e execute verificações possíveis. Corrija problemas encontrados. Entregue resumo, árvore de diretórios e comandos para validar.
```

### PROMPT 02 — Backend FastAPI e qualidade Python

```text
Atue como Staff Backend Engineer especialista em Python 3.12+, FastAPI e engenharia segura. Implemente a fundação do backend conforme as seções 6 e 7 do plano mestre.

Primeiro inspecione o conteúdo atual de backend/ e preserve implementações válidas.

Implemente uma aplicação FastAPI organizada por camadas:
- app/main.py como ponto de entrada.
- app/api/ para roteadores.
- app/core/ para configuração, logging e dependências globais.
- app/models/, app/schemas/, app/services/ e app/audit/.
- app/engines/, app/orchestrator/, app/workers/, app/analyzers/ e app/reporting/ somente com módulos iniciais úteis, sem lógica fictícia.
- tests/ com testes unitários e de integração básicos.
- pyproject.toml com dependências de runtime e desenvolvimento compatíveis.
- uv.lock atualizado e versionado.

Use FastAPI, Pydantic Settings, SQLAlchemy async, asyncpg, Alembic, Redis/Celery quando aplicável, structlog, cryptography e Argon2. Evite adicionar dependências sem uso justificado.

Implemente:
- GET /health/live sem dependência de serviços externos.
- GET /health/ready verificando dependências reais com timeout e resposta segura.
- Configuração por variáveis de ambiente, com validação fail-closed.
- Tratamento global de exceções sem revelar stack traces ao cliente.
- CORS restritivo por configuração.
- Prefixo /api para rotas de negócio.
- OpenAPI habilitado apenas em desenvolvimento ou protegido/desabilitado conforme ambiente.
- Ruff, mypy, pytest, pytest-asyncio, pytest-cov e Bandit configurados.

Não implemente ainda login, campanhas ou motores. Não use valores secretos padrão. A aplicação não pode iniciar silenciosamente com configuração de produção incompleta.

Critérios:
- Inicialização local documentada.
- Testes de health e configuração aprovados.
- Tipagem e lint aprovados.
- Dependências fixadas no lockfile.
- Nenhum segredo no código.

Execute os testes e corrija as falhas antes de concluir.
```

### PROMPT 03 — Configuração e gestão de segredos

```text
Atue como especialista em segurança de aplicações e gestão de segredos. Implemente integralmente a seção 8 do plano mestre no backend existente.

Crie uma camada de configuração tipada com Pydantic Settings, separando desenvolvimento, testes, laboratório, staging e produção.

Requisitos:
- Validar variáveis obrigatórias conforme o ambiente.
- Não fornecer senhas, chaves ou tokens padrão.
- Não carregar segredos do frontend nem de variáveis VITE_*.
- Suportar injeção de segredos pelo ambiente ou arquivos montados em runtime, sem registrar valores.
- Separar credenciais por ambiente.
- Redigir valores sensíveis em logs, erros e diagnósticos.
- Validar URLs de banco e Redis sem expor credenciais.
- Documentar integração futura com Vault ou Docker Secrets.
- Criar .env.example sem valores secretos.
- Garantir que configuração inválida em produção impeça a inicialização.

Crie testes para variáveis ausentes, valores inválidos, ambientes distintos e tentativa de exposição em logs. Não implemente um gerenciador de segredos caseiro.

Atualize docs/DEPLOYMENT.md e docs/SECURITY_REQUIREMENTS.md. Execute lint, type checking e testes.
```

## FASE 2 — Persistência, identidade e autorização

### PROMPT 04 — PostgreSQL, SQLAlchemy e Alembic

```text
Atue como arquiteto de dados e Backend Engineer sênior. Implemente a seção 9 do plano mestre com PostgreSQL, SQLAlchemy 2.x assíncrono e Alembic.

Antes de criar tabelas, defina e documente o modelo relacional e seus relacionamentos. Implemente entidades e migrations para:
users, roles, permissions, user_roles, environments, targets, campaigns, campaign_tasks, workers, synthetic_accounts, simulated_sessions, test_events, findings, evidence, reports, audit_logs e encryption_key_versions.

Requisitos:
- UUIDs para identificadores públicos.
- Chaves estrangeiras e regras de integridade.
- Índices para filtros e consultas frequentes.
- Datas em UTC e tipos adequados.
- Restrições únicas e checks quando aplicáveis.
- Consultas parametrizadas via SQLAlchemy.
- Separação entre models, schemas, repositories e services.
- Paginação para listagens.
- Transações explícitas nas operações que alteram múltiplas entidades.
- Nenhuma senha ou token em texto puro.
- Isolamento de dados por autorização no serviço, não apenas por filtros do frontend.
- Migrations revisáveis e reversíveis quando possível.

Não crie uma migration destrutiva automática. Gere a migration inicial, revise-a e teste upgrade e downgrade em banco descartável. Não aplique migrations destrutivas em banco com dados existentes.

Crie testes de integridade, relacionamentos, constraints, transações e consultas. Documente como iniciar PostgreSQL e executar migrations.
```

### PROMPT 05 — Autenticação, sessões, MFA e RBAC

```text
Atue como especialista sênior em IAM, OWASP ASVS e segurança de aplicações. Implemente as seções 10 e 10.1 do plano mestre.

Implemente autenticação administrativa segura com:
- Hash de senha Argon2id usando parâmetros atuais e configuráveis.
- Login e logout.
- Sessões opacas, aleatórias e geradas por CSPRNG.
- Armazenamento no servidor apenas de hash/identificador derivado da sessão.
- Cookies HttpOnly, Secure em HTTPS e SameSite adequado.
- Rotação de sessão após login e alteração de privilégio.
- Expiração absoluta e por inatividade.
- Revogação de sessões.
- Proteção CSRF em operações que alteram estado.
- Rate limiting de login e recuperação, sem revelar se uma conta existe.
- MFA TOTP para administradores, com armazenamento protegido dos segredos e códigos de recuperação de uso único.
- Fluxo seguro de recuperação de acesso, sem endpoints que revelem tokens.
- Auditoria de login, logout, falhas, MFA e alterações de privilégios.

Implemente RBAC no backend com os perfis Administrator, Researcher, Analyst e Auditor e permissões explícitas. A autorização deve ser verificada em cada endpoint e em cada acesso a recurso. Evite confiar em role enviada pelo cliente.

Não armazene tokens de sessão no localStorage. Não implemente JWT de longa duração. Não crie usuário administrador com senha fixa. Se for necessário bootstrap inicial, faça por comando administrativo seguro, documentado e que exija segredo fornecido fora do código.

Crie testes negativos abrangentes: sem sessão, sessão expirada, sessão revogada, CSRF ausente/inválido, usuário sem permissão, IDOR, elevação de privilégio, MFA inválido e reutilização de código de recuperação.

Atualize threat model e documentação. Execute toda a suíte de testes.
```

## FASE 3 — Frontend

### PROMPT 06 — Aplicação React, TypeScript e design system

```text
Atue como Principal Frontend Engineer e especialista em UX para plataformas técnicas de cibersegurança. Implemente a seção 11 e suas subseções do plano mestre.

Inspecione primeiro a aplicação existente. Utilize React, TypeScript e Vite, com React Router, TanStack Query, React Hook Form, Zod, Recharts, Lucide e Tailwind CSS se já aprovados no projeto.

Crie uma interface profissional, consistente, responsiva e acessível para o Distributed AuthLab. A aparência deve transmitir uma plataforma técnica de laboratório e observabilidade, com hierarquia visual clara, boa densidade de informação e estados vazios/erro/carregamento bem desenhados. Evite elementos decorativos que prejudiquem a leitura.

Estruture:
- app/
- components/
- layouts/
- pages/
- services/
- hooks/
- schemas/
- types/
- styles/

Implemente layout autenticado, layout público, navegação lateral, cabeçalho, breadcrumbs, componentes de tabela, filtros, paginação, cards de métricas, gráficos, formulários e notificações acessíveis.

Prepare páginas para Login, Dashboard, Environments, Targets, Campaigns, Workers, Analysis, Findings e Reports. Se uma API ainda não existir, use estados vazios tipados; não invente dados de produção nem simule sucesso.

Segurança:
- Não guardar tokens em localStorage/sessionStorage.
- Usar cookies de sessão e credentials apropriadas.
- Não usar dangerouslySetInnerHTML com dados externos.
- Validar formulários com Zod para UX, sabendo que o backend revalida tudo.
- Não expor segredos em variáveis Vite.
- Tratar 401, 403, 404, 409, 422 e 500 adequadamente.
- Não mostrar detalhes internos de exceções.

Crie testes de componentes e fluxos principais, verifique acessibilidade básica, responsividade, lint e build. Documente decisões visuais e execução.
```

### PROMPT 07 — Cliente de API e integração de autenticação

```text
Atue como Frontend Platform Engineer. Implemente a seção 11.3 e integre o frontend aos endpoints reais do backend.

Crie um cliente HTTP tipado e centralizado com:
- Base URL configurável sem segredo.
- credentials: same-origin ou configuração segura equivalente.
- Tratamento consistente de respostas e erros.
- Timeout/AbortController.
- Serialização JSON segura.
- Suporte a CSRF conforme o mecanismo implementado no backend.
- Tipos de request/response.
- Tratamento de sessão expirada.
- Nenhum token sensível persistido no navegador.

Integre login, logout, consulta da sessão atual e proteção de rotas. O estado visual de autenticação não substitui autorização do servidor. Para 403, exiba acesso negado; para 401, conduza ao login sem loops.

Não duplique lógica de requisição por página. Use TanStack Query para cache e invalidação, sem armazenar dados sensíveis além do necessário.

Crie testes de sucesso, falha de rede, timeout, 401, 403, CSRF e sessão expirada. Valide lint, typecheck e build.
```

## FASE 4 — Infraestrutura e laboratório isolado

### PROMPT 08 — Dockerfiles, Compose e hardening de containers

```text
Atue como Platform/SRE Engineer e especialista em Docker Security. Implemente as seções 12 a 12.4 do plano mestre.

Inspecione as aplicações reais antes de escrever Dockerfiles. Crie imagens para backend e frontend adequadas ao projeto, com multi-stage build quando fizer sentido, dependências fixadas, usuário não root, filesystem read-only sempre que possível, healthchecks, sinais de encerramento corretos e imagem mínima.

Implemente docker-compose.yml funcional para desenvolvimento com PostgreSQL, Redis, backend, frontend e worker. Configure:
- control_net e lab_net separadas.
- lab_net interna.
- Volumes persistentes somente para dados necessários.
- Secrets por arquivo montado, sem valores no YAML.
- Portas de host vinculadas a 127.0.0.1 no ambiente local.
- Healthchecks e depends_on com condições.
- Limites de CPU/memória compatíveis com Compose.
- no-new-privileges e remoção de capabilities desnecessárias.
- read_only e tmpfs quando compatíveis.
- Nenhum Docker socket dentro dos containers.
- Nenhuma porta de banco/Redis exposta publicamente.

Corrija a conexão PostgreSQL para consumir a senha de forma segura, sem colocar senha na URL em logs ou ambiente visível desnecessariamente. Confirme que o frontend consegue acessar a API por proxy/reverse proxy corretamente.

Não use latest. Use versões estáveis fixadas e explique a estratégia de atualização. Não declare a configuração adequada para produção sem hardening adicional.

Valide docker compose config, build, startup, healthchecks, logs e persistência. Teste também que o laboratório não possui rota externa.
```

### PROMPT 09 — Alvos autorizados, proteção SSRF e laboratórios

```text
Atue como especialista em segurança de redes, SSRF e isolamento de ambientes. Implemente as seções 13 e 14 do plano mestre.

Implemente cadastro administrativo de ambientes e alvos com identificadores internos. O usuário não poderá fornecer uma URL arbitrária para execução. O alvo será resolvido exclusivamente por configuração previamente cadastrada e aprovada.

No backend, valide:
- Ambiente cadastrado e ativo.
- Alvo associado ao ambiente.
- Protocolo e porta permitidos.
- Permissão do usuário.
- Campanha autorizada para aquele alvo.
- Limites e estado do laboratório.
- Endereço IP resolvido e destino efetivo.
- Bloqueio de destinos públicos, loopback, link-local, metadados cloud e redes não autorizadas.
- Tratamento de IPv4, IPv6, DNS rebinding e mudanças de resolução.
- Redirecionamentos HTTP desabilitados por padrão; se habilitados em cenário controlado, revalidar cada destino e cada salto.

Implemente um resolvedor de identificadores de alvo que use allowlist fechada. Não aceite hostname/URL livre em tarefas de worker.

Prepare o OWASP Juice Shop e um serviço OpenSSH sintético em containers restritos, sem publicação externa. Use versões/imagens fixadas e contas fictícias. Não implemente quebra de credenciais.

Crie testes de SSRF, DNS rebinding simulado, redirect para destino proibido, porta não autorizada, alvo desativado, usuário sem permissão e isolamento de rede. Documente claramente o modelo de autorização e os limites do laboratório.
```

## FASE 5 — Motores de auditoria defensiva

### PROMPT 10 — Web Authentication Engine

```text
Atue como Security Research Engineer e Python Backend Architect. Implemente a seção 15 do plano mestre como um motor de observação defensiva, restrito aos alvos internos cadastrados.

Crie os componentes:
- engines/web/client.py
- models.py
- response_parser.py
- session_manager.py
- event_collector.py
- policy_analyzer.py
- testes correspondentes.

Requisitos:
- Cliente HTTP assíncrono com timeout obrigatório, limite de bytes, limite de redirects (zero por padrão), validação de destino integrada e encerramento correto.
- Não permitir URL arbitrária nem alterar a origem para evitar controles.
- Parser que normalize status HTTP, cabeçalhos permitidos e respostas JSON sem armazenar dados sensíveis.
- Gerenciador de sessões sintéticas com cookie jar isolado por cliente, expiração e revogação.
- Coletor com IDs de campanha, ambiente, worker e cliente sintético, timestamp UTC e correlação.
- Redação de cookies, Authorization, senhas, tokens e dados pessoais antes de persistir evidências.
- Analisador que classifique evidências com confiança e explicação, sem concluir eficácia apenas por status 429.
- Limites rígidos de taxa e volume definidos no backend e no ambiente de laboratório.

O motor deve apenas observar respostas e executar cenários benignos e predefinidos em aplicações de laboratório. Não implemente listas de senhas, tentativa automatizada de credenciais, password spraying, credential stuffing, rotação de origem, bypass de CAPTCHA ou evasão de bloqueios.

Implemente os estados PROTECTION_NOT_OBSERVED, PROTECTION_OBSERVED, PROTECTION_INSUFFICIENT, PROTECTION_EFFECTIVE_IN_TEST e INCONCLUSIVE. Cada resultado deve registrar evidências e limitações.

Crie testes unitários e de integração com servidor HTTP local controlado, incluindo timeout, resposta gigante, redirect proibido, 429, sessão expirada, dados sensíveis e falso positivo. Execute toda a suíte.
```

### PROMPT 11 — Network Authentication Engine

```text
Atue como engenheiro de segurança de redes e arquiteto de plugins Python. Implemente a seção 16 do plano mestre.

Crie uma interface assíncrona NetworkAuditAdapter com métodos validate_environment, inspect_configuration, collect_security_events e close, usando tipos de retorno explícitos, erros de domínio e contratos documentados.

Implemente primeiro o adaptador SSH para inspeção de configuração e coleta de eventos de um serviço OpenSSH do laboratório. Use contas sintéticas e configurações previamente conhecidas. Não execute tentativas automatizadas de senha, enumeração de credenciais, brute force ou bypass.

Prepare a arquitetura para adaptadores FTP e RDP, mas não crie conectores funcionais vazios. Cada protocolo futuro deve ter requisitos, ameaça e critérios de aceite documentados antes de implementação.

Requisitos:
- Escopo limitado a alvos cadastrados.
- Timeout, limite de resposta e encerramento de conexão.
- Credenciais de laboratório carregadas de secret store e nunca registradas.
- Validação de certificado/host key conforme o cenário.
- Coleta mínima e sanitizada de evidências.
- Erros tipados e logs estruturados.
- Interface desacoplada do banco e do orquestrador.

Crie testes com servidor SSH de laboratório, configuração inválida, alvo não autorizado, timeout e falha de autenticação esperada sem repetição automatizada. Atualize documentação e execute lint, typecheck e testes.
```

### PROMPT 12 — Session & Client Simulator

```text
Atue como especialista em sistemas distribuídos e simulação controlada. Implemente a seção 17 do plano mestre.

Crie o simulador de clientes sintéticos com:
- client_id e session_id UUID.
- campaign_id associado.
- device_profile_id e origin_profile_id descritivos e rastreáveis.
- cookie jar independente.
- estado ativo, expirado ou revogado.
- timestamps de criação, última atividade e expiração.
- eventos correlacionados.
- limites de quantidade por campanha.

Os perfis são identidades sintéticas para reproduzir cenários de laboratório, não para mascarar origem, personificar usuários reais ou contornar mecanismos de detecção. Não implemente spoofing de IP, proxy rotation, fingerprint evasion ou manipulação de cabeçalhos para escapar de controles.

Implemente cenários:
1. Sessão única de referência.
2. Sessões independentes.
3. Perfis de dispositivo sintéticos.
4. Persistência e expiração de sessão.
5. Revogação.
6. Desafio CAPTCHA simulado dentro do próprio laboratório.

O CAPTCHA deve ser um fluxo de desafio controlado, sem integração com solucionadores ou bypass.

Crie APIs/services, schemas, persistência e testes de isolamento entre sessões, expiração, revogação, limites, concorrência e autorização. Não confie em IDs enviados pelo cliente sem validar propriedade e campanha.
```

### PROMPT 13 — Distributed Lab Orchestrator e workers

```text
Atue como arquiteto de sistemas distribuídos, especialista em Celery/Redis e segurança de execução. Implemente a seção 18 do plano mestre.

Implemente Campaign Manager, fila de tarefas, workers, estados de campanha e comunicação de resultados.

Fluxo obrigatório:
pesquisador autenticado -> validação de RBAC -> validação de ambiente/alvo -> validação de limites -> criação transacional da campanha/tarefa -> fila -> worker -> execução de cenário permitido -> coleta de eventos -> análise -> atualização de estado.

Estados:
DRAFT, VALIDATING, APPROVED, QUEUED, RUNNING, COMPLETED, FAILED e CANCELLED, com transições permitidas explicitamente modeladas. Registre cada transição com ator/sistema, timestamp e correlation_id.

Requisitos:
- Idempotência de submissão e execução.
- Retry limitado e somente para falhas transitórias seguras.
- Timeout por tarefa e global.
- Cancelamento cooperativo.
- Limite de workers, CPU, memória, eventos e tamanho de evidência.
- Heartbeat e detecção de worker indisponível.
- Mensagens validadas por schema e versionadas.
- Workers com privilégio mínimo e sem acesso administrativo.
- Worker não pode criar campanhas, alterar RBAC ou cadastrar alvos.
- Nenhuma URL ou comando arbitrário vindo da fila.
- Resultados sanitizados e correlacionados.
- Falha segura quando autorização, fila ou dependência crítica não puder ser validada.

Não implemente distribuição de tentativas de credenciais nem execução contra alvos externos. A distribuição serve somente para paralelizar processamento e cenários benignos no laboratório isolado.

Crie testes para concorrência, duplicidade, retry, cancelamento, falha de worker, transição inválida, campanha não autorizada e limite excedido. Valide integração real com Redis e worker em ambiente de teste.
```

## FASE 6 — Criptografia e segurança aplicada

### PROMPT 14 — Criptografia, envelope encryption e rotação

```text
Atue como Cryptography Engineer e especialista em NIST SP 800-57. Implemente a seção 19 do plano mestre.

Primeiro faça revisão criptográfica do que já existe. Não invente algoritmos nem protocolos próprios.

Implemente:
- Argon2id para senhas administrativas.
- AES-256-GCM para dados que realmente necessitem confidencialidade.
- Nonce aleatório de 96 bits por operação, nunca reutilizado com a mesma chave.
- AAD vinculada ao contexto/identidade do registro.
- Identificador e versão da chave em cada envelope criptográfico.
- Envelope encryption com DEK protegida por chave mestra externa ao banco.
- Interface de KeyProvider para integração com Vault ou secret store.
- Rotação de chaves com suporte a versões antigas durante migração controlada.
- Logs sem material criptográfico.
- Erros de descriptografia genéricos para o usuário.

Não armazene chave mestra no banco, no frontend, no Git, em imagem Docker ou em logs. Não crie fallback para chave fixa. Em produção, falha de acesso ao provedor de chaves deve impedir operação sensível.

Crie testes de round-trip, alteração de ciphertext, nonce, AAD, chave incorreta, versão desconhecida, rotação, dados corrompidos e concorrência. Documente geração, backup, rotação, revogação e recuperação de chaves. Solicite revisão cuidadosa dos parâmetros e da API antes de marcar concluído.
```

### PROMPT 15 — Controles OWASP e mapeamento MITRE ATT&CK

```text
Atue como Application Security Architect. Implemente as seções 20 e 21 do plano mestre como controles verificáveis no código e na documentação.

Para cada risco OWASP listado no plano, faça:
1. Identificar superfícies afetadas.
2. Mapear controle implementado.
3. Criar teste automatizado correspondente.
4. Registrar evidência e limitações.
5. Atualizar matriz de rastreabilidade.

Cubra especialmente:
- Broken Access Control e IDOR.
- Security Misconfiguration.
- Supply chain.
- Cryptographic Failures.
- Injection.
- Insecure Design.
- Authentication Failures.
- Software/Data Integrity.
- Security Logging and Alerting.
- Exceptional Conditions.

Implemente mapeamento MITRE ATT&CK somente para classificação defensiva de evidências e cenários. Use IDs e nomes versionados, começando pela família T1110 conforme o plano, sem implementar as técnicas ofensivas. Não afirme que o produto está certificado ou totalmente coberto pelo OWASP/ATT&CK.

Crie docs/OWASP_TRACEABILITY.md e docs/ATTACK_MAPPING.md. Os mapeamentos devem incluir referência, versão/data de revisão, evidência, confiança e responsável pela validação.

Execute testes de autorização, configuração, criptografia, SSRF, logs e falhas. Liste controles não implementados e riscos residuais sem ocultá-los.
```

## FASE 7 — Testes, CI/CD e gestão de vulnerabilidades

### PROMPT 16 — Estratégia de testes e automação de segurança

```text
Atue como Quality Engineering Lead e Product Security Engineer. Implemente as seções 22 a 22.6 do plano mestre.

Revise os testes existentes e crie uma estratégia automatizada em camadas:
- Unitários.
- Integração com PostgreSQL e Redis.
- Contrato entre serviços e workers.
- End-to-end dos fluxos principais.
- Segurança e abuso.
- Regressão.

Configure pytest, cobertura, Ruff, mypy, Bandit, pip-audit, Semgrep, Gitleaks, Trivy, OWASP ZAP e Checkov conforme aplicabilidade. Não instale ou execute ferramentas desnecessárias sem justificar.

Metas iniciais:
- 80% de cobertura geral.
- 90% nos módulos críticos de autorização, criptografia e validação de alvos.
Essas metas não substituem testes de propriedades de segurança.

Inclua testes negativos:
- Autenticação e autorização.
- IDOR e elevação de privilégio.
- CSRF e sessão.
- Criptografia e rotação.
- SSRF, redirect e DNS.
- Limites de tamanho, CPU, memória e tempo.
- Falhas de banco/Redis.
- Cancelamento e idempotência.
- XSS, CSP e sanitização de relatórios.
- Redação de segredos em logs.

Use dados inteiramente sintéticos. Testes dinâmicos devem atingir somente aplicações locais deliberadamente vulneráveis e autorizadas.

Crie comandos reproduzíveis, fixtures isoladas e documentação de execução. Corrija testes instáveis e não reduza cobertura para mascarar falhas. Informe dependências de ferramentas externas que não puderam ser executadas.
```

### PROMPT 17 — GitHub Actions CI/CD

```text
Atue como DevSecOps Engineer. Implemente a seção 23 do plano mestre.

Crie workflows separados para backend, frontend, análise de segredos, dependências, containers e infraestrutura, reutilizando jobs quando fizer sentido.

Requisitos:
- Disparar em pull requests e branches protegidas.
- Permissões mínimas por workflow/job.
- Actions fixadas por SHA de commit verificado, com comentário da versão correspondente.
- Instalação reproduzível com lockfiles.
- Lint, typecheck, testes e cobertura.
- Auditoria de dependências.
- Gitleaks e Semgrep.
- Build e scan de imagens com Trivy.
- Validação de Compose/IaC com ferramentas apropriadas.
- Artefatos e relatórios sem segredos.
- Nenhum segredo de produção disponível em pull requests de forks.
- Não executar deploy de produção automaticamente sem gates e aprovação.
- Cache sem comprometer integridade de dependências.

Não copie cegamente versões de Actions do plano antigo: valide as versões atuais e fixe SHA real. Não invente SHA.

Documente branch protection, revisão obrigatória e política de falhas. Valide sintaxe dos workflows e, quando possível, execute-os localmente ou no CI. Explique quais verificações exigem GitHub.
```

### PROMPT 18 — Processo de vulnerabilidades e resposta

```text
Atue como Product Security Incident Response Lead. Implemente a seção 24 do plano mestre.

Crie ou complete SECURITY.md com:
- Escopo de segurança.
- Como reportar vulnerabilidades de forma privada.
- Informações mínimas para triagem.
- Política de divulgação coordenada.
- Classificação de severidade baseada em CVSS.
- Processo de confirmação, correção, teste, release e comunicação.
- Política de versões suportadas.
- Prazo de resposta como objetivo operacional, sem prometer SLA inexistente.

Crie templates para registro privado, triagem, análise de impacto, correção e lições aprendidas. Não inclua detalhes exploráveis de vulnerabilidades reais não corrigidas em documentação pública.

Implemente dependabot/renovate somente se compatível com a estratégia do repositório. Documente como tratar falso positivo e exceções temporárias, com justificativa, responsável e prazo de expiração.

Valide links, consistência com o restante do projeto e ausência de segredos.
```

## FASE 8 — Observabilidade, relatórios e produto final

### PROMPT 19 — Logging, auditoria e monitoramento

```text
Atue como SRE e especialista em Security Monitoring. Implemente a seção 25 do plano mestre.

Padronize logs estruturados com structlog e correlation_id/trace_id. Inclua eventos de autenticação, autorização, alterações administrativas, ambientes, alvos, campanhas, workers, exportações e operações criptográficas.

Requisitos:
- Nunca registrar senha, token, cookie completo, chave, Authorization ou payload sensível.
- Sanitização centralizada e testada.
- Níveis e campos consistentes.
- Timestamp UTC.
- Correlação entre API, fila e worker.
- Auditoria persistente para ações críticas.
- Controle de acesso à consulta de auditoria.
- Política de retenção e descarte.
- Tratamento de falha no mecanismo de logs sem permitir operação sensível silenciosa.
- Encadeamento de hashes somente como controle adicional, sem alegar imutabilidade absoluta.

Prepare métricas e integração futura com Prometheus, Grafana e OpenTelemetry. Exponha apenas métricas não sensíveis e proteja endpoints administrativos.

Crie testes que provem que valores secretos não aparecem em logs e que ações críticas geram registros. Documente alertas, painéis e limitações operacionais.
```

### PROMPT 20 — Reporting Engine e exportações

```text
Atue como engenheiro de produto de segurança e especialista em geração de relatórios. Implemente a seção 26 do plano mestre.

Crie Reporting Engine com:
- Identificação e resumo da campanha.
- Ambiente e escopo autorizado.
- Período, metodologia e motores utilizados.
- Workers envolvidos.
- Resultados e classificação.
- Evidências sanitizadas.
- Limitações do teste.
- Recomendações.
- Referências e grau de confiança.

Implemente severidades Critical, High, Medium, Low e Informational com critérios documentados. Não atribua severidade crítica automaticamente pela ausência de uma defesa. Toda descoberta deve conter justificativa, evidência, impacto, probabilidade, confiança e recomendação.

Exporte PDF, JSON e CSV. Proteja endpoints e arquivos exportados por autorização no backend. Evite injeção de fórmulas em CSV, HTML não sanitizado e conteúdo ativo em PDF. Não inclua tokens, cookies, senhas ou chaves em relatórios.

Implemente limites de tamanho, paginação/streaming quando necessário, nomes de arquivo seguros e expiração/controle de acesso a downloads.

Crie testes de autorização, conteúdo sensível, CSV formula injection, HTML injection, exportação vazia e grandes volumes. Documente formatos e limitações.
```

### PROMPT 21 — Interface final e integração ponta a ponta

```text
Atue como Product Engineer sênior. Conclua a integração das páginas React com as APIs reais implementadas.

Implemente os fluxos completos:
- Login, logout e sessão.
- Dashboard com métricas reais.
- Cadastro e consulta de ambientes.
- Cadastro e consulta de alvos autorizados.
- Criação, validação, aprovação, execução e cancelamento de campanhas.
- Visualização de workers e saúde.
- Consulta de eventos, análise e findings.
- Visualização e exportação de relatórios.

Requisitos:
- Toda ação deve respeitar RBAC no backend.
- Exibir estados de carregamento, vazio, erro, sucesso, acesso negado e conflito.
- Formulários com validação e confirmação para ações destrutivas.
- Paginação, filtros e ordenação no servidor.
- Atualização de estado sem inconsistências após mutações.
- Não inventar dados nem mostrar indicadores fictícios como reais.
- Não oferecer controles de execução fora dos limites autorizados.
- Acessibilidade por teclado, foco visível e labels.
- Layout responsivo e consistente.

Crie testes end-to-end dos fluxos principais com usuários/ambientes sintéticos. Valide integração, build e regressões de segurança.
```

## FASE 9 — Implantação, release e documentação

### PROMPT 22 — Staging, produção e hardening de release

```text
Atue como Release Engineer e especialista em segurança de infraestrutura. Implemente as seções 27 e 28 do plano mestre.

Separe configurações de development, staging e production. Produção deve exigir:
- HTTPS/TLS configurado.
- Segredos externos e separados por ambiente.
- Banco e Redis sem exposição pública.
- RBAC e MFA administrativo.
- Cookies seguros e CSRF.
- CORS restritivo.
- Rede de laboratório isolada.
- Workers sem privilégios e sem Docker socket.
- Limites de recursos.
- Imagens fixadas por digest.
- Dependências verificadas.
- Backups criptografados e restauração testada.
- Logs e alertas.
- Política de retenção.
- Processo de rollback.
- Migrações revisadas.
- CI aprovado e revisão de código.

Não publique o laboratório deliberadamente vulnerável na Internet. Não coloque credenciais reais em arquivos Compose ou imagens. Não afirme que um ambiente é seguro sem evidência.

Crie checklist automatizável para o que puder ser verificado. Para controles manuais, documente responsável e evidência exigida. Execute uma revisão completa e registre riscos residuais.
```

### PROMPT 23 — Documentação técnica completa e diagramas

```text
Atue como Technical Writer e arquiteto de software. Revise toda a documentação do Distributed AuthLab para refletir o código real, não a arquitetura idealizada.

Atualize:
- README.md.
- ARCHITECTURE.md.
- THREAT_MODEL.md.
- SECURITY_REQUIREMENTS.md.
- ADR.md.
- TEST_STRATEGY.md.
- DEPLOYMENT.md.
- DISASTER_RECOVERY.md.
- DATA_RETENTION.md.
- CONTRIBUTING.md.
- SECURITY.md.
- CHANGELOG.md.
- IMPLEMENTATION_STATUS.md.

Inclua instalação do zero no Windows 11 + WSL2 + Docker Desktop, comandos reais, variáveis necessárias sem segredos, migrations, testes, execução local, troubleshooting, backup/restauração e fluxo de contribuição.

Crie diagramas Mermaid para arquitetura, fluxo de campanha, autenticação/autorização, rede e pipeline CI/CD. Confirme que os diagramas correspondem à implementação.

Não documente recursos inexistentes como concluídos. Identifique claramente o que está implementado, parcial, planejado ou desabilitado. Teste todos os comandos que puder no ambiente disponível.
```

### PROMPT 24 — Auditoria final e release 1.0

```text
Atue como um comitê independente composto por Principal Engineer, AppSec Lead, SRE e QA Lead. Faça uma auditoria final do Distributed AuthLab antes da versão 1.0.

Não comece adicionando funcionalidades. Primeiro inspecione todo o repositório, diff, dependências, configurações, testes, workflows, documentação e histórico das decisões.

Avalie:
1. Conformidade com o plano mestre.
2. Arquitetura e separação de responsabilidades.
3. Autenticação, sessões, MFA e RBAC.
4. IDOR e autorização por recurso.
5. SSRF e allowlist de alvos.
6. Isolamento de containers, redes e workers.
7. Criptografia, gestão e rotação de chaves.
8. Logs, auditoria e vazamento de dados.
9. Concorrência, idempotência, cancelamento e falhas distribuídas.
10. Qualidade e cobertura de testes.
11. Dependências, imagens e cadeia de suprimentos.
12. CI/CD e permissões.
13. Backup, restauração e recuperação.
14. UX, acessibilidade e documentação.

Execute testes, lint, typecheck, auditorias de dependências, scans de segredos, scans de containers e validação de infraestrutura disponíveis. Não ignore falhas nem reduza critérios para obter resultado verde.

Crie docs/RELEASE_AUDIT.md contendo:
- Escopo e metodologia.
- Verificações executadas.
- Evidências e resultados.
- Falhas encontradas.
- Severidade e impacto.
- Correções realizadas.
- Riscos residuais.
- Itens bloqueadores da release.
- Recomendação objetiva: aprovado, aprovado com ressalvas ou reprovado.

Corrija falhas seguras e bem delimitadas. Para mudanças arquiteturais grandes, registre recomendação e aguarde aprovação em vez de improvisar.

Só recomende a versão 1.0 se todos os critérios bloqueadores estiverem atendidos e comprovados.
```

---

## PROMPTS DE CORREÇÃO — usar quando uma etapa falhar

### PROMPT DE DEBUG E CORREÇÃO

```text
Atue como engenheiro sênior responsável por corrigir a etapa atual do Distributed AuthLab.

Investigue o problema a partir das mensagens de erro, código, configuração e testes reais. Não faça alterações aleatórias nem esconda o erro.

1. Reproduza o problema.
2. Identifique a causa raiz.
3. Explique por que ocorre.
4. Corrija na camada responsável, preservando a arquitetura.
5. Adicione teste de regressão que falhe antes e passe depois da correção.
6. Execute os testes relacionados e a suíte aplicável.
7. Verifique se a correção não enfraqueceu autenticação, autorização, isolamento ou validação.
8. Atualize documentação se o comportamento mudou.

Não desative testes, não reduza validações, não use mocks para fingir que uma integração real funciona e não introduza segredos. Ao final, apresente causa raiz, arquivos alterados, testes executados e riscos restantes.
```

### PROMPT DE CODE REVIEW

```text
Faça um code review rigoroso das alterações ainda não commitadas do Distributed AuthLab como Principal Engineer e AppSec Reviewer.

Não reescreva o código inicialmente. Procure:
- Bugs funcionais e de concorrência.
- Falhas de autenticação, autorização e IDOR.
- SSRF, injection, XSS e CSRF.
- Exposição de segredos e dados sensíveis.
- Falhas de criptografia e gestão de chaves.
- Problemas de timeout, limites, retry e cancelamento.
- Acoplamento, duplicação e complexidade desnecessária.
- Testes ausentes ou frágeis.
- Dependências inseguras e configurações permissivas.

Classifique cada achado por severidade, cite arquivo/trecho e explique impacto e correção recomendada. Separe problemas comprovados de hipóteses. Depois aguarde autorização para aplicar correções de maior impacto.
```

### PROMPT DE CONTINUIDADE ENTRE SESSÕES

```text
Continue o desenvolvimento do Distributed AuthLab sem presumir o estado da sessão anterior.

Leia Distributed_AuthLab_Plano_Mestre.md, docs/IMPLEMENTATION_STATUS.md, ADRs, Git status e os arquivos da fase em andamento. Identifique a última etapa realmente concluída por evidência de código e testes, não apenas por marcações no documento.

Informe:
- Última etapa concluída.
- Evidências encontradas.
- Etapa em andamento.
- Pendências e falhas conhecidas.
- Próximo prompt aplicável.

Não repita trabalho concluído, não pule testes e não avance se houver falhas bloqueadoras. Depois de confirmar o estado, execute somente a próxima tarefa autorizada.
```

---

## Controle de execução das fases

Marque uma etapa como concluída somente após implementação, testes, revisão e documentação.

- [ ] 00 — Auditoria inicial e preparação documental
- [ ] 01 — Estrutura, Git e proteção de arquivos
- [ ] 02 — Backend FastAPI e qualidade Python
- [ ] 03 — Configuração e segredos
- [ ] 04 — PostgreSQL, SQLAlchemy e Alembic
- [ ] 05 — Autenticação, sessões, MFA e RBAC
- [ ] 06 — Frontend e design system
- [ ] 07 — Cliente de API e autenticação no frontend
- [ ] 08 — Dockerfiles, Compose e hardening
- [ ] 09 — Alvos autorizados, SSRF e laboratórios
- [ ] 10 — Web Authentication Engine
- [ ] 11 — Network Authentication Engine
- [ ] 12 — Session & Client Simulator
- [ ] 13 — Orchestrator e workers
- [ ] 14 — Criptografia e rotação
- [ ] 15 — OWASP e MITRE ATT&CK
- [ ] 16 — Testes e automação de segurança
- [ ] 17 — CI/CD
- [ ] 18 — Gestão de vulnerabilidades
- [ ] 19 — Logging, auditoria e monitoramento
- [ ] 20 — Reporting Engine
- [ ] 21 — Integração ponta a ponta
- [ ] 22 — Staging, produção e hardening
- [ ] 23 — Documentação final
- [ ] 24 — Auditoria final e release 1.0

**Regra de ouro:** o Codex deve trabalhar em uma etapa por vez. Um módulo só está pronto quando o código existe, os testes comprovam o comportamento, os controles de segurança foram verificados e a documentação corresponde à implementação.
