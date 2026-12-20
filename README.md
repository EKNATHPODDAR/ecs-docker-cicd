# Containerized Flask App on AWS ECS Fargate with CI/CD

A Flask API packaged with Docker and deployed on **AWS ECS Fargate** behind an **Application Load Balancer**. Every push to `main` automatically builds, scans, publishes and deploys a new version through **GitHub Actions**. Logs and alarms are monitored in **CloudWatch** with **SNS** email alerts.

## Architecture

<p align="center">
  <img src="architecture.png" alt="Architecture diagram" width="100%">
</p>

**Architecture flow (text view):**

```text
 CI/CD                                         RUNTIME
 -----                                         -------
 Developer                                     Users (Browser / API client)
    | 1 git push to main                          | 5 HTTP :80
    v                                             v
 GitHub Repo (Dockerfile, app.py, deploy.yml)  Application Load Balancer (tm-alb, SG: alb-sg)
    | 2                                           | 6 port 8000, health check /health
    v                                             v
 GitHub Actions                                Target Group (tm-tg)
   build image -> Trivy scan -> push               |              |
    | 3 push                | 4 update-service     v              v
    v                       v                   Fargate Task 1  Fargate Task 2   (ECS service, 2 to 4 tasks)
 Amazon ECR  ---pull image---> ECS Fargate Service    | 7 logs      | 7 logs
 (task-manager:latest)         (tm-cluster)           v             v
                                                CloudWatch Logs (/ecs/tm-task)
                                                CloudWatch Alarms (CPU > 70%, unhealthy hosts >= 1)
                                                      | 8
                                                      v
                                                 SNS (tm-alerts) -> Email alert
```


**CI/CD flow (steps 1 to 4):** a push to `main` triggers GitHub Actions, which builds the image, scans it with Trivy, pushes it to ECR and forces a new ECS deployment. Fargate pulls the new image and replaces tasks with a rolling update.

**Runtime flow (steps 5 to 8):** users hit the ALB on port 80, which forwards to healthy Fargate tasks on port 8000. Logs and metrics go to CloudWatch, and alarms send email through SNS.

> Security groups: `alb-sg` allows HTTP 80 from the internet. `task-sg` allows port 8000 **only from `alb-sg`**, so the app cannot be reached directly.

## At a Glance

| Area | What was done |
|---|---|
| Containerization | Multi-stage Dockerfile, slim base image, non-root user, `HEALTHCHECK`, `.dockerignore` (image ~45 MB) |
| Registry | Amazon ECR (private repo, commit-SHA and `latest` tags) |
| Compute | ECS Fargate service, 2 tasks, rolling deployments with circuit breaker |
| Networking | Internet-facing ALB, target group with `/health` checks, restrictive security groups |
| Scaling | ECS service auto scaling (2 to 4 tasks, target CPU 70%) |
| Monitoring | CloudWatch Logs, CPU and unhealthy-host alarms, SNS email notifications |
| CI/CD | GitHub Actions: build, Trivy scan, push to ECR, deploy to ECS on every push |

## Tech Stack
Docker, Amazon ECR, ECS Fargate, Application Load Balancer, CloudWatch, SNS, IAM, GitHub Actions, Trivy, Python (Flask, Gunicorn)

## API Endpoints
| Method | Path | Description |
|---|---|---|
| GET | `/` | Service message |
| GET | `/health` | Health check used by the ALB |
| GET | `/tasks` | List tasks |
| POST | `/tasks` | Add a task (`{"title": "..."}`) |

## Screenshots

### 1. Docker image

**Multi-stage build: image size is only 45.5 MB**

<img src="01-docker-images.png.png" alt="Docker image size" width="100%">

### 2. Image registry (Amazon ECR)

**Images pushed to ECR, tagged with the commit SHA and `latest`**

<img src="03-ecr-repo.png.png" alt="ECR repository" width="100%">

### 3. ECS Fargate service

**Cluster `tm-cluster`: service Active, 2/2 tasks running**

<img src="04-ecs-cluster-service.png.png" alt="ECS cluster and service" width="100%">

**Fargate tasks in Running state**

<img src="05-ecs-tasks-running.png.png" alt="ECS tasks" width="100%">

**Rolling deployment completed, circuit breaker shows 0 failed tasks**

<img src="06-ecs-deployments.png.png" alt="ECS deployment" width="100%">

### 4. Load balancer

**Internet-facing Application Load Balancer, state Active**

<img src="08-alb-details.png.png" alt="ALB details" width="100%">

**Target group `tm-tg`: 2 targets Healthy, 0 Unhealthy**

<img src="07-target-group-healthy.png.png" alt="Target group healthy" width="100%">

**Application live through the ALB DNS after an automated deployment**

<img src="09-app-in-browser.png.png" alt="App in browser" width="100%">

### 5. CI/CD pipeline (GitHub Actions)

**Workflow runs. Earlier red runs were my debugging steps, the latest runs are green**

<img src="14-github-actions-green.png.png" alt="GitHub Actions runs" width="100%">

**Every pipeline step passed: build, Trivy scan, push to ECR, deploy to ECS**

<img src="15-pipeline-steps.png.png" alt="Pipeline steps" width="100%">

### 6. Monitoring and alerts

**Container logs in CloudWatch log group `/ecs/tm-task`**

<img src="10-cloudwatch-logs.png.png" alt="CloudWatch logs" width="100%">

**Alarms `tm-high-cpu` and `tm-unhealthy-hosts`, both with actions enabled**

<img src="11-cloudwatch-alarms.png.png" alt="CloudWatch alarms" width="100%">

**SNS email subscription confirmed**

<img src="12-sns-subscription.png.png" alt="SNS subscription" width="100%">

**Test alert email received from CloudWatch through SNS**

<img src="13-alarm-email.png.png" alt="Alarm email" width="100%">

## Challenges and Fixes
| Problem | Cause | Fix |
|---|---|---|
| ECS tasks kept restarting (circuit breaker) | Task security group allowed the wrong port, so ALB health checks timed out | Allowed port 8000 from the ALB security group |
| ALB unreachable from the internet | Subnet route table had no route to an Internet Gateway | Added a `0.0.0.0/0` route to the IGW |
| Pipeline failed to resolve the Trivy action | Upstream action version could not be resolved | Ran Trivy through its Docker image instead |
| Workflow did not trigger | Git repo was created in the wrong parent folder, so `.github` was not in the repo root | Re-initialized the repo in the project folder |

## Future Improvements
- RDS PostgreSQL for persistent data (currently in-memory)
- Terraform for infrastructure as code
- Spread tasks across multiple Availability Zones and run them in private subnets behind NAT
- HTTPS with an ACM certificate on the ALB
- OIDC-based GitHub to AWS authentication instead of access keys
- Migrate the workload to EKS

## Run Locally
```bash
docker build -t task-manager .
docker run -p 8000:8000 task-manager
curl localhost:8000/health
```
