-- 迭代五：本周目标
-- 在 Supabase SQL Editor 整段执行即可，可重复执行，不清空数据。
-- 后端重启时 create_all 会自动建表，这里显式补齐数据库默认值，
-- 保证以后用纯 SQL 插入也不会报 NOT NULL。

CREATE TABLE IF NOT EXISTS weekly_goals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    week_start DATE NOT NULL,
    source_type VARCHAR(20) NOT NULL DEFAULT 'project',
    source_id UUID,
    title VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT '待办',
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_weekly_goals_week ON weekly_goals(week_start);

ALTER TABLE weekly_goals ALTER COLUMN id SET DEFAULT gen_random_uuid();
ALTER TABLE weekly_goals ALTER COLUMN source_type SET DEFAULT 'project';
ALTER TABLE weekly_goals ALTER COLUMN status SET DEFAULT '待办';
ALTER TABLE weekly_goals ALTER COLUMN sort_order SET DEFAULT 0;
ALTER TABLE weekly_goals ALTER COLUMN created_at SET DEFAULT now();
ALTER TABLE weekly_goals ALTER COLUMN updated_at SET DEFAULT now();
