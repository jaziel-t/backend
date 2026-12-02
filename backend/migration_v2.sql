-- 迭代二：今日排期 + AI 设定
-- 在 Supabase SQL Editor 里整段执行即可，可以重复执行，不会重复建表或清空数据。
--
-- 说明：如果你之前连着 Supabase 启动过后端，FastAPI 会自动建这两张表，
-- 但自动建出来的表 updated_at 只有 NOT NULL、没有数据库默认值。
-- 所以下面除了建表，还用 ALTER 补齐默认值，INSERT 也显式给值，两种情况都能跑通。

-- 1. 今日排期
CREATE TABLE IF NOT EXISTS schedules (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    schedule_date DATE NOT NULL,
    slot VARCHAR(20) NOT NULL DEFAULT 'morning',
    title VARCHAR(200) NOT NULL,
    note TEXT,
    status VARCHAR(20) NOT NULL DEFAULT '待办',
    source VARCHAR(20) NOT NULL DEFAULT 'manual',
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_schedules_date ON schedules(schedule_date);

-- 2. AI 设定（单例，key 固定为 profile）
CREATE TABLE IF NOT EXISTS ai_settings (
    key VARCHAR(50) PRIMARY KEY,
    content TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 3. 给已经存在的表补上数据库默认值（幂等，对刚建的表也没影响）
-- 后端自动建表时这些默认值只在 Python 端生效，数据库列上并没有，
-- 一旦用纯 SQL 插入（比如本脚本、以后手动补数据）就会报 NOT NULL。
ALTER TABLE schedules ALTER COLUMN id SET DEFAULT gen_random_uuid();
ALTER TABLE schedules ALTER COLUMN slot SET DEFAULT 'morning';
ALTER TABLE schedules ALTER COLUMN status SET DEFAULT '待办';
ALTER TABLE schedules ALTER COLUMN source SET DEFAULT 'manual';
ALTER TABLE schedules ALTER COLUMN sort_order SET DEFAULT 0;
ALTER TABLE schedules ALTER COLUMN created_at SET DEFAULT now();
ALTER TABLE schedules ALTER COLUMN updated_at SET DEFAULT now();
ALTER TABLE ai_settings ALTER COLUMN updated_at SET DEFAULT now();

-- 4. 插一条空设定，显式给 updated_at，不依赖表是否有默认值
INSERT INTO ai_settings (key, content, updated_at)
VALUES ('profile', '', now())
ON CONFLICT (key) DO NOTHING;
