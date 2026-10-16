# 技术架构

> 版本 0.1 · 2026-10-12 · 对应需求：`docs/requirements.md`

## 1. 原则

1. **少而熟**：全栈 TypeScript，组件尽量少，便于 AI 编码工具统一理解与修改。
2. **单体优先**：第一版是一个前端应用 + 一个后端应用 + 一个数据库，不拆微服务。
3. **测试先行**：每个功能必须带自动测试，CI 全绿才能合并。
4. **数据不出境**：所有服务部署在国内云；第二版接入大模型时使用国内服务，通过可替换的模型接口调用，不绑定某一家。

## 2. 技术栈

| 层 | 选型 | 说明 |
| --- | --- | --- |
| 包管理 | pnpm workspace（monorepo） | Node.js 22 LTS |
| 前端 | Next.js（App Router）+ React + TypeScript | UI 组件库：Ant Design（中文生态成熟） |
| 后端 | NestJS + TypeScript | REST API，OpenAPI 文档自动生成 |
| ORM | Prisma | 数据库迁移由 Prisma 管理 |
| 数据库 | PostgreSQL 16 | 中文全文检索用 `pg_trgm` + `zhparser`（若云数据库不支持 zhparser，则退回 `pg_trgm` 模糊匹配） |
| 文件存储 | 阿里云 OSS（本地开发用 MinIO） | 通过 S3 兼容接口访问 |
| 认证 | 会话 Cookie（httpOnly）+ 服务端会话表 | 双因素：TOTP |
| 邮件 / 短信 | 阿里云邮件推送 / 短信服务 | 开发环境写入日志，不真实发送 |
| 后台任务 | 数据库队列（pg-boss） | 资质到期提醒、邮件发送、导入任务 |
| 测试 | Vitest（单元）、Supertest（接口）、Playwright（端到端，第 7 周起） | |
| CI | GitHub Actions | lint、类型检查、测试、构建 |
| 部署 | Docker Compose + Nginx，部署在 ECS | 数据库用 RDS PostgreSQL |
| 数据脚本 | Python 3.11（`tools/` 目录） | 仅用于离线数据处理：调研报告转换、PDF 参数抽取 |

## 3. 目录结构

```
medmat-platform/
├── apps/
│   ├── web/            # Next.js 前端
│   └── api/            # NestJS 后端
├── packages/
│   └── shared/         # 前后端共享的类型、枚举、校验规则（zod）
├── prisma/             # schema.prisma 与迁移文件
├── tools/              # Python 离线数据脚本
│   ├── research_import/    # 调研报告 → 导入 Excel
│   └── param_extract/      # 标准 PDF → 参数表
├── deploy/             # docker-compose、nginx 配置
├── docs/               # 需求、架构、数据模型
├── tasks/              # 任务卡
└── AGENTS.md           # AI 编码工具工作规则
```

## 4. 后端模块划分

与需求模块一一对应，每个模块一个 NestJS module：

`auth`（M1）· `orgs`（M1/M4）· `materials`（M2）· `reports`（M3）· `suppliers`（M4 资质）· `crm`（M5）· `projects`（M6）· `discussions` + `notifications`（M7）· `standards` + `params` + `specs` + `units`（M8）· `approvals`（M9）· `contracts`（M10）· `search` · `audit` · `files`

跨模块规则：

- 所有接口经过统一的鉴权守卫，按“角色 + 项目成员 + 文件密级”判断。
- 所有写操作和下载经过审计拦截器，写入 `audit_log`。
- 外部用户的查询必须经过“组织 / 项目范围过滤”，禁止在业务代码里手写跳过。

## 5. 环境

| 环境 | 用途 | 部署方式 |
| --- | --- | --- |
| local | 开发者本机 / AI 工具运行 | `docker compose up` 启动 PostgreSQL、MinIO |
| test | 每周验收 | 合并到 `main` 后手动触发部署 |
| prod | 正式使用 | 打版本标签后手动部署 |

密钥（数据库密码、OSS 密钥、第二版的大模型 API Key）只放在环境变量与 GitHub Secrets，**禁止提交到仓库**。

## 6. 参数抽取流水线（第一版，离线）

```
标准 PDF ──► 文字提取（pdfplumber；扫描件先 OCR）
        ──► 按章节切块
        ──► 按 JSON 模板抽取参数（参数名、要求值、单位、测试方法、出处条款）
            第一版由 Claude 执行线程完成；第二版经模型接口调用国内服务
        ──► 输出 Excel，人工复核标记
        ──► 系统“参数批量导入”（状态 = 待复核）──► 复核人在系统中发布
```

第二版把这条流水线搬进后端后台任务。

## 7. 待定事项

- 云厂商：阿里云或腾讯云（默认阿里云）。
- `zhparser` 在所选 RDS 上是否可用，第 2 周验证。
