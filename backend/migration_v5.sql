-- Notion 同步状态表：记录已同步的块，重复点同步不会重复写入
-- 在 Supabase SQL Editor 执行，可重复运行
create table if not exists public.notion_sync_states (
  id uuid primary key default gen_random_uuid(),
  source_key varchar(300) not null unique,
  log_id uuid,
  synced_at timestamptz not null default now()
);

create index if not exists ix_notion_sync_states_source_key
  on public.notion_sync_states (source_key);
