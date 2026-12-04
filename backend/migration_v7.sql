-- 微信推送记录表：按当天小时去重，避免定时任务重复推送
-- 在 Supabase SQL Editor 执行，可重复运行

create table if not exists public.push_logs (
  id uuid primary key default gen_random_uuid(),
  push_key varchar(80) not null,
  kind varchar(20) not null default 'rest',
  status varchar(20) not null default 'ok',
  error text,
  pushed_at timestamptz not null default now()
);

create unique index if not exists uq_push_logs_key
  on public.push_logs (push_key);

create index if not exists ix_push_logs_key
  on public.push_logs (push_key);

-- 备注：PushPlus token 不进数据库，只在 Railway 环境变量 PUSHPLUS_TOKEN 里配置。
-- 推送开关和时间点存 ai_settings 表（key=push_config），由 create_all 自动建，无需迁移。
