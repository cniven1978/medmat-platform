import { existsSync } from 'node:fs';
import path from 'node:path';
import type { NextConfig } from 'next';

// 与后端共用仓库根目录的 .env（已存在的环境变量不会被覆盖）。
const rootEnv = path.resolve(__dirname, '../../.env');
if (existsSync(rootEnv)) {
  process.loadEnvFile(rootEnv);
}

const nextConfig: NextConfig = {};

export default nextConfig;
