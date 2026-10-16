import { Controller, Get, ServiceUnavailableException } from '@nestjs/common';
import type { HealthResponse } from '@medmat/shared';
import { HealthService } from './health.service';

@Controller('health')
export class HealthController {
  constructor(private readonly health: HealthService) {}

  /** 数据库可用时返回 200；不可用时返回 503 并说明原因。 */
  @Get()
  async check(): Promise<HealthResponse> {
    const db = await this.health.checkDb();
    if (!db.ok) {
      const body: HealthResponse = {
        status: 'error',
        db: 'error',
        message: `数据库连接失败：${db.reason}`,
      };
      throw new ServiceUnavailableException(body);
    }
    return { status: 'ok', db: 'ok' };
  }
}
