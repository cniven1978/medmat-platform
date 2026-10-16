import { existsSync } from 'node:fs';
import path from 'node:path';
import { defineConfig } from 'prisma/config';

// 使用配置文件后 Prisma 不再自动读取 .env，这里手动读取根目录 .env（已存在的环境变量不会被覆盖）。
const envFile = path.join(__dirname, '.env');
if (existsSync(envFile)) {
  process.loadEnvFile(envFile);
}

export default defineConfig({
  schema: path.join(__dirname, 'prisma/schema.prisma'),
});
