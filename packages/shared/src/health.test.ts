import { describe, expect, it } from 'vitest';
import { healthResponseSchema } from './health';

describe('healthResponseSchema', () => {
  it('接受正常响应', () => {
    expect(healthResponseSchema.parse({ status: 'ok', db: 'ok' })).toEqual({
      status: 'ok',
      db: 'ok',
    });
  });

  it('接受带原因说明的错误响应', () => {
    const result = healthResponseSchema.safeParse({
      status: 'error',
      db: 'error',
      message: '数据库连接失败',
    });
    expect(result.success).toBe(true);
  });

  it('拒绝未知的状态值', () => {
    expect(healthResponseSchema.safeParse({ status: 'up', db: 'ok' }).success).toBe(false);
  });

  it('拒绝缺少字段的响应', () => {
    expect(healthResponseSchema.safeParse({ status: 'ok' }).success).toBe(false);
  });
});
