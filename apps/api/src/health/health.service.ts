import { Injectable, Logger } from '@nestjs/common';
import { PrismaService } from '../prisma/prisma.service';

/** 数据库检查超过这个时间视为不可用，避免健康检查长时间挂起。 */
const DB_CHECK_TIMEOUT_MS = 3000;

/**
 * 返回给调用方的原因只用固定中文说明，不含主机名、驱动报错等基础设施细节；
 * 详细异常只写入服务端日志。
 */
export const DB_FAILURE_REASONS = {
  timeout: `数据库超过 ${DB_CHECK_TIMEOUT_MS / 1000} 秒未响应`,
  unreachable: '无法连接数据库，请查看后端日志',
} as const;

export type DbCheckResult = { ok: true } | { ok: false; reason: string };

class DbCheckTimeoutError extends Error {}

@Injectable()
export class HealthService {
  private readonly logger = new Logger(HealthService.name);

  constructor(private readonly prisma: PrismaService) {}

  async checkDb(): Promise<DbCheckResult> {
    let timer: NodeJS.Timeout | undefined;
    const timeout = new Promise<never>((_, reject) => {
      timer = setTimeout(() => reject(new DbCheckTimeoutError()), DB_CHECK_TIMEOUT_MS);
    });
    try {
      await Promise.race([this.prisma.$queryRaw`SELECT 1`, timeout]);
      return { ok: true };
    } catch (error) {
      if (error instanceof DbCheckTimeoutError) {
        this.logger.error(`数据库健康检查超时（${DB_CHECK_TIMEOUT_MS} 毫秒）`);
        return { ok: false, reason: DB_FAILURE_REASONS.timeout };
      }
      this.logger.error('数据库健康检查失败', error instanceof Error ? error.stack : String(error));
      return { ok: false, reason: DB_FAILURE_REASONS.unreachable };
    } finally {
      clearTimeout(timer);
    }
  }
}
