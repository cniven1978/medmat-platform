import { Logger } from '@nestjs/common';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { DB_FAILURE_REASONS, HealthService } from '../src/health/health.service';
import type { PrismaService } from '../src/prisma/prisma.service';

function serviceWith(queryRaw: () => Promise<unknown>): HealthService {
  return new HealthService({ $queryRaw: queryRaw } as unknown as PrismaService);
}

describe('HealthService.checkDb', () => {
  let logError: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    logError = vi.spyOn(Logger.prototype, 'error').mockImplementation(() => undefined);
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it('查询成功时返回 ok', async () => {
    await expect(serviceWith(() => Promise.resolve([])).checkDb()).resolves.toEqual({ ok: true });
  });

  it('数据库长时间无响应时按超时处理', async () => {
    vi.useFakeTimers();
    const pending = serviceWith(() => new Promise(() => undefined)).checkDb();

    await vi.advanceTimersByTimeAsync(3000);

    await expect(pending).resolves.toEqual({ ok: false, reason: DB_FAILURE_REASONS.timeout });
  });

  it('连接失败时只返回固定说明，详细异常写入日志', async () => {
    const error = new Error("Can't reach database server at `db.internal:5432`");

    const result = await serviceWith(() => Promise.reject(error)).checkDb();

    expect(result).toEqual({ ok: false, reason: DB_FAILURE_REASONS.unreachable });
    expect(JSON.stringify(result)).not.toContain('db.internal');
    expect(logError).toHaveBeenCalledWith('数据库健康检查失败', error.stack);
  });
});
