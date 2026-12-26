import boto3
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from botocore.exceptions import BotoCoreError, ClientError


from app.services.aws_backup import (
    get_backup_vaults,
    get_backup_plans,
    get_backup_jobs,
    get_recovery_points,
    create_backup_vault,
    create_backup_plan,
    get_ec2_instances,
    get_rds_instances,
    get_s3_buckets,
    get_restore_metadata,
    start_ec2_restore,
    get_restore_job,
    get_restore_jobs,
    assign_rds_to_backup_plan
)

router = APIRouter(
    prefix="/api/backup",
    tags=["AWS Backup"]
)


class CreateVaultRequest(BaseModel):
    vault_name: str = Field(
        min_length=2,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_-]+$"
    )

    region: str = "us-east-1"


class CreateBackupPlanRequest(BaseModel):
    plan_name: str = Field(
        min_length=3,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_-]+$"
    )

    vault_name: str = "CloudGuard-Vault"

    frequency: str = Field(
        pattern=r"^(daily|weekly)$"
    )

    retention_days: int = Field(
        ge=1,
        le=3650
    )

    region: str = "us-east-1"


@router.get("/vaults")
def list_vaults(region: str = "us-east-1"):
    try:
        vaults = get_backup_vaults(region)

        return {
            "status": "success",
            "region": region,
            "total_vaults": len(vaults),
            "vaults": vaults
        }

    except (BotoCoreError, ClientError) as error:
        raise HTTPException(status_code=502, detail=str(error))


@router.get("/plans")
def list_plans(region: str = "us-east-1"):
    try:
        plans = get_backup_plans(region)

        return {
            "status": "success",
            "region": region,
            "total_plans": len(plans),
            "plans": plans
        }

    except (BotoCoreError, ClientError) as error:
        raise HTTPException(status_code=502, detail=str(error))


@router.get("/jobs")
def list_backup_jobs(region: str = "us-east-1"):
    try:
        jobs = get_backup_jobs(region)

        return {
            "status": "success",
            "region": region,
            "total_jobs": len(jobs),
            "jobs": jobs
        }

    except (BotoCoreError, ClientError) as error:
        raise HTTPException(status_code=502, detail=str(error))


@router.get("/recovery-points")
def list_recovery_points(region: str = "us-east-1"):
    try:
        points = get_recovery_points(region)

        return {
            "status": "success",
            "region": region,
            "total_recovery_points": len(points),
            "recovery_points": points
        }

    except (BotoCoreError, ClientError) as error:
        raise HTTPException(status_code=502, detail=str(error))


@router.post("/vaults")
def create_vault(request: CreateVaultRequest):
    try:
        result = create_backup_vault(
            request.vault_name,
            region_name=request.region
        )

        return {
            "status": "success",
            "vault": result
        }

    except (BotoCoreError, ClientError) as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.post("/plans")
