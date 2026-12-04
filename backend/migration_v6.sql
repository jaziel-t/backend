-- schedules 加来源关联字段，用于排期候选去重和勾选联动
-- 在 Supabase SQL Editor 执行，可重复运行

alter table public.schedules
  add column if not exists source_type varchar(20) not null default 'manual';

alter table public.schedules
  add column if not exists source_id uuid;

alter table public.schedules
  add column if not exists linked_prev_status varchar(20);

-- 老数据补齐默认值（add column 时已经填过，这里兜底）
update public.schedules set source_type = 'manual' where source_type is null;

create index if not exists ix_schedules_date_source
  on public.schedules (schedule_date, source_type, source_id);

-- 同一天同一业务实体只能排一次；source_id 为 NULL 的老数据和临时任务不受约束
create unique index if not exists uq_schedules_day_source
  on public.schedules (schedule_date, source_type, source_id)
  where source_id is not null;
