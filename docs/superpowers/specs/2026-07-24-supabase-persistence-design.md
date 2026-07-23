# Supabase 云端持久化设计

## 目标

将求职数据与 PDF 简历从本机迁移到 Supabase，使应用重启、换设备或部署后仍能保留数据。

## 架构

1. 使用 Supabase 托管 PostgreSQL 存储所有业务数据。
2. 使用私有 Storage 桶 `resumes` 存储 PDF 简历；数据库保存对象键而非本机文件路径。
3. FastAPI 后端使用服务端密钥访问 Supabase，浏览器不持有服务端密钥。
4. 当云端配置缺失时保留 SQLite 本地开发兜底，避免影响现有离线调试。

## 配置

生产环境通过环境变量提供：

- `JAC_DATABASE_URL`：Supabase PostgreSQL 连接串。
- `JAC_SUPABASE_URL`：Supabase 项目 URL。
- `JAC_SUPABASE_SERVICE_KEY`：仅后端使用的服务端密钥。

## 数据与文件

1. 提供 SQL 迁移脚本，创建当前全部业务表、索引与外键。
2. 提供迁移命令，将本地 SQLite 数据导入 PostgreSQL。
3. PDF 简历迁移时上传到 Storage，并更新对应对象键。
4. 简历下载通过后端代理，不公开 Storage 桶。

## 部署与安全

1. 服务端密钥仅放在部署平台的环境变量，不提交到仓库。
2. Storage 桶默认私有；后端按请求生成下载响应。
3. 生产模式配置错误时健康检查返回明确错误，不静默写回本地数据。

## 验收

- 配置 Supabase 后，新增岗位、面试、复盘与投递记录写入云端数据库。
- 上传 PDF 后，文件出现在私有 `resumes` 桶。
- 重启本地服务后，云端数据仍可读取。
- 未配置云端时，本地 SQLite 开发模式仍可运行。
