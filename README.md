# medmat-platform

医疗器械上游原材料协同平台。需求与设计见 `docs/`，任务卡见 `tasks/`，AI 工具工作规则见 `AGENTS.md`。

## 目录

```
apps/web         Next.js 前端（端口 3000）
apps/api         NestJS 后端（端口 3001，接口前缀 /api）
packages/shared  前后端共享的类型与校验规则（zod）
prisma/          数据库结构与迁移
deploy/          本地开发用 docker-compose，以及测试 / 生产部署编排（见 docs/deploy.md）
```

## 在本机启动

### 1. 准备

需要先安装：

- Node.js 22（可用 `nvm use` 读取仓库里的 `.nvmrc`）
- pnpm 10：`corepack enable`（Node.js 自带 corepack，会按 `package.json` 里的版本自动下载 pnpm）
- Docker Desktop（用于本地数据库和文件存储）

> 国内网络拉取 Docker Hub 镜像可能很慢或失败，可在 Docker Desktop → Settings → Docker Engine 里配置镜像加速地址（如阿里云容器镜像服务提供的个人加速地址）。

### 2. 首次启动

在仓库根目录依次执行：

```bash
cp .env.example .env
pnpm install
docker compose -f deploy/docker-compose.dev.yml up -d --wait
pnpm db:migrate
pnpm dev
```

启动后：

- 打开 http://localhost:3000 ，页面显示平台名称，“后端服务”和“数据库”都是“正常”。
- 打开 http://localhost:3001/api/health ，返回 `{"status":"ok","db":"ok"}`。
- MinIO 管理界面：http://localhost:9001 （账号密码见 `.env.example` 中的 `S3_ACCESS_KEY_ID` / `S3_SECRET_ACCESS_KEY`）。

按 `Ctrl + C` 停止前后端；`docker compose -f deploy/docker-compose.dev.yml down` 停止数据库和 MinIO（数据保留在 Docker 卷中）。

### 3. 日常命令

```bash
pnpm dev                 # 启动前后端（修改代码后自动重载）
pnpm test                # 运行全部测试
pnpm lint                # ESLint + Prettier 检查
pnpm format              # 自动格式化
pnpm typecheck           # TypeScript 类型检查
pnpm build               # 构建全部包
pnpm db:migrate          # 执行尚未执行的数据库迁移
pnpm db:migrate:dev --name <迁移名>   # 修改 prisma/schema.prisma 后生成新迁移
```

## 部署

CI（`.github/workflows/ci.yml`）在每个合并请求上自动运行。测试环境部署、回滚和需要配置的 GitHub Secrets 见 [`docs/deploy.md`](docs/deploy.md)。

## 环境变量

全部变量名列在 `.env.example`。本地开发把它复制为根目录 `.env` 即可，前端、后端和 Prisma 都读取这一个文件；服务器上直接设置的环境变量优先于 `.env`。`.env` 已被 Git 忽略，不要提交。
