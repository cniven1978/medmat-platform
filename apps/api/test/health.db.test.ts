import type { Server } from 'node:http';
import type { INestApplication } from '@nestjs/common';
import { Test } from '@nestjs/testing';
import request from 'supertest';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { AppModule } from '../src/app.module';
import { configureApp } from '../src/app.setup';
import { PrismaService } from '../src/prisma/prisma.service';

/**
 * 连接真实 PostgreSQL 的接口测试，需要先执行数据库迁移。
 * CI 中由 PostgreSQL 服务容器提供数据库，必须运行；
 * 本机在未设置 DATABASE_URL（没有根目录 .env）时跳过。
 */
const runDbTests = Boolean(process.env.DATABASE_URL) || process.env.CI === 'true';

describe.runIf(runDbTests)('真实数据库', () => {
  let app: INestApplication<Server>;
  let prisma: PrismaService;

  beforeAll(async () => {
    const moduleRef = await Test.createTestingModule({ imports: [AppModule] }).compile();
    app = moduleRef.createNestApplication<INestApplication<Server>>();
    configureApp(app);
    await app.init();
    prisma = app.get(PrismaService);
  });

  afterAll(async () => {
    await app?.close();
  });

  it('GET /api/health 连上数据库后返回 200 和 ok', async () => {
    const res = await request(app.getHttpServer()).get('/api/health');

    expect(res.status).toBe(200);
    expect(res.body).toEqual({ status: 'ok', db: 'ok' });
  });

  it('迁移已执行：组织和用户表可以查询', async () => {
    await expect(prisma.organization.count()).resolves.toBeTypeOf('number');
    await expect(prisma.user.count()).resolves.toBeTypeOf('number');
  });
});
