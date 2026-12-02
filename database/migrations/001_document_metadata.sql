-- Adds access metadata to documents (run once on databases created before this change).
ALTER TABLE documents
    ADD COLUMN IF NOT EXISTS category VARCHAR(30) NOT NULL DEFAULT 'company_policy',
    ADD COLUMN IF NOT EXISTS scope VARCHAR(10) NOT NULL DEFAULT 'regional',
    ADD COLUMN IF NOT EXISTS allowed_roles TEXT[] NOT NULL DEFAULT '{}';
