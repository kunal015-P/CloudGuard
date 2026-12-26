
import boto3
import uuid
from botocore.exceptions import ClientError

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


def get_rds_instances():
    rds = boto3.client("rds", region_name=EC2_REGION)

    paginator = rds.get_paginator("describe_db_instances")

    databases = []

    for page in paginator.paginate():
        for db in page.get("DBInstances", []):

            databases.append({
                "db_instance_identifier": db.get("DBInstanceIdentifier"),
                "engine": db.get("Engine"),
                "engine_version": db.get("EngineVersion"),
                "status": db.get("DBInstanceStatus"),
                "instance_class": db.get("DBInstanceClass"),
                "storage_gb": db.get("AllocatedStorage"),
                "multi_az": db.get("MultiAZ"),
                "backup_retention_days": db.get("BackupRetentionPeriod"),
                "availability_zone": db.get("AvailabilityZone"),
                "arn": db.get("DBInstanceArn")
            })

    return databases

def get_s3_buckets():
    s3 = boto3.client("s3")

    response = s3.list_buckets()
    buckets = []

    for bucket in response.get("Buckets", []):
        bucket_name = bucket["Name"]

        location = s3.get_bucket_location(
            Bucket=bucket_name
        ).get("LocationConstraint") or "us-east-1"

        versioning = s3.get_bucket_versioning(
            Bucket=bucket_name
        )

        try:
            encryption = s3.get_bucket_encryption(Bucket=bucket_name)
            encryption_enabled = True
        except ClientError as error:
            if error.response["Error"]["Code"] == "ServerSideEncryptionConfigurationNotFoundError":
                encryption_enabled = False
            else:
                raise

        buckets.append({
            "name": bucket_name,
            "region": location,
            "creation_date": (
                bucket["CreationDate"].isoformat()
                if bucket.get("CreationDate") else None
            ),
            "versioning": versioning.get("Status", "Disabled"),
            "encryption_enabled": encryption_enabled
        })

    return buckets

def get_s3_buckets():
    s3 = boto3.client("s3")

    response = s3.list_buckets()
    buckets = []

    for bucket in response.get("Buckets", []):
        bucket_name = bucket["Name"]

        location = s3.get_bucket_location(
            Bucket=bucket_name
        ).get("LocationConstraint") or "us-east-1"

        versioning = s3.get_bucket_versioning(
            Bucket=bucket_name
        )

        try:
            s3.get_bucket_encryption(Bucket=bucket_name)
            encryption_enabled = True

        except ClientError as error:
            code = error.response["Error"]["Code"]

            if code == "ServerSideEncryptionConfigurationNotFoundError":
                encryption_enabled = False
            else:
                raise

        buckets.append({
            "name": bucket_name,
            "region": location,
            "creation_date": (
                bucket["CreationDate"].isoformat()
                if bucket.get("CreationDate") else None
            ),
            "versioning": versioning.get("Status", "Disabled"),
            "encryption_enabled": encryption_enabled
        })

    return buckets

def get_restore_metadata(
    recovery_point_arn,
    vault_name,
    region_name="us-east-2"
):
    client = get_backup_client(region_name)

    response = client.get_recovery_point_restore_metadata(
        BackupVaultName=vault_name,
        RecoveryPointArn=recovery_point_arn
    )

    return {
        "recovery_point_arn": response.get("RecoveryPointArn"),
        "resource_type": response.get("ResourceType"),
        "restore_metadata": response.get("RestoreMetadata", {})
    }

def start_ec2_restore(
    recovery_point_arn,
    metadata,
    iam_role_arn,
    region_name="us-east-2"
):
    client = get_backup_client(region_name)

    # Remove references to the original network interface.
    metadata = metadata.copy()
    metadata.pop("NetworkInterfaces", None)

    # Preserve the subnet and security group configuration.
    metadata["SubnetId"] = "subnet-0024f7ceacce73bb5"

    metadata["SecurityGroupIds"] = '["sg-07952cf8f574d0393"]'

    # Avoid attaching the original application role automatically.
    metadata.pop("IamInstanceProfileName", None)

    response = client.start_restore_job(
        RecoveryPointArn=recovery_point_arn,
        Metadata=metadata,
        IamRoleArn=iam_role_arn,
        IdempotencyToken=str(uuid.uuid4())
    )

    return {
        "restore_job_id": response.get("RestoreJobId"),
        "status": "submitted"
    }


def get_restore_job(restore_job_id, region_name="us-east-2"):
    client = get_backup_client(region_name)

    response = client.describe_restore_job(
        RestoreJobId=restore_job_id
    )

    return {
        "restore_job_id": response.get("RestoreJobId"),
        "status": response.get("Status"),
        "status_message": response.get("StatusMessage"),
        "resource_type": response.get("ResourceType"),
        "created_resource_arn": response.get("CreatedResourceArn"),
        "creation_date": (
            response["CreationDate"].isoformat()
            if response.get("CreationDate") else None
        ),
        "completion_date": (
            response["CompletionDate"].isoformat()
            if response.get("CompletionDate") else None
        )
    }


def get_restore_jobs(region_name="us-east-2"):
    client = get_backup_client(region_name)

    paginator = client.get_paginator("list_restore_jobs")

    jobs = []

    for page in paginator.paginate():
        for job in page.get("RestoreJobs", []):
            jobs.append({
                "restore_job_id": job.get("RestoreJobId"),
                "status": job.get("Status"),
                "resource_type": job.get("ResourceType"),
                "created_resource_arn": job.get("CreatedResourceArn"),
                "creation_date": (
                    job["CreationDate"].isoformat()
                    if job.get("CreationDate") else None
                ),
                "completion_date": (
                    job["CompletionDate"].isoformat()
                    if job.get("CompletionDate") else None
                )
            })

    return jobs

def assign_rds_to_backup_plan(
    plan_id,
    db_instance_arn,
    iam_role_arn,
    selection_name="CloudGuard-RDS-Selection",
    region_name=EC2_REGION
):
    """Assign an RDS database to an existing AWS Backup plan."""

    if not db_instance_arn.startswith(
        f"arn:aws:rds:{region_name}:"
    ) or ":db:" not in db_instance_arn:
        raise ValueError("Invalid RDS database ARN for the selected region")

    client = get_backup_client(region_name)

    response = client.create_backup_selection(
        BackupPlanId=plan_id,
        BackupSelection={
            "SelectionName": selection_name,
            "IamRoleArn": iam_role_arn,
            "Resources": [db_instance_arn]
        }
    )

    return {
        "selection_id": response.get("SelectionId"),
        "selection_name": selection_name,
        "plan_id": plan_id,
        "database_arn": db_instance_arn,
        "region": region_name
    }
