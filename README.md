# Containerized Flask App on AWS ECS Fargate with CI/CD

A Flask API packaged with Docker and deployed on **AWS ECS Fargate** behind an **Application Load Balancer**. Every push to `main` automatically builds, scans, publishes and deploys a new version through **GitHub Actions**. Logs and alarms are monitored in **CloudWatch** with **SNS** email alerts.

## Architecture

![Architecture](file:///C:/Users/DELL/Downloads/architecture.svg)

<details>
<summary>Text version of the architecture</summary>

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

</details>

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

### Application running behind the ALB
![App](screenshots/09-app-in-browser.png)

### ECS service and running tasks
![ECS](screenshots/04-ecs-cluster-service.png)
![Tasks](screenshots/05-ecs-tasks-running.png)

### Load balancer targets healthy
![Targets](screenshots/07-target-group-healthy.png)

### CI/CD pipeline
![Actions](screenshots/14-github-actions-green.png)
![Steps](screenshots/15-pipeline-steps.png)

### Monitoring and alerts
![Alarms](screenshots/11-cloudwatch-alarms.png)
![Logs](screenshots/10-cloudwatch-logs.png)
![Email](screenshots/13-alarm-email.png)

### Docker image size
![Docker](screenshots/01-docker-images.png)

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
