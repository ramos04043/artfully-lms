-- Create backup_history table
-- Stores metadata about all backups created

CREATE TABLE IF NOT EXISTS backup_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Backup type: manual, daily, weekly, monthly
    backup_type VARCHAR(20) NOT NULL 
        CHECK (backup_type IN ('manual', 'daily', 'weekly', 'monthly')),
    
    -- Format: json, excel, csv
    format VARCHAR(10) NOT NULL
        CHECK (format IN ('json', 'excel', 'csv')),
    
    -- File information
    file_size BIGINT,
    
    -- Record counts for each table (stored as JSONB)
    record_counts JSONB NOT NULL DEFAULT '{}'::jsonb,
    
    -- Total records in backup
    total_records INTEGER NOT NULL DEFAULT 0,
    
    -- Who created the backup
    created_by VARCHAR(255) NOT NULL,
    
    -- Optional notes
    notes TEXT,
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    
    -- Indexes
    CONSTRAINT backup_history_total_records_check CHECK (total_records >= 0)
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_backup_history_type ON backup_history(backup_type);
CREATE INDEX IF NOT EXISTS idx_backup_history_created_at ON backup_history(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_backup_history_created_by ON backup_history(created_by);

-- Add comments
COMMENT ON TABLE backup_history IS 'Tracks all database backups created';
COMMENT ON COLUMN backup_history.backup_type IS 'Type of backup: manual (user-initiated), daily, weekly, or monthly (automated)';
COMMENT ON COLUMN backup_history.format IS 'Export format: json (for restore), excel, or csv';
COMMENT ON COLUMN backup_history.record_counts IS 'JSON object with record count per table';
COMMENT ON COLUMN backup_history.total_records IS 'Total number of records in backup';

-- Sample query to view backup history
-- SELECT 
--     backup_type,
--     format,
--     total_records,
--     created_by,
--     created_at
-- FROM backup_history
-- ORDER BY created_at DESC
-- LIMIT 20;
