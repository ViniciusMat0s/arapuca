# Motor Web de observação defensiva — PROMPT 10

Escopo: seção 15 do plano mestre v1.0. A licença do AuthLab ainda depende do titular.
O motor só envia GETs benignos predefinidos para alvos internos previamente aprovados.
Não recebe credenciais, URL, caminho, hostname, cabeçalhos, proxy ou método do usuário.
Não autentica contas no alvo, não executa listas, nem modifica origem para evitar controles.

## Autorização e limites

As três rotas POST `/api/lab/web/sessions`, `/api/lab/web/observe` e
`/api/lab/web/sessions/{synthetic_client_id}/revoke` exigem sessão da aplicação,
CSRF/Origin, usuário ativo, ownership e `campaigns:run`. A observação recebe somente
`environment_id`, `target_id`, `campaign_id`, `synthetic_client_id` e `scenario`.
O cliente sintético é criado pelo servidor e vinculado aos quatro IDs de escopo,
incluindo o usuário. IDs de outra instalação/instância/usuário falham fechados.

`TargetResolver` verifica ambiente/alvo ativos, associação, campanha aprovada e
queued/running, protocolo/porta e perfil do operador. O motor vem desabilitado:
`enabled` e `web_enabled` devem ser explicitamente ativados no arquivo montado pelo
operador. O usuário não pode editar esse arquivo por API. SSH não é aceito pelo motor Web.

Cada requisição HTTP, incluindo salto permitido e falha de rede, consome o orçamento
persistido de campanha da fase 09, compartilhado com os probes: padrão 20, máximo 100.
Há ainda teto persistido de 100 requisições **por ambiente**, reduzível pelo operador,
e intervalo mínimo de um segundo entre reservas do ambiente, aumentável até cinco.
Não há burst, retry automático, reset por sessão ou endpoint de reposição de quota.
Ambientes esgotados precisam de decisão do operador; esta fase não oferece reset.

As duas reservas são atômicas na mesma transação; a atualização do ambiente serializa
instâncias/clientes/campanhas. O relógio é obtido do banco, não de cada processo.
PostgreSQL é a integração real de referência; SQLite é usado nos testes locais.
Uma operação recusada antes de reservar não abre conexão nem cria evidência ilimitada
de tentativa. Reservas geram auditoria com IDs, sem destino/segredo. A autorização é
revalidada imediatamente antes e depois do I/O. Mudanças concorrentes podem interromper
uma observação, mas não desfazem bytes já enviados antes da revogação.

Timeout obrigatório de 0,1–5 segundos por salto; corpo máximo de 64–65.536 bytes;
cabeçalhos de até 16 KiB, teto de bytes de framing e de eventos HTTP. Não há decompressão.
Redirecionamentos vêm em zero; o operador pode permitir até dois. Cada salto precisa ser
um caminho relativo **exato** de outro cenário permitido no mesmo perfil/origem.
URLs absolutas, `//host`, query, fragmentos e caminhos desconhecidos são recusados.
Cada salto repete autorização, reserva, DNS e conferência do peer, respeitando o intervalo.

DNS deve corresponder exatamente ao conjunto de IPs aprovado, sem respostas mistas.
O socket conecta ao IP numérico escolhido e confere o peer antes de enviar o GET e após
criar o stream. TLS usa validação de certificado/SNI padrão. O guard da fase 09 continua
bloqueando públicos, loopback, link-local, metadata e redes não cadastradas, inclusive IPv6.
Não há trust-env/proxy, origem alternada, Authorization ou cabeçalhos de IP encaminhado.
Cancelamento, timeout e encerramento fecham sockets; close de TLS também tem prazo.

## Cenários e sessões

O catálogo é fechado em `models.py`: `landing` (`/`), `session`
(`/rest/user/whoami`) e cenários do servidor de teste sob `/__authlab__/`:
control, limited, sensitive, slow, large e redirect. Perfis permitem apenas landing/session
por padrão. Cenários de fixture precisam ser explicitamente habilitados pelo operador;
nome de cenário não autoriza execução em qualquer aplicação.

