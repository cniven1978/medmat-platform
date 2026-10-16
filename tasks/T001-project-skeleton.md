# T001 项目骨架搭建

- 建议执行者：Claude 执行线程（Opus 5.5）
- 审查者：Codex（GitHub 自动审查）、Claude（验收）
- 依赖：无

## 背景

按 `docs/architecture.md` 搭建 monorepo 骨架，让后续所有功能都能在统一结构里开发和测试。

## 要做的事

1. pnpm workspace，Node.js 22，根目录脚本：`dev`、`build`、`test`、`lint`、`typecheck`、`db:migrate`。
2. `apps/api`：NestJS，提供 `GET /api/health` 返回 `{ "status": "ok", "db": "ok" }`（实际检查数据库连接）。
3. `apps/web`：Next.js（App Router）+ Ant Design，中文语言包；首页显示平台名称“医疗器械上游原材料协同平台”和后端健康状态。
4. `packages/shared`：导出一个示例 zod 校验与对应 TypeScript 类型，前后端各引用一次以证明共享可用。
5. `prisma/schema.prisma`：只建 `organization` 和 `user` 两张表（字段见 `docs/data-model.md` 第 1 节），生成首个迁移。
6. `deploy/docker-compose.dev.yml`：PostgreSQL 16 与 MinIO。
7. `.env.example`：列出所有环境变量名，不含真实值。
8. ESLint + Prettier + TypeScript strict 配置。
9. 更新根目录 `README.md`：如何在本机启动（步骤可直接复制执行）。

## 不做的事

- 不实现登录、权限和任何业务功能。
- 不配置 CI（属于 T002）。

## 验收标准

- [ ] 按 README 步骤，在干净环境中可以启动前后端。
- [ ] `GET /api/health` 在数据库可用时返回 `ok`，数据库停止时返回非 200 并说明原因。
- [ ] `pnpm lint`、`pnpm typecheck`、`pnpm test` 全部通过。
- [ ] 至少 1 个后端接口测试（health）和 1 个 shared 包单元测试。
- [ ] `pnpm db:migrate` 能在空数据库上建出两张表。
- [ ] 仓库中没有任何真实密钥。

## 交付物

一个合并请求：`[T001] 项目骨架搭建`。
