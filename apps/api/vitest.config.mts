import { existsSync } from 'node:fs';
import path from 'node:path';
import swc from 'unplugin-swc';
import { defineConfig } from 'vitest/config';

// 与应用一致读取仓库根目录 .env（已存在的环境变量优先），连真实数据库的测试据此拿到 DATABASE_URL。
const rootEnv = path.resolve(__dirname, '../../.env');
if (existsSync(rootEnv)) {
  process.loadEnvFile(rootEnv);
}

export default defineConfig({
  // NestJS 依赖注入需要装饰器元数据，esbuild 不生成，改用 swc 编译。
  plugins: [swc.vite({ module: { type: 'es6' } })],
  test: {
    include: ['test/**/*.test.ts', 'src/**/*.test.ts'],
  },
});
