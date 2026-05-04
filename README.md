# ITSM AI Agent

An AI-powered IT agent that handles hardware lifecycle and security requests autonomously through Slack. An employee says *"I think my laptop is failing, can you check it?"* — the agent identifies the user, pulls device telemetry, evaluates a risk band, and either resolves with self-service guidance, opens a ServiceNow incident, or escalates to security. No IT analyst in the loop.

## Stack

- **Salesforce Agentforce** — multi-subagent router (HyperClassifier) + functional/safety subagents on GPT-4o
- **Salesforce Apex** — `@InvocableMethod` actions calling MCP tools via a shared JSON-RPC 2.0 client
- **Slack** — Salesforce Messaging deployment to a Slack Developer Sandbox
- **AWS** — Lambda (zip + container, ARM64), API Gateway (REST + HTTP), DynamoDB, S3, ECR, CloudWatch
- **MCP (Model Context Protocol)** — two MCP servers (custom Fleet MCP + community-wrapped ServiceNow MCP)
- **ServiceNow PDI** — incident creation and CMDB queries
- **Terraform** — all AWS infra; `sf` CLI for Salesforce metadata

## Architecture

```
Slack ──► Salesforce (Agentforce + Apex)
            │  SigV4 via Named Credentials
            ├──► API Gateway (HTTP, IAM) ──► Fleet MCP Lambda ──► Phase 1A REST API ──► device_health Lambda ──► DynamoDB
            │                                                                                                  └──► S3 (audit)
            └──► API Gateway (HTTP, IAM) ──► ServiceNow MCP Lambda ──► ServiceNow PDI
```

**Risk-band policy** (encoded server-side in `policy_engine.py` and restated in the agent prompt):

| Risk score | Action | Approval |
| --- | --- | --- |
| 0–60 | Monitor, suggest self-service | None |
| 61–75 | Schedule deep diagnostic | None |
| 76–89 | Replace | Manager (HITL) |
| 90–100 | Replace immediately | Post-hoc review |
| any + `stolen` / `lost` / `compromised` | Refuse, route to security | Security IR |

## Repository layout

```
itsm-ai-agent/
├── infra/aws/                  Phase 1A Terraform (DynamoDB, device_health Lambda, REST API GW, S3)
├── lambda/device_health/       Phase 1A handler
├── mcp-server/                 Fleet MCP — src/, infra/, scripts/, tests/
├── mcp-server-servicenow/      ServiceNow MCP wrapper — same shape
├── sfdx-project/               Salesforce metadata (Apex, agent bundle, permission sets)
└── scripts/                    seed_devices.py, test_api.sh
```

> Internal AWS resource names, Apex class prefixes, and Python package names retain the `fleet-guardian` / `Fleet Guardian` / `FleetGuardian` naming — that was the original codename and renaming all of it requires a coordinated infra teardown + Apex refactor.

## Prerequisites

- AWS account + `aws` CLI configured (`aws configure`)
- Terraform ≥ 1.6
- Docker (for MCP container builds)
- Python 3.11+
- Salesforce CLI (`sf --version` ≥ 2.x): `npm install -g @salesforce/cli`
- ServiceNow Personal Developer Instance (PDI) — free at developer.servicenow.com
- Slack workspace with admin to install the Salesforce Slack app

## Deployment

The system deploys in four phases, in order. Each phase outputs values consumed by the next.

### Phase 1A — AWS device API + DynamoDB

Provisions DynamoDB (with `by-user`, `by-batch`, `by-office` GSIs), the `device_health` zip Lambda, REST API Gateway with API key + usage plan, and the S3 audit bucket. Then seeds 1000 devices.

```bash
cd infra/aws
terraform init
terraform apply

# Save the API key locally (used by the MCP layer)
terraform output -raw api_key > ../../.api_key
chmod 600 ../../.api_key

# Seed 1000 devices into DynamoDB
cd ../../scripts
pip install -r requirements.txt
python3 seed_devices.py

# Smoke test
bash test_api.sh
```

### Phase 1A.5 — Fleet MCP server (custom)

Container Lambda + HTTP API Gateway with AWS_IAM auth. The `deploy.sh` script runs unit tests, builds the ARM64 image, pushes to ECR, applies Terraform, forces a Lambda image refresh, and runs a smoke test.

```bash
cd mcp-server
bash scripts/deploy.sh

# To skip tests during a hotfix:
# bash scripts/deploy.sh --skip-tests
```

### Phase 1B — ServiceNow MCP server (community wrapper)

Same Lambda + API GW + IAM pattern. Requires ServiceNow PDI credentials.

```bash
cd mcp-server-servicenow

export SERVICENOW_INSTANCE_URL="https://devXXXXX.service-now.com"
export SERVICENOW_USERNAME="admin"
export SERVICENOW_PASSWORD="<your-pdi-password>"

bash scripts/deploy.sh
```

### Phase 2 — Salesforce (Apex, Agent bundle, permission sets)

```bash
# One-time auth to your dev org (alias is the SFDX target — kept as-is for compatibility with deploy.sh)
sf org login web --alias fleet-guardian-dev

# Deploy metadata + run Apex tests
cd sfdx-project
bash scripts/deploy.sh
```

After deploy, finish wiring in the Salesforce UI:

1. **Named Credentials** — `Setup → Named Credentials`. Create `AWS_MCP` and `SERVICENOW_MCP` pointing at the API Gateway URLs from the previous phases. Use **AWS Signature Version 4** auth for both, with an IAM principal scoped to `execute-api:Invoke` on the two HTTP APIs.
2. **Permission Sets** — assign `Fleet Guardian Agent Access` and the Apex action permission set to the agent user.
3. **Agentforce Builder** — open `ITSM_Agent`, confirm subagents have no red error markers, and run a Conversation Preview test (e.g. *"My laptop is overheating, email is jordan.lee@acme.com"*).

### Phase 3 — Slack

1. Install the **Salesforce for Slack** app in your Slack Developer Sandbox workspace.
2. In Salesforce: `Setup → Messaging Settings → New Channel → Slack`. Bind the channel to the `ITSM_Agent` agent.
3. Map Slack user IDs to Salesforce users so per-user `with sharing` record visibility holds.
4. In Slack, `@mention` the bot and exercise the flows.

## Local development

The MCP servers run identically on Lambda and locally — the same ASGI app under uvicorn:

```bash
cd mcp-server   # or mcp-server-servicenow
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest tests/unit/ -q
uvicorn fleet_guardian_mcp.app:app --reload --port 8000
```

## Tearing down

```bash
cd mcp-server-servicenow/infra && terraform destroy
cd ../../mcp-server/infra && terraform destroy
cd ../../infra/aws && terraform destroy

# Salesforce: delete metadata via sf project delete source --source-dir force-app
```

## Status

End-to-end demo working: Slack → Agentforce → Apex → MCP → AWS / ServiceNow. Known incompletes are tracked in the project backlog (Phase 1A still on API key vs SigV4, ServiceNow on basic auth vs OAuth, secrets in Lambda env vars vs Secrets Manager, no CI/CD).
