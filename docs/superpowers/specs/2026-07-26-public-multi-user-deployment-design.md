# 公开多用户部署设计

## 目标

将 Job Application Copilot 从本地单用户 SQLite 工具升级为可公开分享的多用户 Web 应用。用户通过邮箱魔法链接登录；每位用户只能访问自己的岗位、面试、复盘和 PDF 简历；服务部署在 Render，数据、认证和私有文件存储使用 Supabase。

## 平台

- **应用服务**：Render Python Web Service，运行 FastAPI 与现有静态前端。
- **认证与数据**：Supabase Auth、Postgres 和 Storage。
- **登录方式**：邮箱魔法链接。Supabase 配置生产站点 URL 和允许的回调 URL。
- **首发域名**：使用 Render 提供的 HTTPS 地址；自定义域名作为后续独立配置，不阻塞首发。

## 认证流程

1. 未认证用户访问业务路由时，前端显示登录界面，不请求业务数据。
2. 用户输入邮箱，前端调用 Supabase Auth 发送魔法链接。
3. 用户点击邮件链接回到站点；前端恢复 Supabase session，并从会话读取 access token。
4. 前端调用 FastAPI 时在 `Authorization: Bearer <access token>` 中发送 token。
5. FastAPI 通过 Supabase Auth 的 `get_user(jwt)` 验证 token，提取稳定的 `user_id`。
6. 前端提供退出入口，清除 session 并回到登录界面。

## 数据隔离

### 数据模型

- 在候选岗位、正式岗位、面试事件、复盘记录、复盘问题、简历版本和投递记录等用户数据表增加不可为空的 `user_id UUID`。
- 以 `user_id` 建立索引；岗位相关子资源通过所属岗位/简历的用户归属校验。
- 现有本地演示数据不迁移到生产。注册用户以空数据集开始。

### 服务端约束

- 所有 API 路由依赖当前用户；缺失或失效 token 返回 401。
- 所有 repository/service 方法接收用户上下文或用户 ID；查询、更新和删除必须带 owner 条件。
- 不接受来自请求体或路径参数的 `user_id` 作为授权依据。
- 对不属于当前用户的资源，返回 404，避免泄漏资源是否存在。

### Supabase RLS

- 所有用户数据表启用 RLS。
- 每张表至少有 `auth.uid() = user_id` 的 select/insert/update/delete policy。
- 对通过外键关联的子资源，policy 基于其父资源的 owner 进行限制。
- 前端仅使用 Supabase publishable key；service role key 仅作为 Render 私密环境变量使用，绝不发送给浏览器。

## 简历文件

- 使用私有 Supabase Storage bucket `resumes`。
- 存储对象路径为 `{user_id}/{resume_id}/{sanitized_filename}`。
- 上传仍仅接受 PDF，保留现有 10 MB 限制和服务端 MIME/扩展名校验。
- 下载通过鉴权后的后端生成短时签名 URL 或流式转发；对象不公开读取。
- 删除简历时删除对应 Storage 对象及数据库记录，并保留现有业务约束。

## 前端改造

- 增加登录/加载/未授权状态，不改变已登录用户的现有总览、岗位、简历和面试页面结构。
- API 请求统一从 session 注入 bearer token；401 时清理 session 并回到登录界面。
- 登录后新用户看到空状态与现有像素小精灵提示，不暴露任何演示用户数据。

## 后端与部署改造

- 新增 auth dependency、当前用户 schema 和未授权错误处理。
- 将 SQLite repository 替换或扩展为 PostgreSQL repository，并添加用户范围过滤。
- 将简历本地文件服务替换为 Supabase Storage adapter。
- 新增 Dockerfile、Render blueprint 或等效部署配置、生产启动命令和健康检查说明。
- 环境变量包括：Supabase URL、publishable key、service role key、Postgres connection URL、站点 URL、Auth redirect URL、bucket 名称、LLM/第三方配置。
- `.env` 文件不提交；`.env.example` 只保留变量名与非秘密示例。

## 发布步骤

1. 创建 Supabase 项目、私有 `resumes` bucket，并执行 schema/RLS SQL。
2. 配置 Auth 邮箱提供商、站点 URL 和魔法链接回调 URL。
3. 在 GitHub 建立仓库并连接 Render，设置所有生产环境变量。
4. 部署 Render 服务，确认 `/health` 返回成功。
5. 使用两个测试邮箱验证登录、跨用户数据隔离和私有 PDF 下载。
6. 发布 Render URL；后续可绑定自定义域名。

## 验收

1. 未登录访问业务 API 返回 401，页面只显示登录入口。
2. 用户可通过魔法链接登录、刷新页面后保持会话、主动退出后失效。
3. 两个用户创建的岗位、面试、复盘和简历互不可见、不可修改、不可下载。
4. PDF 仅存储于私有 bucket，无法通过猜测 URL 公开访问。
5. 生产环境使用 HTTPS，服务密钥不出现在静态前端、仓库或浏览器请求中。
6. Render 部署成功，健康检查和核心 API 测试通过。
