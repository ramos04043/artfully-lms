"""
Backup History Management
Stores backup metadata and allows viewing backup history
"""
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
from app.zendbx_client import db
from app.auth.deps import require_admin
import logging

router = APIRouter()
logger = logging.getLogger(__name__)


class BackupRecord(BaseModel):
    backup_type: str  # 'manual', 'daily', 'weekly', 'monthly'
    format: str  # 'json', 'excel', 'csv'
    file_size: Optional[int] = None
    record_counts: Dict[str, int]
    total_records: int
    created_by: str
    notes: Optional[str] = None


@router.post("/record")
async def record_backup(
    backup: BackupRecord,
    current_user: dict = Depends(require_admin)
):
    """
    Record a backup in history
    """
    try:
        backup_data = {
            'backup_type': backup.backup_type,
            'format': backup.format,
            'file_size': backup.file_size,
            'record_counts': backup.record_counts,
            'total_records': backup.total_records,
            'created_by': backup.created_by,
            'notes': backup.notes,
            'created_at': datetime.now().isoformat()
        }
        
        # Store in backup_history table (we'll create this)
        result = await db.insert('backup_history', backup_data)
        
        logger.info(f"✅ Backup recorded: {backup.backup_type} - {backup.total_records} records")
        
        return {
            'success': True,
            'message': 'Backup recorded successfully',
            'backup': result[0] if result else backup_data
        }
        
    except Exception as e:
        logger.error(f"Error recording backup: {str(e)}")
        # Don't fail the backup if recording fails
        return {
            'success': False,
            'message': f'Failed to record backup: {str(e)}'
        }


@router.get("/list")
async def list_backups(
    backup_type: Optional[str] = None,
    limit: int = 50,
    current_user: dict = Depends(require_admin)
):
    """
    Get backup history
    """
    try:
        filters = {}
        if backup_type:
            filters['backup_type'] = backup_type
        
        backups = await db.select(
            'backup_history',
            columns='*',
            filters=filters if filters else None,
            order_by='created_at.desc',
            limit=limit
        )
        
        return {
            'backups': backups or [],
            'total': len(backups) if backups else 0
        }
        
    except Exception as e:
        logger.warning(f"Could not load backup history: {str(e)}")
        # Return empty list if table doesn't exist yet
        return {
            'backups': [],
            'total': 0
        }


@router.get("/stats")
async def get_backup_stats(
    current_user: dict = Depends(require_admin)
):
    """
    Get backup statistics
    """
    try:
        backups = await db.select(
            'backup_history',
            columns='*',
            limit=1000
        )
        
        if not backups:
            return {
                'total_backups': 0,
                'last_backup': None,
                'backup_types': {}
            }
        
        # Calculate stats
        backup_types = {}
        for backup in backups:
            type_name = backup.get('backup_type', 'unknown')
            if type_name not in backup_types:
                backup_types[type_name] = 0
            backup_types[type_name] += 1
        
        # Sort by date
        sorted_backups = sorted(backups, key=lambda x: x.get('created_at', ''), reverse=True)
        
        return {
            'total_backups': len(backups),
            'last_backup': sorted_backups[0] if sorted_backups else None,
            'backup_types': backup_types,
            'recent_backups': sorted_backups[:10]
        }
        
    except Exception as e:
        logger.warning(f"Could not load backup stats: {str(e)}")
        return {
            'total_backups': 0,
            'last_backup': None,
            'backup_types': {}
        }


@router.delete("/{backup_id}")
async def delete_backup_record(
    backup_id: str,
    current_user: dict = Depends(require_admin)
):
    """
    Delete a backup record from history
    """
    try:
        await db.delete(
            'backup_history',
            filters={'id': backup_id}
        )
        
        return {
            'success': True,
            'message': 'Backup record deleted'
        }
        
    except Exception as e:
        logger.error(f"Error deleting backup record: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to delete backup record: {str(e)}"
        )
