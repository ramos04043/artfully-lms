from fastapi import APIRouter

# Import endpoint routers
from app.api.v1.endpoints import (
    attendance, payments, enrollment, expenses, staff, 
    automation, staff_auth_fix, database, migrations, batch_students, finance,
    compensations, additional_classes, holidays, direct_auth, backup, backup_history
)

api_router = APIRouter()

# Include implemented routers
api_router.include_router(direct_auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(attendance.router, prefix="/attendance", tags=["Attendance"])
api_router.include_router(payments.router, prefix="/payments", tags=["Payments"])
api_router.include_router(enrollment.router, prefix="/enrollment", tags=["Enrollment"])
api_router.include_router(expenses.router, prefix="/expenses", tags=["Expenses"])
api_router.include_router(staff.router, prefix="/staff", tags=["Staff"])
api_router.include_router(automation.router, prefix="/automation", tags=["Automation"])
api_router.include_router(staff_auth_fix.router, prefix="/staff-auth-fix", tags=["Staff Auth Fix"])
api_router.include_router(database.router, prefix="/db", tags=["Database Proxy"])
api_router.include_router(migrations.router, prefix="/migrations", tags=["Database Migrations"])
api_router.include_router(batch_students.router, prefix="/batch-management", tags=["Batch Management"])
api_router.include_router(finance.router, prefix="/finance", tags=["Finance"])
api_router.include_router(compensations.router, prefix="/compensations", tags=["Compensations"])
api_router.include_router(additional_classes.router, prefix="/additional-classes", tags=["Additional Classes"])
api_router.include_router(holidays.router, prefix="/holidays", tags=["Holidays"])
api_router.include_router(backup.router, prefix="/backup", tags=["Backup & Restore"])
api_router.include_router(backup_history.router, prefix="/backup-history", tags=["Backup History"])

# Future endpoints (to be implemented)
# api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
# api_router.include_router(students.router, prefix="/students", tags=["students"])
# api_router.include_router(batches.router, prefix="/batches", tags=["batches"])
# api_router.include_router(compensations.router, prefix="/compensations", tags=["compensations"])
# api_router.include_router(sessions.router, prefix="/sessions", tags=["sessions"])
# api_router.include_router(fees.router, prefix="/fees", tags=["fees"])
# api_router.include_router(finance.router, prefix="/finance", tags=["finance"])
# api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
# api_router.include_router(notifications.router, prefix="/notifications", tags=["notifications"])
# api_router.include_router(audit.router, prefix="/audit", tags=["audit"])
# api_router.include_router(settings.router, prefix="/settings", tags=["settings"])
# api_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])


@api_router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "api": "v1"}
