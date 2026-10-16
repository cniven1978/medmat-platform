import type { Server } from 'node:http';
import { type INestApplication, Logger } from '@nestjs/common';
import { Test } from '@nestjs/testing';
import { healthResponseSchema } from '@medmat/shared';
import request from 'supertest';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppModule } from '../src/app.module';
import { configureApp } from '../src/app.setup';
import { DB_FAILURE_REASONS } from '../src/health/health.service';
import { PrismaService } from '../src/prisma/prisma.service';

async function createApp(queryRaw: () => Promise<unknown>): Promise<INestApplication<Server>> {
  const moduleRef = await Test.createTestingModule({ imports: [AppModule] })
    .overrideProvider(PrismaService)
    .useValue({ $queryRaw: vi.fn(queryRaw), $disconnect: vi.fn() })
    .compile();
  const app = moduleRef.createNestApplication<INestApplication<Server>>();
  configureApp(app);
  await app.init();
  return app;
}

describe('GET /api/health', () => {
  let app: INestApplication<Server> | undefined;

  afterEach(async () => {
    await app?.close();
    app = undefined;
    vi.restoreAllMocks();
  });

  it('数据库可用时返回 200 和 ok', async () => {
    app = await createApp(() => Promise.resolve([{ '?column?': 1 }]));

    const res = await request(app.getHttpServer()).get('/api/health');

    expect(res.status).toBe(200);
    expect(res.body).toEqual({ status: 'ok', db: 'ok' });
    expect(healthResponseSchema.safeParse(res.body).success).toBe(true);
  });

  it('数据库不可用时返回 503 和固定的中文原因，不暴露数据库地址', async () => {
    vi.spyOn(Logger.prototype, 'error').mockImplementation(() => undefined);
    app = await createApp(() =>
      Promise.reject(new Error("Can't reach database server at `db.internal:5432`")),
    );

    const res = await request(app.getHttpServer()).get('/api/health');

    expect(res.status).toBe(503);
    expect(res.body).toEqual({
      status: 'error',
      db: 'error',
      message: `数据库连接失败：${DB_FAILURE_REASONS.unreachable}`,
    });
    expect(res.text).not.toContain('db.internal');
  });

  it('接口路径不带 /api 前缀时返回 404', async () => {
    app = await createApp(() => Promise.resolve([]));

    const res = await request(app.getHttpServer()).get('/health');

    expect(res.status).toBe(404);
  });
});
