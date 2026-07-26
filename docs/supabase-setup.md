# Supabase 接入步骤

1. 在 Supabase 创建一个项目。
2. 在 SQL Editor 执行 `scripts/supabase/schema.sql`。
3. 在 Project Settings → Database 复制 PostgreSQL 连接串，写入 `JAC_DATABASE_URL`。
4. 在 Project Settings → API 复制项目 URL 与 `service_role` 密钥，分别写入 `JAC_SUPABASE_URL` 与 `JAC_SUPABASE_SERVICE_KEY`。
5. 不要将 `service_role` 密钥放入前端或提交到 Git。

将以上变量放入部署平台环境变量或本机 `.env` 后，再执行云端迁移命令。
