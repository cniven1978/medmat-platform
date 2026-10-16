import type { Server } from 'node:http';
import type { INestApplication } from '@nestjs/common';
import { Test } from '@nestjs/testing';
import { healthResponseSchema } from '@medmat/shared';
import request from 'supertest';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppModule } from '../src/app.module';
import { configureApp } from '../src/app.setup';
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
  });

  it('数据库可用时返回 200 和 ok', async () => {
    app = await createApp(() => Promise.resolve([{ '?column?': 1 }]));

    const res = await request(app.getHttpServer()).get('/api/health');

    expect(res.status).toBe(200);
    expect(res.body).toEqual({ status: 'ok', db: 'ok' });
    expect(healthResponseSchema.safeParse(res.body).success).toBe(true);
  });

  it('数据库不可用时返回 503 并说明原因', async () => {
    // 与 Prisma 实际抛出的错误信息格式一致
    const prismaMessage = [
      '',
      'Invalid `prisma.$queryRaw()` invocation:',
      '',
      '',
      "Can't reach database server at `localhost:5432`",
      '',
      'Please make sure your database server is running at `localhost:5432`.',
    ].join('\n');
    app = await createApp(() => Promise.reject(new Error(prismaMessage)));

    const res = await request(app.getHttpServer()).get('/api/health');

    expect(res.status).toBe(503);
    expect(res.body).toEqual({
      status: 'error',
      db: 'error',
      message:
        "数据库连接失败：Can't reach database server at `localhost:5432` " +
        'Please make sure your database server is running at `localhost:5432`.',
    });
  });

  it('接口路径不带 /api 前缀时返回 404', async () => {
    app = await createApp(() => Promise.resolve([]));

    const res = await request(app.getHttpServer()).get('/health');

    expect(res.status).toBe(404);
  });
});
