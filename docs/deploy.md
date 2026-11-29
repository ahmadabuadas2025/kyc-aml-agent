# Deploying to the cloud

The app is 4 containers: `api` (FastAPI + agents), `web` (nginx + React), Postgres and
Qdrant. Any platform that runs containers works. You need your own cloud account for
this step; nothing here creates resources for you.

## What production needs (checklist)
- **Managed Postgres** (AWS RDS, Azure Database for PostgreSQL, Neon, Supabase) for data,
  audit log and LangGraph checkpoints. Set `DATABASE_URL` and `CHECKPOINT_URL`.
- **Qdrant**: Qdrant Cloud (free tier) or a container with a persistent volume. Set `QDRANT_URL`
  (and an API key if you add one).
- **Secrets** in the platform's secret manager, never in the image: `ANTHROPIC_API_KEY`,
  `LANGFUSE_*`, database passwords.
- **Real authentication**: replace `configs/users.yaml` dev keys with SSO/OIDC (Entra ID,
  Okta, Cognito) before any real user touches it.
- **HTTPS** on the public endpoint (platforms do this for you).
- Run `python -m kyc_aml.seed` once as a one-off job (demo data) and
  `python -m kyc_aml.rag.index` whenever policies change.
- Turn on Langfuse tracing and keep the CI eval gates on every pull request.

## Option A: one VM with Docker Compose (simplest)
```bash
# on a small Linux VM (2 vCPU / 4 GB) with Docker installed
git clone https://github.com/ahmadabuadas2025/kyc-aml-agent.git && cd kyc-aml-agent
cp .env.example .env   # fill in ANTHROPIC_API_KEY, set USE_FAKE_LLM=false
docker compose up -d --build
docker compose run --rm api python -m kyc_aml.seed
# put a reverse proxy with HTTPS (Caddy / nginx + certbot) in front of port 8080
```

## Option B: Azure Container Apps (good fit for AI-102 study)
1. Create a resource group, an Azure Container Registry and an Azure Database for PostgreSQL.
2. `az acr build -r <registry> -t kyc-aml-api .` and `az acr build -r <registry> -t kyc-aml-web ./web`
3. Create a Container Apps environment; deploy `api` (internal ingress, port 8000) and
   `web` (external ingress, port 80). In `web/nginx.conf` point `proxy_pass` at the api app's
   internal URL.
4. Put secrets in the Container App secrets / Key Vault and map them to env vars.
5. Qdrant: Qdrant Cloud, or a third Container App with an Azure Files volume.

## Option C: AWS (good fit for the AWS GenAI certification)
1. ECR for images, RDS for PostgreSQL, Secrets Manager for keys.
2. ECS Fargate service for `api` and `web` behind an Application Load Balancer
   (`/api/*` -> api target group, `/*` -> web), or App Runner for each container.
3. Claude is also available through Amazon Bedrock; switching the client is a small change
   in `llm.py` (`AnthropicBedrockMantle`), useful if your organisation requires Bedrock.

## Cost notes
- The agents call Claude several times per case (triage, tool agent loop, report, and the
  crew if `USE_CREW=true`). Start with `LLM_EFFORT=medium` and measure cost per case in
  Langfuse before scaling.
- Keep `USE_FAKE_LLM=true` for demos that do not need real reasoning.
