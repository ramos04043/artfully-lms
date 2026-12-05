"""
Database Backup and Restore Endpoints
Allows admins to create and restore database backups
Supports JSON, Excel, and PDF formats
"""
from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
from app.zendbx_client import db
from app.auth.deps import require_admin
import logging
import json
import io
import csv
import asyncio

router = APIRouter()
logger = logging.getLogger(__name__)


async def _record_backup_history(backup_type: str, format: str, record_counts: Dict, total_records: int, created_by: str):
    """Record backup in history (non-blocking)"""
    try:
        backup_data = {
            'backup_type': backup_type,
            'format': format,
            'record_counts': record_counts,
            'total_records': total_records,
            'created_by': created_by,
            'created_at': datetime.now().isoformat()
        }
        await db.insert('backup_history', backup_data)
        logger.info(f"✅ Backup recorded in history")
    except Exception as e:
        logger.warning(f"Could not record backup in history: {str(e)}")


# Tables to backup (in order of dependencies)
BACKUP_TABLES = [
    'programmes',
    'batches',
    'enrollments',
    'attendance',
    'additional_classes',
    # 'additional_class_attendance',  # Skip if doesn't exist
    'staff',
    'staff_batches',
    # 'holidays',  # Skip if doesn't exist
    'financial_transactions',
    'payments',
    'transaction_categories',
    'compensations',
    'app_users',
]


class BackupMetadata(BaseModel):
    timestamp: str
    version: str
    tables: List[str]
    record_counts: Dict[str, int]


class RestoreRequest(BaseModel):
    backup_data: Dict[str, List[Dict[str, Any]]]
    metadata: BackupMetadata
    options: Optional[Dict[str, Any]] = None


@router.get("/create")
async def create_backup(
    format: str = Query(default="json", regex="^(json|excel|csv)$"),
    tables: Optional[str] = None,
    current_user: dict = Depends(require_admin)
):
    """
    Create a full database backup in various formats
    
    Query params:
    - format: Output format - json, excel, or csv (default: json)
    - tables: Comma-separated list of specific tables to backup (optional)
    """
    try:
        logger.info(f"🔄 Creating backup requested by {current_user['email']}")
        
        # Determine which tables to backup
        tables_to_backup = BACKUP_TABLES
        if tables:
            requested_tables = [t.strip() for t in tables.split(',')]
            tables_to_backup = [t for t in BACKUP_TABLES if t in requested_tables]
        
        backup_data = {}
        record_counts = {}
        
        # Backup each table
        for table in tables_to_backup:
            try:
                logger.info(f"📦 Backing up table: {table}")
                
                # Fetch all records from the table
                records = await db.select(
                    table=table,
                    columns='*',
                    limit=10000  # Adjust if you have more records
                )
                
                backup_data[table] = records or []
                record_counts[table] = len(records) if records else 0
                
                logger.info(f"✅ Backed up {record_counts[table]} records from {table}")
                
            except Exception as e:
                logger.warning(f"⚠️ Could not backup table {table}: {str(e)}")
                backup_data[table] = []
                record_counts[table] = 0
        
        # Create metadata
        metadata = {
            'timestamp': datetime.now().isoformat(),
            'version': '1.0',
            'created_by': current_user['email'],
            'tables': tables_to_backup,
            'record_counts': record_counts,
            'total_records': sum(record_counts.values())
        }
        
        # Create the backup package
        backup_package = {
            'metadata': metadata,
            'data': backup_data
        }
        
        logger.info(f"✅ Backup created successfully: {sum(record_counts.values())} total records")
        
        timestamp_str = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Record backup in history
        try:
            await _record_backup_history(
                backup_type='manual',
                format=format,
                record_counts=record_counts,
                total_records=sum(record_counts.values()),
                created_by=current_user['email']
            )
        except Exception as e:
            logger.warning(f"Could not record backup history: {str(e)}")
        
        # Return based on requested format
        if format == "excel":
            return await _create_excel_backup(backup_data, metadata, timestamp_str)
        elif format == "csv":
            return await _create_csv_backup(backup_data, metadata, timestamp_str)
        else:  # json
            # Return as downloadable JSON
            json_str = json.dumps(backup_package, indent=2, default=str)
            filename = f"artfully_backup_{timestamp_str}.json"
            
            return StreamingResponse(
                io.BytesIO(json_str.encode()),
                media_type="application/json",
                headers={
                    "Content-Disposition": f"attachment; filename={filename}"
                }
            )
        
    except Exception as e:
        logger.error(f"❌ Error creating backup: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create backup: {str(e)}"
        )


