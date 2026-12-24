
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
    get_ec2_instances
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
