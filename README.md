# 🚀 AWS SAM Multi-Environment CI/CD Pipeline

A **production-ready**, reusable AWS CloudFormation template that provisions a complete CI/CD pipeline for [AWS SAM](https://aws.amazon.com/serverless/sam/) applications — with automated deployments across **dev**, **staging**, and **production** environments, manual approval gates, and artifact versioning.

> **One template. Any SAM project. Three environments. Zero manual deployments.**

---

## 📋 Table of Contents

- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [How It Works](#how-it-works)
  - [Pipeline Stages](#pipeline-stages)
  - [Artifact Versioning](#artifact-versioning)
  - [Environment-Specific Configuration](#environment-specific-configuration)
- [AWS Services Used](#aws-services-used)
- [IAM Roles & Security](#iam-roles--security)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Template Parameters](#template-parameters)
- [Template Outputs](#template-outputs)
- [Demo Application](#demo-application)
- [Resource Breakdown](#resource-breakdown)
- [Troubleshooting](#troubleshooting)
- [Cost Considerations](#cost-considerations)
- [License](#license)

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                          AWS CodePipeline (7 Stages)                            │
│                                                                                 │
│  ┌──────────┐   ┌──────────┐   ┌───────────┐   ┌─────────┐   ┌──────────────┐  │
│  │  Source   │──▶│  Build   │──▶│ Deploy    │──▶│ Approve │──▶│   Deploy     │  │
│  │CodeCommit│   │CodeBuild │   │   DEV     │   │ Staging │   │  STAGING     │  │
│  └──────────┘   └──────────┘   └───────────┘   └─────────┘   └──────┬───────┘  │
│       │              │              │                                 │          │
│       │              │              │           ┌─────────┐   ┌──────▼───────┐  │
│       │              │              │           │ Approve │──▶│   Deploy     │  │
│       │              │              │           │  Prod   │   │ PRODUCTION   │  │
│       │              │              │           └─────────┘   └──────────────┘  │
│       │              │              │                                            │
│  EventBridge    S3 Artifact     CloudFormation          SNS Email               │
│  Auto-trigger   Bucket (KMS)    Change Sets             Notifications           │
└─────────────────────────────────────────────────────────────────────────────────┘
```

**Flow**: Push to CodeCommit → auto-build with SAM CLI → deploy to **dev** (automatic) → pause for **staging** approval → deploy to **staging** → pause for **prod** approval → deploy to **production**.

The **exact same build artifact** is promoted through all three environments. No rebuild between stages.

---

## Project Structure

```
.
├── reusable-sam-pipeline.yaml          # 🔧 CloudFormation pipeline template (the star of the show)
│
└── demo-app/
    └── my-serverless-repo/             # 📦 Sample SAM app to test the pipeline
        ├── template.yaml               #    SAM template (Lambda + API Gateway)
        ├── README.md                   #    Demo app documentation
        └── src/
            ├── app.py                  #    Lambda handler (Python 3.11)
            └── requirements.txt        #    Python dependencies
```

| File | Purpose |
|------|---------|
| `reusable-sam-pipeline.yaml` | The main CloudFormation template — deploys the entire CI/CD infrastructure. Parameterized so you can reuse it for any SAM project. |
| `demo-app/my-serverless-repo/` | A minimal "Hello World" SAM application to test the pipeline end-to-end. Push this to your CodeCommit repo to trigger the pipeline. |

---

## How It Works

### Pipeline Stages

The pipeline has **7 sequential stages**:

| # | Stage | Type | What Happens | Manual? |
|---|-------|------|------|---------|
| 1 | **Source** | CodeCommit | Pulls the latest code from your branch | ❌ Auto |
| 2 | **Build** | CodeBuild | Runs `sam build` + `sam package`, outputs `packaged.yaml` | ❌ Auto |
| 3 | **DeployDev** | CloudFormation | Creates & executes a Change Set for the dev stack | ❌ Auto |
| 4 | **ApproveStaging** | Manual Approval | Sends SNS email notification — reviewer must approve | ✅ Manual |
| 5 | **DeployStaging** | CloudFormation | Creates & executes a Change Set for the staging stack | ❌ Auto |
| 6 | **ApproveProd** | Manual Approval | Sends SNS email notification — reviewer must approve | ✅ Manual |
| 7 | **DeployProd** | CloudFormation | Creates & executes a Change Set for the production stack | ❌ Auto |

Each deploy stage uses CloudFormation's **Change Set** pattern:
1. `CHANGE_SET_REPLACE` — creates (or replaces) a change set from `packaged.yaml`
2. `CHANGE_SET_EXECUTE` — applies the change set to the stack

This is safer than direct updates because you can inspect what will change before it's applied.

### Artifact Versioning

| Mechanism | What It Covers |
|-----------|----------------|
| **S3 Versioning** | Every `sam package` upload is automatically versioned in the artifact bucket. You can roll back to any previous artifact version. |
| **Commit SHA** | The buildspec exports `CODEBUILD_RESOLVED_SOURCE_VERSION`, tagging every build with its exact source commit hash. |
| **Single Artifact Promotion** | The same `BuildOutput` artifact flows `dev → staging → prod`. No code changes or rebuilds between environments. |
| **KMS Encryption** | All artifacts at rest are encrypted with AWS KMS (server-side encryption). |
| **90-Day Lifecycle** | Old artifacts are automatically cleaned up after 90 days via S3 Lifecycle. |

### Environment-Specific Configuration

Each deploy stage passes a `Stage` parameter via `ParameterOverrides`:

```json
{"Stage": "dev"}      // DeployDev stage
{"Stage": "staging"}  // DeployStaging stage
{"Stage": "prod"}     // DeployProd stage
```

Your SAM `template.yaml` can use this with CloudFormation `Mappings` to vary behavior per environment:

```yaml
Parameters:
  Stage:
    Type: String
    AllowedValues: [dev, staging, prod]

Mappings:
  StageConfig:
    dev:
      MemorySize: 128
      LogLevel: DEBUG
    staging:
      MemorySize: 256
      LogLevel: INFO
    prod:
      MemorySize: 512
      LogLevel: WARN

Resources:
  MyFunction:
    Type: AWS::Serverless::Function
    Properties:
      MemorySize: !FindInMap [StageConfig, !Ref Stage, MemorySize]
      Environment:
        Variables:
          LOG_LEVEL: !FindInMap [StageConfig, !Ref Stage, LogLevel]
```

This creates three isolated CloudFormation stacks:
- `{ApplicationName}-dev-stack`
- `{ApplicationName}-staging-stack`
- `{ApplicationName}-prod-stack`

---

## AWS Services Used

| Service | Role in Pipeline |
|---------|-----------------|
| **AWS CloudFormation** | Provisions all infrastructure (IaC). Also used as the deployment mechanism via Change Sets. |
| **AWS CodePipeline** | Orchestrates the 7-stage CI/CD flow. |
| **AWS CodeCommit** | Git repository hosting (source stage). |
| **AWS CodeBuild** | Runs `sam build` and `sam package` on Amazon Linux 2. |
| **Amazon S3** | Stores pipeline artifacts and SAM packaged templates. KMS-encrypted + versioned. |
| **Amazon SNS** | Sends email notifications for manual approval gates. |
| **Amazon EventBridge** | Auto-triggers the pipeline on `git push` (replaces polling). |
| **AWS IAM** | Four least-privilege roles for service-to-service authorization. |
| **AWS Lambda** | Created by the SAM app (deployed by the pipeline). |
| **Amazon API Gateway** | Created by the SAM app (deployed by the pipeline). |

---

## IAM Roles & Security

The template creates **four IAM roles**, each following the principle of least privilege:

### 1. CodePipeline Role (`{app}-codepipeline-role`)

| Permission | Why |
|-----------|-----|
| `s3:GetObject/PutObject` | Read/write pipeline artifacts |
| `codecommit:GetBranch/UploadArchive` | Pull source code |
| `codebuild:StartBuild/BatchGetBuilds` | Trigger and monitor builds |
| `cloudformation:CreateChangeSet/ExecuteChangeSet` | Deploy to all three stacks |
| `iam:PassRole` | Pass the CFN execution role |
| `sns:Publish` | Send approval notifications |

### 2. CodeBuild Role (`{app}-codebuild-role`)

| Permission | Why |
|-----------|-----|
| `logs:CreateLogGroup/PutLogEvents` | Write build logs to CloudWatch |
| `s3:GetObject/PutObject` | Read source, write packaged artifacts |

### 3. CloudFormation Execution Role (`{app}-cfn-exec-role`)

| Permission | Why |
|-----------|-----|
| `lambda:*` | Create/update/delete Lambda functions |
| `iam:CreateRole/AttachRolePolicy/PassRole` | Create Lambda execution roles |
| `apigateway:*` | Create/update REST APIs |
| `cloudformation:CreateChangeSet/ExecuteChangeSet` | Manage SAM transforms |
| `s3:GetObject` | Read packaged artifacts |

> **Note**: All IAM resource ARNs are scoped to `{ApplicationName}-*` to prevent cross-project access.

### 4. EventBridge Role (`{app}-eventbridge-role`)

| Permission | Why |
|-----------|-----|
| `codepipeline:StartPipelineExecution` | Trigger the pipeline on push events |

---

## Prerequisites

- **AWS CLI** v2 configured with credentials (`aws configure`)
- **AWS SAM CLI** (for local testing only — the pipeline installs its own copy)
- **A CodeCommit repository** already created:
  ```bash
  aws codecommit create-repository --repository-name my-serverless-repo
  ```
- **Git remote helper** for CodeCommit:
  ```bash
  pip install git-remote-codecommit
  ```

---

## Quick Start

### Step 1: Deploy the Pipeline Infrastructure

```bash
aws cloudformation deploy \
  --template-file reusable-sam-pipeline.yaml \
  --stack-name my-serverless-pipeline \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides \
      RepositoryName=my-serverless-repo \
      BranchName=main \
      ApplicationName=my-serverless-app \
      StagingApprovalEmail=staging-reviewer@example.com \
      ProdApprovalEmail=prod-reviewer@example.com
```

> ⚠️ **Important**: After deployment, each approver will receive an **SNS confirmation email**. They **must click the confirmation link** to start receiving approval notifications.

### Step 2: Push the Demo App to CodeCommit

```bash
# Clone the empty repo
git clone codecommit::us-east-1://my-serverless-repo
cd my-serverless-repo

# Copy the demo app files
cp -r ../demo-app/my-serverless-repo/* .

# Push
git add .
git commit -m "Initial commit - Hello World SAM app"
git push origin main
```

### Step 3: Watch the Pipeline

The push triggers the pipeline automatically via EventBridge. You can watch it in the console:

```bash
# Get the console URL
aws cloudformation describe-stacks \
  --stack-name my-serverless-pipeline \
  --query "Stacks[0].Outputs[?OutputKey=='PipelineUrl'].OutputValue" \
  --output text
```

Or trigger manually:
```bash
aws codepipeline start-pipeline-execution --name my-serverless-app-pipeline
```

### Step 4: Test the Deployed API

After the dev stage succeeds:

```bash
# Get the API endpoint from the dev stack
aws cloudformation describe-stacks \
  --stack-name my-serverless-app-dev-stack \
  --query "Stacks[0].Outputs[?OutputKey=='HelloApi'].OutputValue" \
  --output text

# Test it
curl https://<api-id>.execute-api.<region>.amazonaws.com/Prod/hello
# → {"message": "Hello from DEV environment! 🚀", "stage": "dev", ...}

curl https://<api-id>.execute-api.<region>.amazonaws.com/Prod/health
# → {"status": "healthy", "stage": "dev", ...}
```

---

## Template Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `RepositoryName` | String | `my-serverless-repo` | Name of the existing CodeCommit repository |
| `BranchName` | String | `main` | Branch that triggers the pipeline |
| `ApplicationName` | String | `my-serverless-app` | Logical name for all resource naming and stack prefixes |
| `StagingApprovalEmail` | String | *(required)* | Email for staging approval notifications |
| `ProdApprovalEmail` | String | *(required)* | Email for prod approval notifications |

### Reusing for Another Project

Simply deploy another stack with different parameter values:

```bash
aws cloudformation deploy \
  --template-file reusable-sam-pipeline.yaml \
  --stack-name payment-service-pipeline \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides \
      RepositoryName=payment-service-repo \
      BranchName=develop \
      ApplicationName=payment-svc \
      StagingApprovalEmail=team@example.com \
      ProdApprovalEmail=lead@example.com
```

All resource names are derived from `ApplicationName`, so multiple pipeline stacks can coexist without conflicts.

---

## Template Outputs

| Output | Value |
|--------|-------|
| `PipelineName` | Name of the CodePipeline |
| `PipelineUrl` | Direct link to the pipeline in the AWS Console |
| `ArtifactBucketName` | S3 bucket storing all artifacts |
| `DevStackName` | `{ApplicationName}-dev-stack` |
| `StagingStackName` | `{ApplicationName}-staging-stack` |
| `ProdStackName` | `{ApplicationName}-prod-stack` |
| `StagingApprovalTopicArn` | SNS topic for staging approvals |
| `ProdApprovalTopicArn` | SNS topic for prod approvals |

---

## Demo Application

The `demo-app/my-serverless-repo/` directory contains a minimal SAM application:

### Endpoints

| Method | Path | Response |
|--------|------|----------|
| `GET` | `/hello` | `{"message": "Hello from DEV environment! 🚀", "stage": "dev", "logLevel": "DEBUG"}` |
| `GET` | `/health` | `{"status": "healthy", "stage": "dev", "timestamp": "..."}` |

### Environment-Aware Configuration

The demo uses CloudFormation `Mappings` to vary per stage:

| Setting | Dev | Staging | Prod |
|---------|-----|---------|------|
| Lambda Memory | 128 MB | 256 MB | 512 MB |
| Lambda Timeout | 10s | 15s | 30s |
| Log Level | `DEBUG` | `INFO` | `WARN` |

### Local Testing

```bash
cd demo-app/my-serverless-repo
sam build
sam local start-api
curl http://127.0.0.1:3000/hello
```

---

## Resource Breakdown

Total CloudFormation resources created by the pipeline template:

| Resource | Type | Count |
|----------|------|-------|
| S3 Bucket (versioned, KMS) | `AWS::S3::Bucket` | 1 |
| SNS Topics | `AWS::SNS::Topic` | 2 |
| SNS Subscriptions | `AWS::SNS::Subscription` | 2 |
| IAM Roles | `AWS::IAM::Role` | 4 |
| CodeBuild Project | `AWS::CodeBuild::Project` | 1 |
| CodePipeline | `AWS::CodePipeline::Pipeline` | 1 |
| EventBridge Rule | `AWS::Events::Rule` | 1 |
| **Total** | | **12** |

The pipeline then creates **3 additional CloudFormation stacks** (dev, staging, prod), each containing the Lambda and API Gateway resources from your SAM template.

---

## Troubleshooting

### `pyenv install` fails in CodeBuild

**Cause**: The CodeBuild image doesn't have your Python version pre-installed, so it tries to compile from source.

**Fix**: Use the correct image for your runtime:

| Python Version | CodeBuild Image |
|---------------|-----------------|
| 3.9 / 3.10 | `aws/codebuild/amazonlinux2-x86_64-standard:4.0` |
| 3.11 / 3.12 | `aws/codebuild/amazonlinux2-x86_64-standard:5.0` ✅ |

### `Invalid ActionMode: CHANGE_SET_CREATE`

**Cause**: A changeset with the same name already exists from a previous failed run.

**Fix**: Use `CHANGE_SET_REPLACE` instead of `CHANGE_SET_CREATE` (already done in this template).

### SNS approval emails not arriving

**Cause**: The SNS subscription hasn't been confirmed.

**Fix**: Check the subscriber's inbox (and spam folder) for the SNS confirmation email and click the link.

### Pipeline not triggering on push

**Cause**: EventBridge rule might not be matching.

**Fix**: Verify `PollForSourceChanges` is `false` in the pipeline, and that the EventBridge rule's `referenceName` matches your branch name.

---

## Cost Considerations

| Service | Pricing Notes |
|---------|--------------|
| **CodePipeline** | $1/month per active pipeline |
| **CodeBuild** | `BUILD_GENERAL1_SMALL` = $0.005/min (first 100 min/month free) |
| **S3** | Negligible for artifacts (~cents/month) |
| **SNS** | Free for email notifications |
| **EventBridge** | Free for AWS service events |
| **Lambda** | Free tier: 1M requests + 400,000 GB-seconds/month |
| **API Gateway** | Free tier: 1M API calls/month for 12 months |

**Estimated total**: ~$1–3/month for a typical development workflow.

---

## License

MIT License — see [LICENSE](LICENSE) for details.

---

<p align="center">
  Built using AWS CloudFormation, SAM, and CodePipeline.
</p>