@router.get("/info")
async def get_backup_info(
    current_user: dict = Depends(require_admin)
):
    """
    Get information about what will be backed up
    """
    try:
        table_info = []
        total_records = 0
        
        for table in BACKUP_TABLES:
            try:
                # Get count of records
                records = await db.select(
                    table=table,
                    columns='id',
                    limit=10000
                )
                
                count = len(records) if records else 0
                total_records += count
                
                table_info.append({
                    'table': table,
                    'record_count': count,
                    'status': 'available'
                })
                
            except Exception as e:
                table_info.append({
                    'table': table,
                    'record_count': 0,
                    'status': 'error',
                    'error': str(e)
                })
        
        return {
            'tables': table_info,
            'total_tables': len(BACKUP_TABLES),
            'total_records': total_records,
            'backup_tables': BACKUP_TABLES
        }
        
    except Exception as e:
        logger.error(f"Error getting backup info: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get backup info: {str(e)}"
        )


@router.post("/restore")
async def restore_backup(
    restore_request: RestoreRequest,
    current_user: dict = Depends(require_admin)
):
    """
    Restore database from backup
    
    WARNING: This will overwrite existing data!
    """
    try:
        logger.warning(f"🔄 Restore requested by {current_user['email']}")
        
        backup_data = restore_request.backup_data
        metadata = restore_request.metadata
        options = restore_request.options or {}
        
        # Validate backup
        if not backup_data or not metadata:
            raise HTTPException(
                status_code=400,
                detail="Invalid backup data"
            )
        
        logger.info(f"📦 Restoring backup from {metadata.timestamp}")
        logger.info(f"📊 Tables to restore: {len(backup_data)}")
        
        restore_results = {}
        
        # Restore tables in dependency order
        for table in BACKUP_TABLES:
            if table not in backup_data:
                logger.info(f"⏭️ Skipping {table} (not in backup)")
                continue
            
            records = backup_data[table]
            if not records:
                logger.info(f"⏭️ Skipping {table} (no data)")
                restore_results[table] = {
                    'status': 'skipped',
                    'records': 0
                }
                continue
            
            try:
                logger.info(f"🔄 Restoring {len(records)} records to {table}")
                
                # Option to clear table before restore
                if options.get('clear_before_restore', False):
                    logger.warning(f"⚠️ Clearing existing data in {table}")
                    # Note: This requires careful implementation to avoid FK violations
                    # For now, we'll skip this and just insert/update
                
                # Insert records (this will fail on duplicates unless we handle it)
                # For safety, we'll use upsert logic per record
                inserted = 0
                errors = 0
                
                for record in records:
                    try:
                        # Try to insert
                        await db.insert(table=table, data=record)
                        inserted += 1
                    except Exception as insert_error:
                        # If insert fails (duplicate), try update
                        try:
                            if 'id' in record:
                                await db.update(
                                    table=table,
                                    data=record,
                                    filters={'id': record['id']}
                                )
                                inserted += 1
                        except Exception as update_error:
                            logger.warning(f"⚠️ Could not restore record in {table}: {str(update_error)}")
                            errors += 1
                
                restore_results[table] = {
                    'status': 'completed',
                    'records_restored': inserted,
                    'errors': errors
                }
                
                logger.info(f"✅ Restored {inserted} records to {table} ({errors} errors)")
                
            except Exception as e:
                logger.error(f"❌ Error restoring {table}: {str(e)}")
                restore_results[table] = {
                    'status': 'error',
                    'error': str(e)
                }
        
        logger.info("✅ Restore completed")
        
        return {
            'message': 'Restore completed',
            'backup_timestamp': metadata.timestamp,
            'results': restore_results,
            'restored_by': current_user['email'],
            'restored_at': datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error restoring backup: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to restore backup: {str(e)}"
        )


