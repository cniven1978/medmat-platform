#!/usr/bin/env bash
# 在测试服务器上按一个镜像标签（提交 SHA）部署。
#
# 流水线 deploy-test.yml 会把本脚本、docker-compose.yml、nginx.conf 和 .env
# 上传到 <部署目录>/releases/<SHA>/，再通过 SSH 执行：
#   bash <部署目录>/releases/<SHA>/remote-deploy.sh            # 正常部署
#   bash <部署目录>/releases/<SHA>/remote-deploy.sh --skip-migrate   # 回滚到旧版本时
#
# 顺序：拉取镜像 → 备份数据库 → 用新镜像单独执行迁移 → 迁移成功才替换应用容器 → 检查。
# 任何一步失败都会立即退出；迁移失败时旧版本容器保持运行，不受影响。
set -euo pipefail

skip_migrate=false
for arg in "$@"; do
  case "$arg" in
    --skip-migrate) skip_migrate=true ;;
    *)
      echo "未知参数：$arg" >&2
      exit 2
      ;;
  esac
done

release_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
deploy_root="$(cd "$release_dir/../.." && pwd)"
cd "$release_dir"

if [[ ! -f .env ]]; then
  echo "缺少 $release_dir/.env，部署中止。" >&2
  exit 1
fi

# 只读取部署需要的几个变量，不把 .env 整体加载进当前 shell。
env_value() {
  grep -E "^$1=" .env | tail -n 1 | cut -d= -f2- || true
}
image_tag="$(env_value IMAGE_TAG)"
image_prefix="$(env_value IMAGE_PREFIX)"
http_port="$(env_value HTTP_PORT)"
http_port="${http_port:-8080}"
if [[ -z "$image_tag" || -z "$image_prefix" ]]; then
  echo ".env 中缺少 IMAGE_TAG 或 IMAGE_PREFIX，部署中止。" >&2
  exit 1
fi

previous="$(readlink "$deploy_root/current" 2>/dev/null || true)"
echo "==> 部署版本 $image_tag（当前运行：${previous:-无}）"

echo "==> 拉取镜像"
docker compose pull --quiet

# 使用本机 postgres 容器时，迁移前先备份；使用阿里云 RDS 时依靠 RDS 自身的备份。
# 先确保数据库容器在运行：它被手动停止过时，也要先备份再迁移（POSTGRES_REPLICAS=0 时不会启动）。
# --no-recreate：拉到新版 postgres 镜像时也不在备份前重建正在运行的数据库容器。
docker compose up -d --wait --no-recreate postgres
postgres_id="$(docker compose ps --quiet postgres 2>/dev/null || true)"
if [[ -n "$postgres_id" ]]; then
  mkdir -p "$deploy_root/backups"
  backup="$deploy_root/backups/$(date +%Y%m%d-%H%M%S)-before-${image_tag:0:12}.sql.gz"
  echo "==> 备份数据库到 $backup"
  docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$backup"
  # 只保留最近 20 份备份（文件名由本脚本生成，不含空格）。
  # shellcheck disable=SC2012
  ls -1t "$deploy_root"/backups/*.sql.gz | tail -n +21 | xargs -r rm -f
fi

if [[ "$skip_migrate" == true ]]; then
  echo "==> 按要求跳过数据库迁移"
else
  echo "==> 用新镜像执行数据库迁移"
  if ! docker compose run --rm --no-TTY api prisma migrate deploy; then
    echo "数据库迁移失败，部署中止；应用容器未替换，旧版本继续运行。" >&2
    exit 1
  fi
fi

echo "==> 替换应用容器"
if ! docker compose up -d --remove-orphans --wait --wait-timeout 180; then
  docker compose ps
  docker compose logs --no-color --tail 100 api web
  echo "新版本容器未能正常启动。可按 docs/deploy.md 回滚到上一个版本：${previous:-无记录}" >&2
  exit 1
fi

echo "==> 检查运行中的镜像标签"
for service in api web; do
  running="$(docker inspect --format '{{.Config.Image}}' "$(docker compose ps --quiet "$service")")"
  expected="$image_prefix/medmat-$service:$image_tag"
  echo "$service: $running"
  if [[ "$running" != "$expected" ]]; then
    echo "$service 运行的镜像不是 $expected" >&2
    exit 1
  fi
done

echo "==> 通过 Nginx 检查 /api/health"
curl -fsS --retry 5 --retry-delay 3 --retry-all-errors "http://127.0.0.1:$http_port/api/health"
echo

ln -sfn "releases/$image_tag" "$deploy_root/current"
echo "$(date '+%Y-%m-%d %H:%M:%S') $image_tag" >> "$deploy_root/deploy-history.log"
echo "==> 部署完成：$image_tag"
