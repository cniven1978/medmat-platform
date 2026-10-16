# 部署说明（测试环境）

> 对应任务卡：`tasks/T002-ci-and-deploy.md`。本文写给操作人，步骤可以逐条照做。
> 生产环境部署不在本文范围，上线前另行补充。

## 1. 整体流程

```
GitHub 仓库 main 分支
   │  Actions →「部署测试环境」→ Run workflow（手动触发）
   ▼
① 构建 api、web 镜像，标签 = 当前提交 SHA，推送到阿里云容器镜像服务（ACR）
② 把 Nginx、PostgreSQL 基础镜像同步到同一个 ACR（服务器不依赖 Docker Hub）
③ SSH 登录测试服务器，上传编排文件到 /opt/medmat/releases/<SHA>/
④ 服务器：拉取镜像 → 备份数据库 → 用新镜像单独执行数据库迁移
      迁移失败 → 部署中止，旧版本继续运行
⑤ 迁移成功 → 替换应用容器 → 核对运行中的镜像标签 = SHA → 通过 Nginx 检查 /api/health
```

相关文件：

| 文件 | 作用 |
| --- | --- |
| `.github/workflows/ci.yml` | 每个合并请求和 main 推送自动运行检查、测试、构建，并用部署编排启动整套服务做冒烟检查 |
| `.github/workflows/deploy-test.yml` | 测试环境部署流水线，只能手动触发 |
| `apps/api/Dockerfile`、`apps/web/Dockerfile` | 后端、前端生产镜像 |
| `deploy/docker-compose.yml` | 测试 / 生产共用的编排：Nginx、前端、后端、PostgreSQL |
| `deploy/nginx.conf` | `/api` 转后端，其余转前端 |
| `deploy/remote-deploy.sh` | 在服务器上执行的部署脚本（迁移、替换容器、检查） |
| `deploy/.env.example` | 服务器环境变量模板 |

## 2. 一次性准备

以下步骤只需做一次。需要准备：一台阿里云 ECS、一个阿里云容器镜像服务个人版实例、你的 Mac 终端。

### 2.1 测试服务器

1. 在阿里云 ECS 控制台购买一台服务器：建议 2 核 4 GB、40 GB 以上系统盘，操作系统选 **Ubuntu 24.04 64 位**，地域与后面的镜像仓库一致（例如华东 1 杭州）。
2. 在该服务器的「安全组」里放行入方向 **22**（SSH）和 **80**（HTTP）端口。
3. 记下服务器的**公网 IP**。

> 用 IP 直接访问测试环境不需要备案；绑定域名对外提供服务前必须完成 ICP 备案。

### 2.2 在服务器上安装 Docker

在 ECS 控制台点「远程连接」→「通过 Workbench 远程连接」，以 root 登录后逐行执行（使用阿里云的 Docker 软件源）：

```bash
apt-get update
apt-get install -y ca-certificates curl gnupg
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://mirrors.aliyun.com/docker-ce/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://mirrors.aliyun.com/docker-ce/linux/ubuntu $(. /etc/os-release && echo $VERSION_CODENAME) stable" > /etc/apt/sources.list.d/docker.list
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
docker compose version
```

最后一行能显示版本号（如 `Docker Compose version v2.x`）即安装成功。

### 2.3 新建部署用户和部署目录

仍在服务器 root 下执行，新建一个专门用于部署的用户 `deploy`，允许它使用 Docker：

```bash
adduser --disabled-password --gecos "" deploy
usermod -aG docker deploy
mkdir -p /opt/medmat && chown deploy:deploy /opt/medmat
install -d -m 700 -o deploy -g deploy /home/deploy/.ssh
```

### 2.4 生成部署用的 SSH 密钥

在**你的 Mac 终端**执行（把 `服务器公网IP` 换成实际 IP）：

```bash
ssh-keygen -t ed25519 -f ~/.ssh/medmat_deploy -N "" -C "medmat-deploy"
cat ~/.ssh/medmat_deploy.pub
```

复制输出的那一行（以 `ssh-ed25519` 开头），回到服务器 root 下执行（把引号里的内容换成刚才复制的那一行）：

