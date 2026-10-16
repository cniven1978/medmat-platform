# syntax=docker/dockerfile:1
# 后端生产镜像。构建上下文为仓库根目录：
#   docker build -f apps/api/Dockerfile -t medmat-api .
# 镜像内同时带 Prisma 命令行，部署时用同一镜像执行数据库迁移：
#   docker compose run --rm api prisma migrate deploy

ARG NODE_IMAGE=node:22-bookworm-slim

FROM ${NODE_IMAGE} AS base
# Prisma 查询引擎依赖 OpenSSL。
RUN apt-get update \
  && apt-get install -y --no-install-recommends openssl ca-certificates \
  && rm -rf /var/lib/apt/lists/*
ENV npm_config_store_dir=/pnpm/store \
  COREPACK_ENABLE_DOWNLOAD_PROMPT=0
RUN corepack enable

# ---- 构建：安装全部依赖、编译，再导出只含生产依赖的目录 ----
FROM base AS build
WORKDIR /repo
# 先只按锁文件下载依赖，源码变化时这一层可复用缓存。
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN --mount=type=cache,id=pnpm-store,target=/pnpm/store pnpm fetch --frozen-lockfile
COPY . .
RUN --mount=type=cache,id=pnpm-store,target=/pnpm/store pnpm install --frozen-lockfile --offline
RUN pnpm --filter @medmat/api build
RUN --mount=type=cache,id=pnpm-store,target=/pnpm/store \
  pnpm --filter @medmat/api deploy --prod --legacy /out \
  && rm -rf /out/src /out/test /out/vitest.config.mts /out/Dockerfile \
  && cp -r prisma prisma.config.ts /out/ \
  && cd /out && ./node_modules/.bin/prisma generate

# ---- 运行 ----
FROM base AS runtime
ENV NODE_ENV=production \
  PATH=/app/node_modules/.bin:$PATH
WORKDIR /app
COPY --from=build --chown=node:node /out ./
USER node
EXPOSE 3001
CMD ["node", "dist/main.js"]