def create_plan(request: CreateBackupPlanRequest):
    try:
        result = create_backup_plan(
            plan_name=request.plan_name,
            vault_name=request.vault_name,
            frequency=request.frequency,
            retention_days=request.retention_days,
            region_name=request.region
        )

        return {
            "status": "success",
            "backup_plan": result
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except (BotoCoreError, ClientError) as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.get("/resources/ec2")
def list_ec2_instances():
    try:
        instances = get_ec2_instances()

        return {
            "status": "success",
            "total_instances": len(instances),
            "instances": instances
        }

    except (BotoCoreError, ClientError) as error:
        raise HTTPException(
            status_code=502,
            detail=str(error)
        )

@router.get("/summary")
def backup_summary(region: str = "us-east-2"):
    try:
        jobs = get_backup_jobs(region)
        recovery_points = get_recovery_points(region)

        total_jobs = len(jobs)
        pending_jobs = sum(
            1 for job in jobs
            if job.get("state") == "PENDING"
        )
        completed_jobs = sum(
            1 for job in jobs
            if job.get("state") == "COMPLETED"
        )

        failed_jobs = sum(
            1 for job in jobs
            if job.get("state") == "FAILED"
        )

        running_states = [
            "CREATED",
            "PENDING",
            "RUNNING"
        ]

        running_jobs = sum(
            1 for job in jobs
            if job.get("state") in running_states
        )

        total_backup_size = sum(
            point.get("backup_size_bytes") or 0
            for point in recovery_points
        )

        return {
            "status": "success",
            "region": region,
            "summary": {
                "total_jobs": total_jobs,
                "completed_jobs": completed_jobs,
                "failed_jobs": failed_jobs,
                "running_jobs": running_jobs,
                "other_jobs": (
                    total_jobs
                    - completed_jobs
                    - failed_jobs
                    - running_jobs
                ),
                "total_recovery_points": len(recovery_points),
                "total_backup_size_bytes": total_backup_size,
                "total_backup_size_gb": round(
                    total_backup_size / (1024 ** 3), 2
                )
            }
        }

    except (BotoCoreError, ClientError) as error:
        raise HTTPException(
            status_code=502,
            detail=str(error)
        )

@router.get("/jobs/{job_id}")
def get_backup_job_details(
    job_id: str,
    region: str = "us-east-2"
):
    try:
        client = boto3.client("backup", region_name=region)

        response = client.describe_backup_job(
            BackupJobId=job_id
        )

        job = response

        return {
            "status": "success",
            "job": {
                "job_id": job.get("BackupJobId"),
                "resource_arn": job.get("ResourceArn"),
                "resource_type": job.get("ResourceType"),
                "state": job.get("State"),
                "percent_done": job.get("PercentDone"),
                "backup_vault_name": job.get("BackupVaultName"),
                "creation_date": (
                    job["CreationDate"].isoformat()
                    if job.get("CreationDate") else None
                ),
                "completion_date": (
                    job["CompletionDate"].isoformat()
                    if job.get("CompletionDate") else None
                ),
                "status_message": job.get("StatusMessage")
            }
        }

    except (BotoCoreError, ClientError) as error:
        raise HTTPException(status_code=502, detail=str(error))

@router.get("/resources/rds")
def list_rds_instances():
    try:
        databases = get_rds_instances()

        return {
            "status": "success",
            "total_databases": len(databases),
            "databases": databases
        }

    except (BotoCoreError, ClientError) as error:
        raise HTTPException(
            status_code=502,
            detail=str(error)
        )

@router.get("/resources/s3")
def list_s3_buckets():
    try:
        buckets = get_s3_buckets()

        return {    
            "status": "success",
            "total_buckets": len(buckets),
            "buckets": buckets
        }

    except (BotoCoreError, ClientError) as error:
        raise HTTPException(status_code=502, detail=str(error))

@router.get("/restore-metadata")
def retrieve_restore_metadata(
    recovery_point_arn: str,
    vault_name: str = "CloudGuard-Vault-Ohio",
    region: str = "us-east-2"
):
    try:
        result = get_restore_metadata(
            recovery_point_arn=recovery_point_arn,
            vault_name=vault_name,
            region_name=region
        )

        return {
            "status": "success",
            "data": result
        }

    except (BotoCoreError, ClientError) as error:
        raise HTTPException(
            status_code=502,
            detail=str(error)
        )

from pydantic import BaseModel, Field


class RestoreEC2Request(BaseModel):
    recovery_point_arn: str
    iam_role_arn: str
    region: str = "us-east-2"
    confirm_restore: bool = False


@router.post("/restore/ec2")
def restore_ec2(request: RestoreEC2Request):

    if not request.confirm_restore:
        raise HTTPException(
            status_code=400,
            detail="Explicit restore confirmation is required"
        )

    try:
        client = boto3.client(
            "backup",
            region_name=request.region
        )

        metadata_response = client.get_recovery_point_restore_metadata(
            BackupVaultName="CloudGuard-Vault-Ohio",
            RecoveryPointArn=request.recovery_point_arn
        )

        metadata = metadata_response.get("RestoreMetadata", {})

        result = start_ec2_restore(
            recovery_point_arn=request.recovery_point_arn,
            metadata=metadata,
            iam_role_arn=request.iam_role_arn,
            region_name=request.region
        )

        return {
            "status": "success",
            "restore": result
        }

    except (BotoCoreError, ClientError) as error:
        raise HTTPException(status_code=502, detail=str(error))


@router.get("/restore/jobs")
def list_restore_jobs(region: str = "us-east-2"):
    try:
        jobs = get_restore_jobs(region)

        return {
            "status": "success",
            "total_jobs": len(jobs),
            "jobs": jobs
        }

    except (BotoCoreError, ClientError) as error:
        raise HTTPException(status_code=502, detail=str(error))


@router.get("/restore/jobs/{restore_job_id}")
def retrieve_restore_job(
    restore_job_id: str,
    region: str = "us-east-2"
):
    try:
        job = get_restore_job(restore_job_id, region)

        return {
            "status": "success",
            "job": job
        }

    except (BotoCoreError, ClientError) as error:
        raise HTTPException(status_code=502, detail=str(error))

class RDSBackupAssignmentRequest(BaseModel):
    plan_id: str
    db_instance_arn: str
    iam_role_arn: str
    selection_name: str = "CloudGuard-RDS-Selection"
    region: str = "us-east-2"
    confirm_assignment: bool = False


@router.post("/assignments/rds")
def assign_rds_backup(request: RDSBackupAssignmentRequest):

    if not request.confirm_assignment:
        raise HTTPException(
            status_code=400,
            detail="Set confirm_assignment=true to confirm the assignment."
        )

    try:
        result = assign_rds_to_backup_plan(
            plan_id=request.plan_id,
            db_instance_arn=request.db_instance_arn,
            iam_role_arn=request.iam_role_arn,
            selection_name=request.selection_name,
            region_name=request.region
        )

        return {
            "status": "success",
            "message": "RDS database assigned to backup plan.",
            "data": result
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    except (ClientError, BotoCoreError) as e:
        raise HTTPException(status_code=500, detail=str(e))


