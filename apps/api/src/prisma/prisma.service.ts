import { Injectable, type OnModuleDestroy } from '@nestjs/common';
import { PrismaClient } from '@prisma/client';

/**
 * 数据库客户端。启动时不主动连接：数据库暂时不可用时后端仍能启动，
 * 并通过 /api/health 报告原因；首次查询时自动连接。
 */
@Injectable()
export class PrismaService extends PrismaClient implements OnModuleDestroy {
  async onModuleDestroy(): Promise<void> {
    await this.$disconnect();
  }
}
