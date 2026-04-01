# AwSearch

AWS asset enumeration and brute-force tool for **Assumed Breach** and **Pentesting** scenarios. It performs reconnaissance of Cloud resources through dictionary attacks and name permutations, using credentials to validate existence and access levels.

---

## Installation

```bash
git clone <repo-url> && cd Heavy-cloud
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Quick Start

```bash
# S3 Enumeration with custom mask
python3 awsearch.py -m "{company}-{env}" \
    --var company=acme --var env=dev,stg,prod \
    --service s3 --profile my_profile

# Lambda Enumeration (Stealth mode)
python3 awsearch.py -m "{project}-{env}-api" \
    --var project=site,portal --var env=dev \
    --service lambda --profile my_profile

# Simultaneous multi-service enumeration
python3 awsearch.py -m "{target}-{env}" \
    --var target=crm,erp --var env=dev,prod \
    --service s3 lambda --threads 10 --profile my_profile

# Wordlist preview (No attack)
python3 awsearch.py -m "{target}-{env}" \
    --var target=hr,it --var env=dev,prod --preview
```

## Flags

### Wordlist Generation (Mask Engine)

| Flag | Description |
|---|---|
| `-m`, `--masks` | Mask for permutation generation (e.g., `{target}-{env}`) |
| `-v`, `--var` | Values to populate the mask (e.g., `--var env=dev,hml` or `--var app=list.txt`) |
| `--target` | Activates simplified mode with internal pre-defined masks and suffixes |
| `--preview` | Generates wordlist without attacking. Prints to shell or saves to file (e.g., `--preview out.txt`) |

### Service Modules

| Flag | Description |
|---|---|
| `-s`, `--service` | Enumeration modules: `s3`, `lambda` |

Module-specific help:
```bash
python3 awsearch.py --service s3 -h
python3 awsearch.py --service lambda -h
```

### AWS Authentication

| Flag | Description |
|---|---|
| `--profile` | Profile name in `~/.aws/credentials` (e.g., `--profile pentest`) |
| `--access-key` | AWS Access Key ID |
| `--secret-key` | AWS Secret Access Key |
| `--session-token` | AWS Session Token (STS / Assumed Roles) |
| `--region` | Target region (default: `us-east-1`) |

### Performance and OPSEC

| Flag | Description |
|---|---|
| `-t`, `--threads` | Simultaneous threads (default: 3) |
| `--delay-min` | Minimum delay between requests in ms (e.g., `500`) |
| `--delay-max` | Maximum delay between requests in ms (e.g., `1500`) |

## Modules

### S3
Hybrid two-step enumeration: passive DNS resolution (anonymous, no CloudTrail logs) followed by active Boto3 validation for confirmed targets.

Specific flag:
- `--deep-scan` — Validates multiple regional and path-style endpoints.

### Lambda
Enumeration via Data Plane (`Invoke DryRun`) or Control Plane (`GetFunction`). Automatically validates permissions before scanning to eliminate false positives.

Specific flag:
- `--lam-mode [stealth|active]` — Stealth uses `Invoke(DryRun)` with no Management events. Active tries `GetFunction` to extract metadata (Runtime, Handler, EnvVars).

If Active mode lacks `GetFunction` permissions, the system performs an **automatic downgrade** to Stealth.