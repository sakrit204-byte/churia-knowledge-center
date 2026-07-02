-- Churia Knowledge Center (CKC) Database Schema
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 1. Core Users Table (Replacing Supabase Auth + public.users)
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'public', -- public, viewer, publisher, operator, reviewer, superadmin
    organization VARCHAR(255),
    institution_id VARCHAR(128),  -- required for researchers (publishers)
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    email_verified BOOLEAN NOT NULL DEFAULT FALSE,
    mfa_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    last_login_at TIMESTAMP WITH TIME ZONE,
    deleted_at TIMESTAMP WITH TIME ZONE
);

-- Ensure the column exists on databases created before it was added.
ALTER TABLE users ADD COLUMN IF NOT EXISTS institution_id VARCHAR(128);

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

-- 9. External Import Sources (superadmin-registered generic API/URL sources)
CREATE TABLE IF NOT EXISTS import_sources (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    url TEXT NOT NULL,
    headers JSONB NOT NULL DEFAULT '{}', -- optional auth/request headers
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_by UUID REFERENCES users(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    last_run_at TIMESTAMP WITH TIME ZONE,
    last_status VARCHAR(50),             -- success | failed | running
    last_error TEXT,
    last_result JSONB                    -- counters from the most recent run
);

CREATE INDEX IF NOT EXISTS idx_import_sources_active ON import_sources(is_active);

-- 10. Discovered Files registry — the master list of every PDF found across
--     sources, with its classification. Chure-related files additionally get a
--     content_items row (content_id set). Used to process ONLY new files.
CREATE TABLE IF NOT EXISTS discovered_files (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    url TEXT UNIQUE NOT NULL,
    source_site VARCHAR(255),
    title TEXT,
    is_chure BOOLEAN,                    -- classification result
    content_type VARCHAR(50),            -- journal | research_paper | brochure
    matched_terms TEXT[] DEFAULT '{}',   -- which Chure terms matched (if any)
    content_id UUID REFERENCES content_items(id) ON DELETE SET NULL,
    first_seen_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    last_seen_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_discovered_url ON discovered_files(url);
CREATE INDEX IF NOT EXISTS idx_discovered_is_chure ON discovered_files(is_chure);

-- 11. Events — public photo/video gallery. An event is a single item or a
--     collection; its media rows are the photos/videos (ordered).
CREATE TABLE IF NOT EXISTS events (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    kind VARCHAR(20) NOT NULL DEFAULT 'collection',  -- 'single' | 'collection'
    cover_path TEXT,
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    deleted_at TIMESTAMP WITH TIME ZONE
);
CREATE INDEX IF NOT EXISTS idx_events_created ON events(created_at DESC);

CREATE TABLE IF NOT EXISTS event_media (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    event_id UUID NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    media_type VARCHAR(10) NOT NULL,       -- 'photo' | 'video'
    file_path TEXT NOT NULL,
    thumbnail_path TEXT,
    caption TEXT DEFAULT '',
    sort_order INT DEFAULT 0,
    file_size_bytes BIGINT,
    original_filename TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_event_media_event ON event_media(event_id, sort_order);

-- 12. API keys — external websites authenticate to the public data API with a
--     key (sha256-hashed; only the prefix is shown in the UI).
CREATE TABLE IF NOT EXISTS api_keys (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(120) NOT NULL,
    key_prefix VARCHAR(16) NOT NULL,
    key_hash TEXT NOT NULL,
    scopes TEXT[] DEFAULT '{read}',
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    is_active BOOLEAN DEFAULT TRUE,
    last_used_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_api_keys_prefix ON api_keys(key_prefix);

-- 13. Scrape runs — history of document-discovery runs triggered from the admin
--     "Scraping" tab (the model loads for the run and unloads after).
CREATE TABLE IF NOT EXISTS scrape_runs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    status VARCHAR(20) NOT NULL DEFAULT 'running',   -- running | success | failed
    trigger VARCHAR(20) DEFAULT 'manual',
    triggered_by UUID REFERENCES users(id) ON DELETE SET NULL,
    stats JSONB DEFAULT '{}'::jsonb,
    error TEXT,
    started_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    finished_at TIMESTAMP WITH TIME ZONE
);
CREATE INDEX IF NOT EXISTS idx_scrape_runs_started ON scrape_runs(started_at DESC);

-- Seed System Importer User
INSERT INTO users (id, email, password_hash, full_name, role, is_active, email_verified)
VALUES ('63ca44ae-2034-477d-a5a9-739f759816d9', 'system_importer@ckc.gov.np', 'system_placeholder_hash', 'System Importer', 'superadmin', TRUE, TRUE)
ON CONFLICT (id) DO NOTHING;
