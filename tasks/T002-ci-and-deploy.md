# T002 自动测试与部署流水线

- 建议执行者：Codex
- 审查者：DeepSeek（代码审查）、Claude（验收）
- 依赖：T001 已合并

## 背景

所有后续合并请求都要靠 CI 判断能否合并；测试环境需要能一键部署，供每周验收。

## 要做的事

1. GitHub Actions 工作流 `ci.yml`：在每个合并请求和 `main` 推送时运行 install → lint → typecheck → test → build；测试时用服务容器启动 PostgreSQL 16。
2. 依赖缓存，使一次 CI 尽量在 10 分钟内完成。
3. 生产用 Dockerfile：`apps/api`、`apps/web` 各一个，多阶段构建。
4. `deploy/docker-compose.yml`（测试 / 生产共用）+ `deploy/nginx.conf`：Nginx 反向代理，`/api` 转后端，其余转前端。
5. GitHub Actions 工作流 `deploy-test.yml`：仅手动触发；构建镜像，通过 SSH 登录测试服务器执行 `docker compose pull && up -d`，然后执行数据库迁移。服务器地址、SSH 私钥、环境变量全部从 GitHub Secrets 读取。
6. `docs/deploy.md`：写清操作人需要在 GitHub Secrets 里配置哪些变量、服务器需要预装什么、如何手动回滚到上一个版本。

## 不做的事

- 不实际购买或配置云服务器（由操作人完成）。
- 不配置生产环境自动部署。

## 验收标准

- [ ] 一个故意写错类型的提交会让 CI 失败；改回后 CI 通过。
- [ ] 本地执行 `docker compose -f deploy/docker-compose.yml up` 可以访问首页和 `/api/health`。
- [ ] `deploy-test.yml` 中没有硬编码的地址或密钥。
- [ ] `docs/deploy.md` 中的步骤，操作人可以逐条照做。

## 交付物

一个合并请求：`[T002] 自动测试与部署流水线`。
