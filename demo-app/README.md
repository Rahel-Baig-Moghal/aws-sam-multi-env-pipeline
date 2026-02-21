# Demo SAM App

A minimal serverless API to test the multi-environment CI/CD pipeline.

## Endpoints

| Method | Path      | Description                          |
|--------|-----------|--------------------------------------|
| GET    | `/hello`  | Returns greeting with environment info |
| GET    | `/health` | Health check with timestamp          |

## Quick Start

```bash
# 1. Create the CodeCommit repo
aws codecommit create-repository --repository-name my-serverless-repo

# 2. Clone and push this app
git clone codecommit::us-east-1://my-serverless-repo
cp -r demo-app/* my-serverless-repo/
cd my-serverless-repo
git add . && git commit -m "Initial commit" && git push

# 3. The pipeline auto-triggers and deploys to dev → staging → prod
```

## Local Testing

```bash
cd demo-app
sam build
sam local start-api
curl http://127.0.0.1:3000/hello
```
