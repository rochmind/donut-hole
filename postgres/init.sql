-- Enable pgvector extension on database initialization
-- This runs automatically when the postgres container is first created

CREATE EXTENSION IF NOT EXISTS vector;
