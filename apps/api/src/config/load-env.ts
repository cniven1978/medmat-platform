import { existsSync } from 'node:fs';
import path from 'node:path';

/**
 * 读取本地 .env：先找当前目录，再找仓库根目录。
 * 已存在的环境变量不会被覆盖，因此服务器上直接设置的变量优先。
 */
export function loadEnv(): void {
  const candidates = [
    path.resolve(process.cwd(), '.env'),
    path.resolve(__dirname, '../../../../.env'),
    path.resolve(__dirname, '../../../.env'),
  ];
  const found = candidates.find((file) => existsSync(file));
  if (found) {
    process.loadEnvFile(found);
  }
}
