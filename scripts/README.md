# Scripts area

Reserved for reviewed project maintenance and validation scripts. Add scripts only with their owning phase, documented Windows/Kali execution context, safe defaults, and validation steps. Never place credentials or generated secret material here.

## Validação do Web Engine — PROMPT 10

Na instalação privada Linux, `python3 scripts/validate-web-runtime.py` inspeciona
somente o projeto `authlab-web-10`: health, usuário/capabilities, limites, mounts,
redes internas e ausência de portas; consulta live e recusa anônima na API real.
Não exibe env/inspect bruto ou segredos. O projeto e seus secrets precisam ter sido
preparados conforme `docs/WEB_ENGINE.md`; o script não implanta nem reinicia serviços.
Suíte backend: `cd backend` e `python -m pytest -q`. PostgreSQL opt-in usa banco
exclusivo, como documentado; sem instalação correspondente fica SKIP explícito.

## Validação do Network Engine — PROMPT 11

Na instalação privada Linux, `python3 scripts/validate-network-runtime.py` verifica
somente `authlab-network-11`: três serviços reais, hardening, redes/portas, egress
no namespace do OpenSSH, DNS fechado, controles positivos IPv4/IPv6 e recusa de
operação/configuração inválidas. Não imprime env, chaves ou logs brutos.
`docs/NETWORK_ENGINE.md` descreve os contratos, secret store, testes opt-in e limites.
Não há conectores FTP/RDP executáveis nem worker.