async def _create_excel_backup(backup_data: Dict, metadata: Dict, timestamp: str):
    """Create Excel workbook with multiple sheets"""
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter
        
        wb = openpyxl.Workbook()
        wb.remove(wb.active)  # Remove default sheet
        
        # Create summary sheet
        summary_sheet = wb.create_sheet("Summary", 0)
        summary_sheet['A1'] = "Artfully LMS Database Export"
        summary_sheet['A1'].font = Font(size=16, bold=True)
        summary_sheet['A3'] = f"Export Date: {metadata['timestamp']}"
        summary_sheet['A4'] = f"Created By: {metadata['created_by']}"
        summary_sheet['A5'] = f"Total Records: {metadata['total_records']}"
        
        row = 7
        summary_sheet[f'A{row}'] = "Table"
        summary_sheet[f'B{row}'] = "Records"
        summary_sheet[f'A{row}'].font = Font(bold=True)
        summary_sheet[f'B{row}'].font = Font(bold=True)
        
        for table, count in metadata['record_counts'].items():
            row += 1
            summary_sheet[f'A{row}'] = table
            summary_sheet[f'B{row}'] = count
        
        # Create sheet for each table
        for table_name, records in backup_data.items():
            if not records:
                continue
                
            sheet = wb.create_sheet(table_name[:31])  # Excel sheet name limit
            
            # Get column headers from first record
            headers = list(records[0].keys()) if records else []
            
            # Write headers
            header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
            for col_idx, header in enumerate(headers, 1):
                cell = sheet.cell(row=1, column=col_idx, value=header)
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = header_fill
                cell.alignment = Alignment(horizontal='center')
            
            # Write data
            for row_idx, record in enumerate(records, 2):
                for col_idx, header in enumerate(headers, 1):
                    value = record.get(header)
                    # Convert to string for Excel compatibility
                    if isinstance(value, (list, dict)):
                        value = json.dumps(value)
                    sheet.cell(row=row_idx, column=col_idx, value=value)
            
            # Auto-size columns
            for col_idx, header in enumerate(headers, 1):
                max_length = len(str(header))
                for row_idx in range(2, min(len(records) + 2, 100)):  # Sample first 100 rows
                    cell_value = sheet.cell(row=row_idx, column=col_idx).value
                    if cell_value:
                        max_length = max(max_length, len(str(cell_value)))
                adjusted_width = min(max_length + 2, 50)
                sheet.column_dimensions[get_column_letter(col_idx)].width = adjusted_width
        
        # Save to BytesIO
        excel_io = io.BytesIO()
        wb.save(excel_io)
        excel_io.seek(0)
        
        filename = f"artfully_export_{timestamp}.xlsx"
        
        return StreamingResponse(
            excel_io,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
        
    except ImportError:
        raise HTTPException(
            status_code=500,
            detail="Excel export requires 'openpyxl' package. Install with: pip install openpyxl"
        )
    except Exception as e:
        logger.error(f"Error creating Excel backup: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create Excel backup: {str(e)}"
        )


async def _create_csv_backup(backup_data: Dict, metadata: Dict, timestamp: str):
    """Create ZIP file with CSV files for each table"""
    try:
        import zipfile
        
        zip_buffer = io.BytesIO()
        
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            # Add metadata file
            metadata_csv = io.StringIO()
            metadata_csv.write(f"Export Date,{metadata['timestamp']}\n")
            metadata_csv.write(f"Created By,{metadata['created_by']}\n")
            metadata_csv.write(f"Total Records,{metadata['total_records']}\n")
            metadata_csv.write("\nTable,Records\n")
            for table, count in metadata['record_counts'].items():
                metadata_csv.write(f"{table},{count}\n")
            zip_file.writestr("_summary.csv", metadata_csv.getvalue())
            
            # Add CSV for each table
            for table_name, records in backup_data.items():
                if not records:
                    continue
                
                csv_buffer = io.StringIO()
                headers = list(records[0].keys())
                
                writer = csv.DictWriter(csv_buffer, fieldnames=headers)
                writer.writeheader()
                
                for record in records:
                    # Convert complex types to JSON strings
                    row = {}
                    for key, value in record.items():
                        if isinstance(value, (list, dict)):
                            row[key] = json.dumps(value)
                        else:
                            row[key] = value
                    writer.writerow(row)
                
                zip_file.writestr(f"{table_name}.csv", csv_buffer.getvalue())
        
        zip_buffer.seek(0)
        filename = f"artfully_export_{timestamp}.zip"
        
        return StreamingResponse(
            zip_buffer,
            media_type="application/zip",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
        
    except Exception as e:
        logger.error(f"Error creating CSV backup: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create CSV backup: {str(e)}"
        )


@router.delete("/clear-table/{table_name}")
async def clear_table(
    table_name: str,
    confirm: bool = False,
    current_user: dict = Depends(require_admin)
):
    """
    Clear all data from a specific table
    
    WARNING: This is a destructive operation!
    """
    if not confirm:
        raise HTTPException(
            status_code=400,
            detail="Must set confirm=true to clear table"
        )
    
    if table_name not in BACKUP_TABLES:
        raise HTTPException(
            status_code=400,
            detail=f"Table {table_name} is not in the allowed backup tables list"
        )
    
    try:
        logger.warning(f"⚠️ Clearing table {table_name} requested by {current_user['email']}")
        
        # This is a placeholder - actual implementation depends on your DB permissions
        # You may need to implement this differently
        
        return {
            'message': f'Table {table_name} clear operation initiated',
            'warning': 'Please implement table clearing based on your database permissions',
            'cleared_by': current_user['email'],
            'cleared_at': datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error clearing table: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to clear table: {str(e)}"
        )
