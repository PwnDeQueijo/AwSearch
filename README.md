# AwSearch

Ferramenta de enumeração e brute force de ativos AWS para cenários de **Assumed Breach** e **Pentest**. Realiza reconhecimento de recursos Cloud (S3, Lambda) através de ataques de dicionário e permutações de nomes, utilizando credenciais para validar existência e nível de acesso.

Desenvolvida com foco em **OPSEC** — camuflagem de User-Agent, Jitter anti-WAF e validação de permissões pré-execução para eliminar falsos positivos.

---

## Instalação

```bash
git clone <repo-url> && cd Heavy-cloud
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Uso Rápido

```bash
# Enumeração S3 com máscara customizada
python3 awsearch.py -m "{empresa}-{ambiente}" \
    --var empresa=acme --var ambiente=dev,stg,prod \
    --service s3 --profile meu_perfil

# Enumeração Lambda (modo furtivo)
python3 awsearch.py -m "{projeto}-{ambiente}-api" \
    --var projeto=site,portal --var ambiente=dev \
    --service lambda --profile meu_perfil

# Multi-serviço simultâneo
python3 awsearch.py -m "{alvo}-{env}" \
    --var alvo=crm,erp --var env=dev,prod \
    --service s3 lambda --threads 10 --profile meu_perfil

# Preview de wordlist (sem atacar)
python3 awsearch.py -m "{alvo}-{env}" \
    --var alvo=rh,ti --var env=dev,prod --preview
```

## Flags

### Geração de Wordlist (Mask Engine)

| Flag | Descrição |
|---|---|
| `-m`, `--masks` | Máscara de geração de permutações (ex: `{target}-{env}`) |
| `-v`, `--var` | Valores que alimentam a máscara (ex: `--var env=dev,hml` ou `--var app=lista.txt`) |
| `--target` | Ativa modo simplificado com máscaras e sufixos internos pré-definidos |
| `--preview` | Gera a wordlist sem atacar. Imprime no shell ou salva em arquivo (ex: `--preview saida.txt`) |

### Módulos de Serviço

| Flag | Descrição |
|---|---|
| `-s`, `--service` | Módulos de enumeração: `s3`, `lambda` |

Help específico por módulo:
```bash
python3 awsearch.py --service s3 -h
python3 awsearch.py --service lambda -h
```

### Autenticação AWS

| Flag | Descrição |
|---|---|
| `--profile` | Perfil em `~/.aws/credentials` (ex: `--profile pentest`) |
| `--access-key` | AWS Access Key ID |
| `--secret-key` | AWS Secret Access Key |
| `--session-token` | AWS Session Token (STS / Assumed Roles) |
| `--region` | Região alvo (default: `us-east-1`) |

### Performance e OPSEC

| Flag | Descrição |
|---|---|
| `-t`, `--threads` | Threads simultâneas (default: 3) |
| `--delay-min` | Atraso mínimo entre requisições em ms (ex: `500`) |
| `--delay-max` | Atraso máximo entre requisições em ms (ex: `1500`) |

## Módulos

### S3
Enumeração híbrida em dois tempos: resolução DNS passiva (anônima, sem CloudTrail) seguida de validação ativa via Boto3 autenticado apenas para alvos confirmados.

Flag específica:
- `--deep-scan` — Valida múltiplos endpoints regionais e path-style.

### Lambda
Enumeração via Data Plane (`Invoke DryRun`) ou Control Plane (`GetFunction`). Valida permissões automaticamente antes da varredura para eliminar falsos positivos.

Flag específica:
- `--lam-mode [stealth|active]` — Stealth usa `Invoke(DryRun)` sem ruído no CloudTrail. Active tenta `GetFunction` para extrair metadados (Runtime, Handler, EnvVars).

Se o modo Active não possuir permissão de `GetFunction`, o sistema faz **downgrade automático** para Stealth.

## Requisitos

- Python 3.10+
- Credenciais AWS válidas (via `--profile` ou `--access-key`/`--secret-key`)
- Dependências: `boto3`, `botocore`, `requests` (ver `requirements.txt`)