```bash
echo "ssh-ed25519 AAAA...刚才复制的整行..." >> /home/deploy/.ssh/authorized_keys
chown deploy:deploy /home/deploy/.ssh/authorized_keys
chmod 600 /home/deploy/.ssh/authorized_keys
```

回到 Mac 终端，确认能登录，并取得服务器指纹（后面填 GitHub Secret 用）：

```bash
ssh -i ~/.ssh/medmat_deploy deploy@服务器公网IP "docker ps"
ssh-keyscan -t ed25519 服务器公网IP
```

第一条第一次会问 `Are you sure you want to continue connecting`，输入 `yes`；能看到 `CONTAINER ID ...` 表头即成功。第二条输出的那一行（`服务器公网IP ssh-ed25519 AAAA...`）先复制保存。

### 2.5 阿里云容器镜像服务（ACR 个人版）

1. 打开阿里云「容器镜像服务 ACR」控制台，左上角地域选择与服务器相同的地域，点「个人实例」→「创建个人版」。
2. 进入个人实例 →「访问凭证」→「设置固定密码」，设置一个密码。页面上方显示的**登录实例用户名**（通常是阿里云账号全名）和**登录地址**（如 `registry.cn-hangzhou.aliyuncs.com`）记下来。
3. 「命名空间」→「创建命名空间」，名称例如 `medmat-test`。创建后把该命名空间的「自动创建仓库」打开，「默认仓库类型」选「私有」。
   这样流水线第一次推送时会自动创建 `medmat-api`、`medmat-web`、`nginx`、`postgres` 四个仓库。

> 服务器与 ACR 同地域时，可以把 `ACR_REGISTRY` 换成 VPC 内网地址（如 `registry-vpc.cn-hangzhou.aliyuncs.com`）加快拉取，但 GitHub 推送镜像必须用公网地址，所以第一版统一用公网地址。

### 2.6 配置 GitHub Secrets

打开 GitHub 仓库页面 → 顶部「Settings」→ 左侧「Secrets and variables」→「Actions」→「New repository secret」。每个变量新建一次：「Name」填变量名，「Secret」填值，点「Add secret」。

| Name | 填什么 | 示例 |
| --- | --- | --- |
| `ACR_REGISTRY` | 2.5 第 2 步的登录地址 | `registry.cn-hangzhou.aliyuncs.com` |
| `ACR_NAMESPACE` | 2.5 第 3 步的命名空间 | `medmat-test` |
| `ACR_USERNAME` | 2.5 第 2 步的登录用户名 | 阿里云账号全名 |
| `ACR_PASSWORD` | 2.5 第 2 步设置的固定密码 | |
| `TEST_SERVER_HOST` | 服务器公网 IP | |
| `TEST_SERVER_USER` | `deploy` | `deploy` |
| `TEST_SERVER_SSH_KEY` | Mac 上 `cat ~/.ssh/medmat_deploy` 的**全部输出**（含首尾 `-----BEGIN/END OPENSSH PRIVATE KEY-----` 两行） | |
| `TEST_SERVER_KNOWN_HOSTS` | 2.4 中 `ssh-keyscan` 输出的那一行 | `1.2.3.4 ssh-ed25519 AAAA...` |
| `TEST_ENV_FILE` | 按 `deploy/.env.example` 填好的整段内容（见下） | |
| `TEST_SERVER_PORT` | 可选。SSH 端口不是 22 时才需要 | |

`TEST_ENV_FILE` 的写法：打开仓库里的 `deploy/.env.example`，复制全部内容，把 `POSTGRES_PASSWORD=` 后面换成一个随机密码（**只用字母和数字**，例如在 Mac 终端执行 `openssl rand -hex 16` 生成），其余保持不变，整段粘贴进「Secret」框。

> 私钥只放在 GitHub Secrets 和你的 Mac 上，不要发到聊天、邮件或提交到仓库。

## 3. 部署到测试环境

