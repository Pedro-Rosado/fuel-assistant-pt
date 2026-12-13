-- ADR-008 (stage 2): the MCP server has its own daily limits, counted apart from the chat.
-- `kind` says which door a call came through: 'chat' (POST /chat, questions the models
-- answered) or 'mcp' (tool calls on /mcp). Existing rows are chat questions.
-- Run on BOTH Neon branches (dev and production) BEFORE deploying the code that uses it.
-- Safe to run twice.

ALTER TABLE usage ADD COLUMN IF NOT EXISTS kind text NOT NULL DEFAULT 'chat';

ALTER TABLE usage DROP CONSTRAINT IF EXISTS usage_kind_check;
ALTER TABLE usage ADD CONSTRAINT usage_kind_check CHECK (kind IN ('chat', 'mcp'));

ALTER TABLE usage DROP CONSTRAINT IF EXISTS usage_pkey;
ALTER TABLE usage ADD PRIMARY KEY (day, kind, ip_hash);   -- also serves "all rows of a day and kind"
