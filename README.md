CloudGuard Deployment Guide
This guide describes how another developer can deploy CloudGuard in a
new AWS account. It follows the development architecture: Amazon Linux
2023 EC2, an EC2 IAM role, FastAPI/Uvicorn, React/Vite, and Nginx.
Status: EC2 and S3 workflows were tested in development. RDS
discovery and an RDS assignment helper exist, but RDS provisioning and
end-to-end RDS backup/restore were not completed. Confirm the
repository's actual dependencies and configuration before deployment.

1. Prerequisites
- AWS account and permissions to create EC2, IAM, VPC/security groups,
  S3, and AWS Backup resources.
- Git, SSH client, and AWS CLI on your workstation.
- CloudGuard source repository and an EC2 key pair.
- An AWS budget alert. EC2, EBS, S3, AWS Backup, snapshots, and
  restores can incur charges.
Choose one AWS region and use it consistently. Examples below use
us-east-2.
export AWS_REGION=us-east-2
aws configure
aws sts get-caller-identity
Do not put AWS access keys in the application. The EC2 instance should
use an attached IAM instance role.
2. Prepare AWS networking
In the AWS console, in your chosen region:
1. Select or create a VPC.
2. Ensure the application EC2 instance will be in a subnet with a route
   to an internet gateway if it needs direct public access.
3. Create a security group for the application.
4. Allow SSH TCP 22 only from your administrator IP.
5. Allow HTTP TCP 80 for testing; add HTTPS TCP 443 when TLS is
   configured.
6. Do not expose backend TCP 8000 or Vite TCP 5173 publicly.
7. For a future RDS database, use private subnets and a separate
   database security group. Allow the database port only from the
   CloudGuard EC2 security group.
The original development dashboard used HTTP. Configure HTTPS and access
controls before production use.
3. Create the EC2 IAM role
Create an IAM role with EC2 as its trusted service, attach the
required policies, and attach the role/instance profile to the
CloudGuard EC2 instance.

The application role needs only the permissions for features you enable.
These generally include:
- Read-only EC2, S3, and RDS discovery.
- AWS Backup read access for vaults, plans, jobs, recovery points, and
  restore jobs.
- AWS Backup write access for the backup/restore operations enabled in
  the API.
- iam:PassRole for the specific AWS Backup service role used by the
  application.
Create or verify the AWS Backup service role separately. AWS Backup uses
it to access protected resources. Use least-privilege policies and scope
resources/regions where supported; do not use AdministratorAccess as a
shortcut. Exact actions depend on the API operations in the version
being deployed.

After attaching the role, connect to EC2 and verify:
aws sts get-caller-identity
The identity should be an assumed EC2 role.
4. Launch and connect to EC2
Launch an Amazon Linux 2023 instance in the selected VPC/subnet with:
- The application security group.
- The EC2 IAM instance profile from Step 3.
- An encrypted EBS volume sized for the app and build.
- A key pair for SSH.
- A public IP only if direct public access is intended.
Connect:
ssh -i /path/to/key.pem ec2-user@YOUR_EC2_PUBLIC_IP
5. Install system packages
On EC2:
sudo dnf update -y
sudo dnf install -y git nginx python3 python3-pip
Install a supported Node.js/npm version using an approved Amazon Linux
2023-compatible method. Verify:
python3 --version
node --version
npm --version
Prefer Python 3.10 or later if the project's pinned dependencies support
it. The development environment used Python 3.9 and emitted a boto3
deprecation warning.
6. Clone the repository
Replace the example repository URL:
cd /home/ec2-user
git clone YOUR_GIT_REPOSITORY_URL CloudGuard
cd CloudGuard
ls
ls backend
ls frontend
7. Install and test the backend
cd /home/ec2-user/CloudGuard/backend
python3 -m venv /home/ec2-user/CloudGuard/venv
/home/ec2-user/CloudGuard/venv/bin/pip install --upgrade pip
/home/ec2-user/CloudGuard/venv/bin/pip install -r requirements.txt
If the app requires environment variables, use the names defined in its
configuration and store secrets securely. Do not commit secrets.

Compile the main modules:
/home/ec2-user/CloudGuard/venv/bin/python -m py_compile app/main.py app/routes/backup.py app/services/aws_backup.py
Test the backend in the foreground:
/home/ec2-user/CloudGuard/venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
In a second SSH session:
curl -s http://127.0.0.1:8000/health
Stop the foreground process with Ctrl+C after it responds successfully.
8. Configure systemd
sudo tee /etc/systemd/system/cloudguard.service > /dev/null <<'EOF'
[Unit]
Description=CloudGuard Backup Management API
After=network.target