1. 打开 GitHub 仓库页面 → 顶部「Actions」→ 左侧「部署测试环境」。
2. 点右侧「Run workflow」，「Use workflow from」保持 `Branch: main`，「回滚时填写…」一栏**留空**，点绿色的「Run workflow」。
3. 刷新页面，点开新出现的运行记录，等两个步骤「构建并推送镜像」「部署到测试服务器」都变成绿色对勾。第一次构建大约 10 分钟，之后有缓存会更快。
4. 浏览器打开 `http://服务器公网IP/`，页面显示平台名称，「后端服务」和「数据库」都是「正常」；`http://服务器公网IP/api/health` 返回 `{"status":"ok","db":"ok"}`。

部署的是你触发时 main 分支的最新提交。运行记录页面上方显示的提交编号，与服务器上运行的镜像标签一致；「拉取镜像、执行迁移、替换容器」这一步的日志里也会打印 `api: …/medmat-api:<SHA>`。

**如果失败**：点开红色的步骤看日志。

- 失败在「执行数据库迁移」：应用容器没有被替换，测试环境仍是上一个版本，可以正常使用。把日志发给开发线程处理。迁移失败后的处理见 5.3。
- 失败在「替换应用容器」或「检查 /api/health」：新版本已启动但不正常，按第 4 节回滚到上一个版本。

## 4. 回滚到上一个版本

### 4.1 找到要恢复的版本 SHA

任选一种：

- GitHub 仓库 → 「Actions」→「部署测试环境」，点开上一次成功（绿色）的运行记录，页面上方 `Commit` 后面是提交编号；点它进入提交页面，右上角复制按钮可以复制完整的 40 位 SHA。
- 在服务器上执行 `cat /opt/medmat/deploy-history.log`，每行是一次成功部署的时间和 SHA，倒数第二行就是上一个版本。

### 4.2 方式一：在 GitHub 上回滚（推荐）

「Actions」→「部署测试环境」→「Run workflow」，在「回滚时填写要恢复的旧提交 SHA」一栏粘贴 40 位 SHA，点「Run workflow」。

回滚时流水线不会重新构建镜像，而是直接使用镜像仓库里该 SHA 的镜像，并且**不执行数据库迁移**。只能回滚到以前成功部署过的版本（它的镜像已在镜像仓库里）。

### 4.3 方式二：在服务器上直接回滚

GitHub 不可用时，用 SSH 登录服务器（`ssh -i ~/.ssh/medmat_deploy deploy@服务器公网IP`）后执行：

```bash
bash /opt/medmat/releases/<旧版本SHA>/remote-deploy.sh --skip-migrate
```

每次部署的编排文件和环境变量都保存在 `/opt/medmat/releases/<SHA>/`，`/opt/medmat/current` 指向当前运行的版本。

### 4.4 数据库迁移不可逆时

回滚只换回旧版本的程序，**数据库结构保持新版本的样子**（Prisma 迁移只能向前，不会自动撤销）。

- 新版本的迁移只是**新增**表或字段：旧程序一般可以照常运行，按 4.2 回滚即可。
- 新版本的迁移**删除或改名**了旧程序要用的表或字段：旧程序会出错，需要把数据库恢复到部署前的备份。注意：恢复会丢失这次部署之后写入的所有数据。

每次部署在执行迁移前，脚本会自动把数据库备份到 `/opt/medmat/backups/<时间>-before-<SHA 前 12 位>.sql.gz`（只保留最近 20 份；第一次部署时数据库还没启动，没有备份）。恢复步骤（SSH 登录服务器后执行）：

