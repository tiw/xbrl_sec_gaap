-- Database initialization script for Taxonomy Knowledge Base
-- This script sets up the initial database structure and configuration

-- Create extensions if they don't exist
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";
CREATE EXTENSION IF NOT EXISTS "btree_gin";

-- Create application user if it doesn't exist
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'taxonomy_kb_user') THEN
        CREATE ROLE taxonomy_kb_user WITH LOGIN PASSWORD 'change_me_in_production';
    END IF;
END
$$;

-- Grant necessary permissions
GRANT CONNECT ON DATABASE taxonomy_kb TO taxonomy_kb_user;
GRANT USAGE ON SCHEMA public TO taxonomy_kb_user;
GRANT CREATE ON SCHEMA public TO taxonomy_kb_user;

-- Create basic tables for application metadata
CREATE TABLE IF NOT EXISTS app_metadata (
    id SERIAL PRIMARY KEY,
    key VARCHAR(255) UNIQUE NOT NULL,
    value TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Insert initial metadata
INSERT INTO app_metadata (key, value) VALUES 
    ('db_version', '1.0.0'),
    ('initialized_at', NOW()::TEXT),
    ('environment', 'production')
ON CONFLICT (key) DO NOTHING;

-- Create indexes for better performance
CREATE INDEX IF NOT EXISTS idx_app_metadata_key ON app_metadata(key);

-- Set up row-level security (optional, for multi-tenant scenarios)
-- ALTER TABLE app_metadata ENABLE ROW LEVEL SECURITY;

-- Create a function to update the updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Create trigger for updated_at
DROP TRIGGER IF EXISTS update_app_metadata_updated_at ON app_metadata;
CREATE TRIGGER update_app_metadata_updated_at
    BEFORE UPDATE ON app_metadata
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Grant permissions on tables
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO taxonomy_kb_user;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO taxonomy_kb_user;

-- Set default privileges for future tables
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO taxonomy_kb_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO taxonomy_kb_user;