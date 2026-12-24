
import boto3

# Existing backup resources are in Virginia.
BACKUP_REGION = "us-east-1"

# CloudGuard EC2 host and EC2 inventory are in Ohio.
EC2_REGION = "us-east-2"


def get_backup_client(region_name=BACKUP_REGION):
    return boto3.client("backup", region_name=region_name)


def get_backup_vaults(region_name=BACKUP_REGION):
    client = get_backup_client(region_name)
    paginator = client.get_paginator("list_backup_vaults")
    vaults = []

    for page in paginator.paginate():
        for vault in page.get("BackupVaultList", []):
            creation_date = vault.get("CreationDate")

            vaults.append({
                "name": vault.get("BackupVaultName"),
                "arn": vault.get("BackupVaultArn"),
                "region": region_name,
                "creation_date": (
                    creation_date.isoformat() if creation_date else None
                ),
                "recovery_points": vault.get("NumberOfRecoveryPoints", 0)
            })

    return vaults


def get_backup_plans(region_name=BACKUP_REGION):
    client = get_backup_client(region_name)
    paginator = client.get_paginator("list_backup_plans")
    plans = []

    for page in paginator.paginate():
        for plan in page.get("BackupPlansList", []):
            creation_date = plan.get("CreationDate")

            plans.append({
                "name": plan.get("BackupPlanName"),
                "id": plan.get("BackupPlanId"),
                "arn": plan.get("BackupPlanArn"),
                "region": region_name,
                "creation_date": (
                    creation_date.isoformat() if creation_date else None
                ),
                "version_id": plan.get("VersionId")
            })

    return plans


def get_backup_jobs(region_name=BACKUP_REGION):
    client = get_backup_client(region_name)
    paginator = client.get_paginator("list_backup_jobs")
    jobs = []

    for page in paginator.paginate():
        for job in page.get("BackupJobs", []):
            creation_date = job.get("CreationDate")
            completion_date = job.get("CompletionDate")

            jobs.append({
                "job_id": job.get("BackupJobId"),
                "resource_type": job.get("ResourceType"),
                "resource_arn": job.get("ResourceArn"),
                "state": job.get("State"),
                "region": region_name,
                "creation_date": (
                    creation_date.isoformat() if creation_date else None
                ),
                "completion_date": (
                    completion_date.isoformat() if completion_date else None
                ),
                "percent_done": job.get("PercentDone"),
                "status_message": job.get("StatusMessage")
            })

    return jobs


def get_recovery_points(region_name=BACKUP_REGION):
    client = get_backup_client(region_name)
    paginator = client.get_paginator(
        "list_recovery_points_by_backup_vault"
    )
    recovery_points = []

    for vault in get_backup_vaults(region_name):
        vault_name = vault["name"]

        for page in paginator.paginate(BackupVaultName=vault_name):
            for point in page.get("RecoveryPoints", []):
                creation_date = point.get("CreationDate")

                recovery_points.append({
                    "recovery_point_arn": point.get("RecoveryPointArn"),
                    "resource_arn": point.get("ResourceArn"),
                    "resource_type": point.get("ResourceType"),
                    "backup_vault_name": vault_name,
                    "region": region_name,
                    "status": point.get("Status"),
                    "creation_date": (
                        creation_date.isoformat()
                        if creation_date else None
                    ),
                    "backup_size_bytes": point.get("BackupSizeInBytes")
                })

    return recovery_points


def create_backup_vault(vault_name, region_name=BACKUP_REGION):
    client = get_backup_client(region_name)

    response = client.create_backup_vault(
        BackupVaultName=vault_name
    )

    return {
        "name": vault_name,
        "arn": response.get("BackupVaultArn"),
        "region": region_name,
        "status": "created"
    }


def create_backup_plan(
    plan_name,
    vault_name,
    frequency,
    retention_days,
    region_name=BACKUP_REGION
):
    client = get_backup_client(region_name)

    if frequency == "daily":
        schedule = "cron(0 5 ? * * *)"
    elif frequency == "weekly":
        schedule = "cron(0 5 ? * MON *)"
    else:
        raise ValueError("Frequency must be daily or weekly")

    response = client.create_backup_plan(
        BackupPlan={
            "BackupPlanName": plan_name,
            "Rules": [
                {
                    "RuleName": f"{plan_name}-Rule",
                    "TargetBackupVaultName": vault_name,
                    "ScheduleExpression": schedule,
                    "StartWindowMinutes": 60,
                    "CompletionWindowMinutes": 180,
                    "Lifecycle": {
                        "DeleteAfterDays": retention_days
                    }
                }
            ]
        }
    )

    return {
        "plan_name": plan_name,
        "plan_id": response.get("BackupPlanId"),
        "plan_arn": response.get("BackupPlanArn"),
        "version_id": response.get("VersionId"),
        "region": region_name,
        "frequency": frequency,
        "retention_days": retention_days,
        "schedule": schedule
    }


def get_ec2_instances():
    ec2 = boto3.client("ec2", region_name=EC2_REGION)
    account_id = boto3.client("sts").get_caller_identity()["Account"]

    paginator = ec2.get_paginator("describe_instances")
    instances = []

    for page in paginator.paginate():
        for reservation in page.get("Reservations", []):
            for instance in reservation.get("Instances", []):
                name = next(
                    (
                        tag["Value"]
                        for tag in instance.get("Tags", [])
                        if tag["Key"] == "Name"
                    ),
                    None
                )

                instance_id = instance.get("InstanceId")

                instances.append({
                    "instance_id": instance_id,
                    "name": name,
                    "instance_type": instance.get("InstanceType"),
                    "state": instance.get("State", {}).get("Name"),
                    "private_ip": instance.get("PrivateIpAddress"),
                    "availability_zone": (
                        instance.get("Placement", {}).get("AvailabilityZone")
                    ),
                    "resource_arn": (
                        f"arn:aws:ec2:{EC2_REGION}:"
                        f"{account_id}:instance/{instance_id}"
                    )
                })

    return instances