[Service]
User=ec2-user
Group=ec2-user
WorkingDirectory=/home/ec2-user/CloudGuard/backend
Environment="PYTHONUNBUFFERED=1"
ExecStart=/home/ec2-user/CloudGuard/venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now cloudguard
sudo systemctl status cloudguard --no-pager
Verify:
curl -s http://127.0.0.1:8000/health
sudo journalctl -u cloudguard -n 50 --no-pager
Do not proceed until the service is active and the health endpoint
responds.
9. Build and publish the frontend
cd /home/ec2-user/CloudGuard/frontend
npm install
npm run build
sudo mkdir -p /usr/share/nginx/html
sudo cp -r dist/. /usr/share/nginx/html/
sudo chown -R nginx:nginx /usr/share/nginx/html
The deployed frontend should call API paths on the same origin (for
example /api/...). If the source has a hard-coded development API URL,
update it according to the project's actual configuration and rebuild.
10. Configure Nginx
sudo tee /etc/nginx/conf.d/cloudguard.conf > /dev/null <<'EOF'
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF
sudo nginx -t
sudo systemctl enable --now nginx
sudo systemctl restart nginx
Open http://YOUR_EC2_PUBLIC_IP. This HTTP configuration is for testing
only. Configure a domain and trusted HTTPS certificate, or another
approved TLS termination method, before production use.
11. Configure AWS Backup
In AWS Backup, in the same region as the protected resources:
1. Create a backup vault.
2. Create a backup plan with the required schedule and retention.
3. Verify the vault and lifecycle settings.
4. Create a backup selection for the intended resource ARNs.
5. Select the AWS Backup service role.
6. Verify permissions, including the application's narrowly scoped
   iam:PassRole permission where required.
Do not reuse account IDs, ARNs, plan IDs, or resource IDs from the
development account. Obtain them from the new account. Review costs and
retention requirements before enabling scheduled backups.
12. Verify the deployment
Run locally on EC2:
curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/api/backup/resources/ec2
curl -s http://127.0.0.1:8000/api/backup/resources/s3
curl -s http://127.0.0.1:8000/api/backup/resources/rds
curl -s "http://127.0.0.1:8000/api/backup/plans?region=us-east-2"
curl -s "http://127.0.0.1:8000/api/backup/jobs?region=us-east-2"
curl -s "http://127.0.0.1:8000/api/backup/recovery-points?region=us-east-2"
curl -s "http://127.0.0.1:8000/api/backup/restore/jobs?region=us-east-2"
Then open the dashboard and confirm that API-backed sections populate.

If the dashboard returns 502 Bad Gateway, inspect:
sudo systemctl status cloudguard --no-pager
sudo journalctl -u cloudguard -n 80 --no-pager
sudo nginx -t
sudo tail -n 80 /var/log/nginx/error.log
A 502 commonly means Nginx cannot reach the backend because the backend
failed to start or is not listening on the configured local port.
13. Test backup and restore
1. Start with read-only discovery endpoints.
2. Verify the intended vault, plan, resource ARNs, and IAM role.
3. Create or assign a backup selection only after reviewing the target
   resources.
4. Start a backup only when you accept the associated charges.
5. Confirm a completed recovery point exists.
6. Restore to a safe destination or new resource.
7. Verify the restored data.
8. Remove temporary test resources only after confirming that required
   data has been preserved.
Restores can create billable resources. EC2 restores can incur instance,
EBS, and snapshot charges. S3 restores can incur storage and request
charges.
RDS limitation
RDS discovery and an RDS backup-plan assignment helper exist, but RDS
provisioning and end-to-end backup/restore were not verified in
development. Treat RDS as unfinished until a real database, recovery
point, and restore have been successfully tested.
14. Production-readiness checklist
- Configure HTTPS and a trusted certificate.
- Add dashboard/API authentication and authorization.
- Restrict access to administrative endpoints.
- Reduce IAM permissions to least privilege.
- Keep databases private.
- Store secrets in an approved secret manager.
- Add audit logging, alerts, automated tests, and rollback procedures.
- Configure AWS Budgets and monitor Cost Explorer.
- Document backup retention and restore procedures.
- Keep the operating system, Python, Node.js, and dependencies
  patched.
15. Teardown and cost review
Before finishing a test deployment, review EC2 instances, EBS
volumes/snapshots, RDS instances/snapshots, S3 buckets, AWS Backup
recovery points, Elastic IPs, load balancers, NAT gateways, and current
billing.

Do not blindly delete backup vaults or recovery points. Retention,
vault-lock, or dependency settings may prevent deletion, and backups may
still be needed.
16. End-to-end CloudGuard workflow
This section explains how the deployed components work together, from a user opening the dashboard through backup monitoring and recovery.
A. Application startup and dashboard access
User's browser
     |
     | opens http://EC2_PUBLIC_IP (HTTPS should be used in production)
     v
