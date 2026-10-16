import { Injectable } from '@nestjs/common';
import { PrismaService } from '../prisma/prisma.service';

/** 数据库检查超过这个时间视为不可用，避免健康检查长时间挂起。 */
const DB_CHECK_TIMEOUT_MS = 3000;

export type DbCheckResult = { ok: true } | { ok: false; reason: string };

@Injectable()
export class HealthService {
  constructor(private readonly prisma: PrismaService) {}

  async checkDb(): Promise<DbCheckResult> {
    let timer: NodeJS.Timeout | undefined;
    const timeout = new Promise<never>((_, reject) => {
      timer = setTimeout(
        () => reject(new Error(`超过 ${DB_CHECK_TIMEOUT_MS} 毫秒未响应`)),
        DB_CHECK_TIMEOUT_MS,
      );
    });
    try {
      await Promise.race([this.prisma.$queryRaw`SELECT 1`, timeout]);
      return { ok: true };
    } catch (error) {
      return { ok: false, reason: describeError(error) };
    } finally {
      clearTimeout(timer);
    }
  }
}

function describeError(error: unknown): string {
  if (error instanceof Error) {
    // Prisma 的错误信息含 "Invalid `prisma.$queryRaw()` invocation:" 等调用位置，只保留原因部分。
    const reason = error.message
      .split('\n')
      .map((line) => line.trim())
      .filter((line) => line && !line.startsWith('Invalid `'))
      .join(' ');
    return reason || error.name;
  }
  return String(error);
}
