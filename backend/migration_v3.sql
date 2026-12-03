-- 迭代三：即时记录
-- 在 Supabase SQL Editor 整段执行即可，可重复执行，不清空数据。
-- 后端重启时 create_all 也会自动建表，但自动建表不会给列加数据库默认值；
-- 这里显式补齐，保证纯 SQL 插入不会报 NOT NULL。

CREATE TABLE IF NOT EXISTS instant_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    log_date DATE NOT NULL,
    title VARCHAR(200) NOT NULL,
    description TEXT,
    logged_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_instant_logs_date ON instant_logs(log_date);

ALTER TABLE instant_logs ALTER COLUMN id SET DEFAULT gen_random_uuid();
ALTER TABLE instant_logs ALTER COLUMN logged_at SET DEFAULT now();
ALTER TABLE instant_logs ALTER COLUMN created_at SET DEFAULT now();
ALTER TABLE instant_logs ALTER COLUMN updated_at SET DEFAULT now();