Cada cliente tem cookie jar próprio em memória: até oito cookies restritos ao host,
path e flag Secure, valores limitados, sem Domain e sem importação de cookies por API.
Max-Age nunca supera o prazo do cliente; cookies Expires-only são descartados
conservadoramente. Expiração, remoção e revogação apagam o jar.
Prazo padrão 60 segundos, máximo 300; até 128 clientes por processo.
Observações simultâneas do mesmo cliente são recusadas. A capacidade não substitui
quota persistida. Reinício/outra instância não recupera sessões: deve criar novo cliente,
sem recuperar a quota de rede. Não existe persistência de tokens/cookies nem login no alvo.
O encerramento da aplicação revoga todos os clientes sintéticos.

## Evidências e classificação

O parser realiza redução por allowlist: status, número de bytes, tipo de conteúdo
normalizado, Retry-After numérico limitado, RateLimit-Remaining numérico limitado,
presença de cookie e forma/contagem limitada do JSON. Somente os campos JSON exatos
`authenticated` e `protection_active`, quando booleanos, podem produzir sinais.
Todos os demais nomes, strings e valores são descartados: cookies, Authorization,
senhas, tokens, e-mails/dados pessoais, HTML e corpos não entram na persistência.
Cabeçalhos duplicados tornam seu valor indisponível, em vez de escolher um arbitrário.
Não se guarda hash do corpo nem mensagens de exceção/destino.

`TestEvent.sanitized_metadata` armazena evento e análise: IDs de campanha/ambiente/alvo,
cliente sintético, correlação, UTC, status/sinais normalizados ou erro enumerado,
estado, confiança, explicação, IDs de evidência e limitações. `worker_id` é nulo:
nenhum worker foi criado. O contrato não aceita metadados livres. Evidência não é
exportada como payload externo nem contém sessão recuperável.

Os cinco estados são implementados. 429 sozinho é INCONCLUSIVE; 429 com sinais de
política pode indicar PROTECTION_OBSERVED. Uma amostra benigna sem sinal pode indicar
PROTECTION_NOT_OBSERVED, sem concluir ausência de proteção. Evidências incoerentes,
falhas, IDs repetidos, escopos distintos, ordem inválida ou janela maior que 300 segundos
impedem conclusão. Uma fixture correlacionada pode indicar PROTECTION_INSUFFICIENT.

PROTECTION_EFFECTIVE_IN_TEST exige controles 200 antes **e depois**, pelo menos duas
respostas da fixture limited separadas por um segundo, 429, authenticated=false,
protection_active=true, Retry-After e remaining=0. Isso só comprova o cenário sintético
observado; os sinais ainda são declarações do alvo e não prova contra ataques, outros
clientes, upstreams ou produção. Confiança é uma rubrica explicável, não probabilidade
estatística calibrada. Esta fase não testa contas/senhas nem resistência ofensiva.

## Validação e operação

`pytest -q` executa a suíte. Os testes HTTP usam um servidor assíncrono real vinculado
à própria interface RFC1918 da máquina/container, acessível apenas pelo próprio cliente.
Não existe flag de produção para liberar loopback. Testes negativos também simulam DNS
alterado no segundo salto, sem conectar a metadata ou Internet.

Os dois testes opt-in de PostgreSQL exigem `AUTHLAB_WEB_POSTGRES_TEST=1`, ambiente test,
banco dedicado `authlab_web_test` e senha montada. Criam/destroem somente schemas
UUID próprios; não fazem downgrade nem limpam bancos de operador. Sem instalação de
teste são SKIP explícitos, não PASS de PostgreSQL. Migrations são validadas separadamente.

`lab/compose.web-integration.yml` prepara API/banco próprios, rede de controle interna
e vínculo à rede de laboratório aprovada existente, sem portas publicadas ou worker.
Requer secrets próprios e `web-policy.json` fora do pacote de fonte. É infraestrutura
de integração, não implantação de produção; autenticação centralizada da aplicação
anterior e seus dados não são migrados. O modo test não substitui Redis de produção.

O framing usa [h11 0.16.0, licença MIT](https://pypi.org/project/h11/0.16.0/), já presente
no lock transitivo e agora dependência direta exata; hashes do lock são preservados.
SCA, suíte Windows/Linux, revisão de diff e gates desta execução constam no status.
Kali, macOS, produção, execução distribuída de sessões e release não são certificados.