```bash
cd /opt/medmat/current
ls -lt /opt/medmat/backups/ | head        # 找到出问题那次部署前的备份文件
docker compose stop api web               # 停止应用，避免恢复期间写入
docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"'
gunzip -c /opt/medmat/backups/<备份文件名>.sql.gz \
  | docker compose exec -T postgres sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

恢复完成后，按 4.2 或 4.3 回滚到旧版本（它会重新启动应用容器）。如果改用了阿里云 RDS，改用 RDS 控制台的「备份恢复」功能恢复到部署前的时间点。

## 5. 常见问题

### 5.1 改了 `TEST_ENV_FILE` 里的数据库密码后连不上数据库

PostgreSQL 只在第一次启动（数据卷为空）时按 `POSTGRES_PASSWORD` 设置密码，之后再改不会生效，迁移会报 `P1000: Authentication failed`。不要随意改这个密码；确实要改时，SSH 登录服务器先在数据库里改：

```bash
cd /opt/medmat/current
docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "ALTER USER $POSTGRES_USER PASSWORD '"'"'新密码'"'"';"'
```

再把 GitHub Secret `TEST_ENV_FILE` 里的密码改成同一个新密码，重新部署。

### 5.2 部署时提示拉取镜像失败

- `unauthorized`：检查 `ACR_USERNAME`、`ACR_PASSWORD` 是否与 ACR「访问凭证」一致。
- `not found`：检查 ACR 命名空间是否打开了「自动创建仓库」，以及 `ACR_NAMESPACE` 是否拼写正确。

### 5.3 迁移失败后，修好再部署仍提示 `P3009`

迁移失败时，Prisma 会在数据库里记下这条失败的迁移，之后的部署会拒绝继续（`P3009 … found failed migrations`）。开发线程修好迁移后，需要先在服务器上把失败记录标记为已回滚（`<迁移名>` 是报错信息里那个以日期开头的目录名）：

```bash
cd /opt/medmat/current
docker compose run --rm api prisma migrate resolve --rolled-back <迁移名>
```

然后重新部署。如果失败的迁移已经执行了一部分（报错信息会说明），先把数据库按 4.4 恢复到部署前的备份，再做上面这一步。

### 5.4 查看日志、重启服务

```bash
cd /opt/medmat/current
docker compose ps                  # 各容器状态
docker compose logs --tail 200 api # 后端日志（web、nginx、postgres 同理）
docker compose restart api         # 重启后端
```

### 5.5 服务器磁盘空间

每次部署会在服务器上留下一套镜像。磁盘紧张时执行 `docker image prune -a`，它只删除当前没有容器在用的镜像；之后如需回滚到旧版本，流水线会重新从镜像仓库拉取。

## 6. 改用阿里云 RDS（生产环境参考）

架构约定生产环境数据库使用 RDS PostgreSQL。在 `TEST_ENV_FILE`（或以后的生产环境变量）里加上：

```
POSTGRES_REPLICAS=0
DATABASE_URL=postgresql://用户名:密码@RDS内网地址:5432/medmat?schema=public
```

`POSTGRES_REPLICAS=0` 表示不再启动本机 PostgreSQL 容器，部署脚本也不再做本机备份（改由 RDS 自动备份）。RDS 白名单要放行 ECS 的内网 IP。

## 7. 本机试运行部署编排

装有 Docker Desktop 的电脑上，在仓库根目录执行：

```bash
docker compose -f deploy/docker-compose.yml up --build
```

第一次会从源码构建镜像，需要几分钟。另开一个终端执行一次数据库迁移：

```bash
docker compose -f deploy/docker-compose.yml run --rm api prisma migrate deploy
```

然后打开 http://localhost:8080 （首页）和 http://localhost:8080/api/health 。按 `Ctrl + C` 停止；`docker compose -f deploy/docker-compose.yml down` 删除容器（数据保留在 Docker 卷中，加 `-v` 连数据一起删除）。

## 8. 合并前必须通过 CI（建议设置）

`ci.yml` 有两个检查：「检查与测试」和「生产镜像与部署编排」。可以让 GitHub 在它们未通过时禁止合并：

仓库「Settings」→ 左侧「Rules」→「Rulesets」→「New ruleset」→「New branch ruleset」：

1. 「Ruleset Name」填 `main`，「Enforcement status」选 `Active`。
2. 「Target branches」→「Add target」→「Include default branch」。
3. 勾选「Require a pull request before merging」和「Require status checks to pass」，在后者下点「Add checks」，搜索并添加 `检查与测试`、`生产镜像与部署编排`（CI 至少运行过一次后才能搜到）。
4. 页面底部点「Create」。

> 私有仓库在 GitHub 免费版下不能启用这项规则（页面会提示升级）。这时不必升级，按 `AGENTS.md` 的约定，CI 未全绿的合并请求不会请求合并。