Nginx on EC2 :80 / :443
     |
     +---- serves React production files
     |
     +---- forwards /api/* to 127.0.0.1:8000
                              |
                              v
                       FastAPI / Uvicorn
                              |
                              v
                     CloudGuard API routes
1. The EC2 instance starts.
2. systemd starts the cloudguard FastAPI service.
3. Nginx starts and serves the built React application.
4. The user opens the CloudGuard dashboard.
5. The React application requests inventory and backup information from /api/....
6. Nginx forwards those API requests to FastAPI on localhost.
7. FastAPI uses boto3 and the EC2 instance role to call AWS APIs.
8. The API returns JSON data and React renders the dashboard.
B. Resource discovery workflow
Dashboard
   |
   +--> GET /api/backup/resources/ec2 --> EC2 inventory APIs
   |
   +--> GET /api/backup/resources/s3  --> S3 inventory APIs
   |
   +--> GET /api/backup/resources/rds --> RDS inventory APIs
   |
   v
FastAPI formats resource data
   |
   v
Dashboard displays discovered resources
Resource discovery is intended to be read-only. A resource appearing in the dashboard does not automatically mean it is protected by an AWS Backup plan.
C. Backup configuration workflow
Administrator chooses backup configuration
                  |
                  v
        Select/create backup vault
                  |
                  v
         Select/create backup plan
                  |
                  v
       Create backup resource selection
                  |
                  v
        AWS Backup service role
                  |
                  v
          AWS Backup schedule
                  |
                  v
           Backup job starts
                  |
                  v
        Backup job completes/fails
                  |
                  v
          Recovery point stored
                  |
                  v
       CloudGuard displays job and
          recovery-point status
1. The administrator confirms the AWS region and target vault.
2. The administrator selects or creates a backup plan with an appropriate schedule and retention policy.
3. The intended resource ARNs are assigned to the plan using a valid AWS Backup service role.
4. AWS Backup runs according to the plan schedule, or an approved on-demand backup operation is started if supported and configured.
5. CloudGuard queries backup jobs and recovery points.
6. The dashboard displays the returned statuses.
Important: Creating a vault or plan alone does not protect a resource. A valid resource selection is also required. A scheduled plan may not create its first recovery point immediately; check the job history and schedule.
D. EC2 backup and restore workflow
EC2 instance
     |
     v
AWS Backup selection / backup plan
     |
     v
Backup job
     |
     v
EC2 recovery point (typically an AMI-based recovery point)
     |
     v
CloudGuard lists recovery points
     |
     v
Administrator selects recovery point
     |
     v
CloudGuard retrieves restore metadata
     |
     v
Administrator confirms restore request
     |
     v
AWS Backup StartRestoreJob
     |
     v
Restore job monitoring
     |
     v
New EC2 resource is created and verified
1. Confirm the EC2 instance is included in the backup selection.
2. Wait for a successful backup job.
3. Confirm the recovery point exists.
4. Select the recovery point in CloudGuard.
5. Review the restore metadata and destination networking settings.
6. Explicitly confirm the restore request.
7. Monitor the restore job until it completes or fails.
8. Verify the new EC2 instance, its volumes, networking, and application data.
A restore generally creates new billable resources. Verify the restored instance before stopping or deleting any test resources.
E. S3 backup and restore workflow
S3 bucket
    |
    v
AWS Backup selection / backup plan
    |
    v
Backup job
    |
    v
S3 recovery point
    |
    v
CloudGuard displays recovery point
    |
    v
Administrator requests restore
    |
    v
AWS Backup restore job
    |
    v
Destination bucket / restored objects
    |
    v
Verify objects and application data
1. Confirm the source bucket is included in an AWS Backup selection.
2. Wait for a successful backup job and recovery point.
3. Select the recovery point and submit a restore request with a valid destination.
4. Monitor the restore job.
5. Verify restored objects in the destination bucket.
Ensure the destination bucket exists and the required permissions are configured. Restored objects and destination storage can incur charges.
F. RDS workflow — planned, not verified
RDS database (not provisioned/tested in development)
            |
            v
RDS discovery endpoint
            |
            v
CloudGuard dashboard
            |
            v
Assign DB ARN to AWS Backup plan
            |
            v
AWS Backup job and RDS recovery point
            |
            v
Inspect actual restore metadata
            |
            v
Future RDS restore implementation and test
The project contains RDS discovery and an RDS backup-plan assignment helper/route. However, a real RDS instance was not successfully created in development. Therefore, RDS backup, recovery-point creation, and restore remain unverified. Do not present this workflow as production-ready until it has been tested with a real database.
G. Monitoring and troubleshooting workflow
AWS Backup jobs / restore jobs / recovery points
                         |
                         v
                  FastAPI endpoints
                         |
                         v
                  React dashboard
                         |
                         v
             Administrator reviews status
Useful checks on the EC2 host:
sudo systemctl status cloudguard --no-pager
sudo systemctl status nginx --no-pager
curl -s http://127.0.0.1:8000/health
sudo journalctl -u cloudguard -n 50 --no-pager
sudo nginx -t
If the browser shows 502 Bad Gateway, first verify that the FastAPI service is active and listening on 127.0.0.1:8000, then inspect the backend and Nginx logs.
H. Operational and cost-control workflow
1. Review backup schedules and retention before enabling them.
2. Monitor backup failures and restore-job failures.
3. Periodically test restores; a successful backup job alone does not prove that recovery will work.
4. Review AWS Billing and Cost Explorer.
5. Identify temporary EC2 restore instances, EBS volumes, S3 restore destinations, and other test resources.
6. Preserve required recovery points before deleting resources.
7. Stop or remove only resources that are no longer needed and whose data has been verified.