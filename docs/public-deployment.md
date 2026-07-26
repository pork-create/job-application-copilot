# 公开部署指南

## 1. 创建 Supabase 项目

1. 在 Supabase Dashboard 创建一个新项目。
2. 打开 SQL Editor，执行 `scripts/supabase/schema.sql`。
3. 为应用创建一个不具备 `BYPASSRLS` 权限的数据库登录角色，并把该角色的连接 URL 保存为 `JAC_DATABASE_URL`。不要使用表 owner 或 service role 连接业务数据库。
4. 在 Authentication > URL Configuration 中设置：
   - Site URL：Render 生成的 HTTPS 地址。
   - Redirect URLs：同一 Render 地址的 `/`。
5. 在 Authentication > Providers 中启用 Email；按 Supabase 的邮件模板与发送限制配置生产邮件。

## 2. 配置 Render

1. 将本项目推送到 GitHub。
2. 在 Render 创建 Blueprint，并选择仓库中的 `render.yaml`。
3. 在 Render 环境变量中填写下列秘密值：

| 变量 | 来源 |
| --- | --- |
| `JAC_DATABASE_URL` | Supabase Postgres 中 `jac_app` 的连接 URL |
| `JAC_SUPABASE_URL` | Supabase Project URL |
| `JAC_SUPABASE_PUBLISHABLE_KEY` | Supabase publishable key |
| `JAC_SUPABASE_SERVICE_KEY` | Supabase secret/service role key，仅后端可见 |
| `JAC_APP_URL` | Render 分配的 HTTPS URL |

4. 保持 `JAC_AUTH_REQUIRED=true`，不要在公开环境设置为 `false`。
5. 部署完成后确认 `<Render URL>/health` 返回 `{"status":"ok"}`。

## 3. 上线验证

1. 用两个不同邮箱分别请求魔法链接并登录。
2. 在第一个账户创建岗位并上传 PDF；确认第二个账户看不到这些数据。
3. 尝试直接访问第一个账户的岗位 ID、简历下载 URL 和 API；应返回 404 或 401。
4. 在 Supabase Storage 确认 `resumes` bucket 为私有，且对象路径按用户 UUID 分目录。

## 安全规则

- 永远不要将 `JAC_SUPABASE_SERVICE_KEY`、数据库密码或 `.env` 提交到 Git。
- 前端只使用 publishable key；它依赖 RLS，不能替代后端鉴权。
- 生产数据库连接必须使用受 RLS 约束的 `jac_app` 角色；服务端通过 `app.user_id` 会话变量设置当前用户范围。
