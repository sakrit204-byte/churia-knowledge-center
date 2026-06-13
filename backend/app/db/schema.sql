-- Churia Knowledge Center (CKC) Database Schema
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 1. Core Users Table (Replacing Supabase Auth + public.users)
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'public', -- public, publisher, operator, reviewer, superadmin
    organization VARCHAR(255),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    email_verified BOOLEAN NOT NULL DEFAULT FALSE,
    mfa_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    last_login_at TIMESTAMP WITH TIME ZONE,
    deleted_at TIMESTAMP WITH TIME ZONE
);

-- Index for fast user search and login
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);

-- 2. Core Content Items Table
CREATE TABLE IF NOT EXISTS content_items (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title VARCHAR(512) NOT NULL,
    abstract TEXT,
    content_type VARCHAR(50) NOT NULL, -- research_paper, journal, brochure
    submitted_by UUID REFERENCES users(id),
    author_ids UUID[] DEFAULT '{}',
    tags VARCHAR(64)[] DEFAULT '{}',
    language VARCHAR(10) NOT NULL DEFAULT 'en',
    publication_year INTEGER,
    status VARCHAR(50) NOT NULL DEFAULT 'draft', -- draft, submitted, under_review, approved, rejected, published, archived
    bypass_review BOOLEAN NOT NULL DEFAULT FALSE,
    bypassed_by UUID REFERENCES users(id),
    bypass_reason TEXT,
    file_path VARCHAR(512),
    thumbnail_path VARCHAR(512),
    file_size_bytes BIGINT,
    original_filename VARCHAR(255),
    view_count INTEGER NOT NULL DEFAULT 0,
    download_count INTEGER NOT NULL DEFAULT 0,
    is_featured BOOLEAN NOT NULL DEFAULT FALSE,
    ai_summary TEXT,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    submitted_at TIMESTAMP WITH TIME ZONE,
    published_at TIMESTAMP WITH TIME ZONE,
    deleted_at TIMESTAMP WITH TIME ZONE
);

CREATE INDEX IF NOT EXISTS idx_content_status ON content_items(status);
CREATE INDEX IF NOT EXISTS idx_content_type ON content_items(content_type);

-- 3. Review Decisions Table
CREATE TABLE IF NOT EXISTS review_decisions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    content_id UUID REFERENCES content_items(id) ON DELETE CASCADE,
    reviewer_id UUID REFERENCES users(id),
    decision VARCHAR(50) NOT NULL DEFAULT 'pending', -- pending, approved, rejected, revision_requested
    comments TEXT,
    reviewed_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(content_id, reviewer_id)
);

-- 4. Forest Ecosystem Digital Gateway: Forest Inventories
CREATE TABLE IF NOT EXISTS forest_inventories (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    forest_name VARCHAR(255) NOT NULL,
    fug_name VARCHAR(255) NOT NULL,
    dfo_office VARCHAR(255) NOT NULL,
    area_hectares DECIMAL(10,2) NOT NULL,
    major_species VARCHAR(255)[] DEFAULT '{}',
    tree_count INTEGER NOT NULL DEFAULT 0,
    carbon_stock_tons DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    latitude DECIMAL(9,6),
    longitude DECIMAL(9,6),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 5. Forest Ecosystem Digital Gateway: Operational Plans Workflow
CREATE TABLE IF NOT EXISTS operational_plans (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    forest_name VARCHAR(255) NOT NULL,
    fug_name VARCHAR(255) NOT NULL,
    dfo_office VARCHAR(255) NOT NULL,
    plan_file_path VARCHAR(512) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'submitted', -- submitted, under_review, approved, revision_requested, expired
    submitted_by UUID REFERENCES users(id),
    approved_by UUID REFERENCES users(id),
    submitted_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    reviewed_at TIMESTAMP WITH TIME ZONE,
    expiration_date DATE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 6. Forest Ecosystem Digital Gateway: NFIS Sync Logs
CREATE TABLE IF NOT EXISTS nfis_sync_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    sync_type VARCHAR(50) NOT NULL, -- inventory_data, operational_plans
    status VARCHAR(50) NOT NULL, -- success, failed
    records_synced INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    synced_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 7. Notifications Table
CREATE TABLE IF NOT EXISTS notifications (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    type VARCHAR(50) NOT NULL,
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    related_table VARCHAR(100),
    related_id UUID,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 8. Immutable Audit Logs Table
CREATE TABLE IF NOT EXISTS audit_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    actor_id UUID REFERENCES users(id),
    action VARCHAR(100) NOT NULL,
    target_table VARCHAR(100),
    target_id UUID,
    old_value JSONB,
    new_value JSONB,
    ip_address VARCHAR(45),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Seed System Importer User
INSERT INTO users (id, email, password_hash, full_name, role, is_active, email_verified)
VALUES ('63ca44ae-2034-477d-a5a9-739f759816d9', 'system_importer@ckc.gov.np', 'system_placeholder_hash', 'System Importer', 'superadmin', TRUE, TRUE)
ON CONFLICT (id) DO NOTHING;
