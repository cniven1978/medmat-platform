import type { INestApplication } from '@nestjs/common';

/** 应用级设置。启动和接口测试共用，保证测试与实际运行一致。 */
export function configureApp(app: INestApplication): void {
  app.setGlobalPrefix('api');
}
