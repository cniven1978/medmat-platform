import { afterEach, describe, expect, it, vi } from 'vitest';
import { HealthService } from '../src/health/health.service';
import type { PrismaService } from '../src/prisma/prisma.service';

function serviceWith(queryRaw: () => Promise<unknown>): HealthService {
  return new HealthService({ $queryRaw: queryRaw } as unknown as PrismaService);
}

describe('HealthService.checkDb', () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it('查询成功时返回 ok', async () => {
    await expect(serviceWith(() => Promise.resolve([])).checkDb()).resolves.toEqual({ ok: true });
  });

  it('数据库长时间无响应时按超时处理', async () => {
    vi.useFakeTimers();
    const pending = serviceWith(() => new Promise(() => undefined)).checkDb();

    await vi.advanceTimersByTimeAsync(3000);

    await expect(pending).resolves.toEqual({ ok: false, reason: '超过 3000 毫秒未响应' });
  });
});
