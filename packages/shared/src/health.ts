import { z } from 'zod';

/** 健康检查中每一项的状态。 */
export const healthStatusSchema = z.enum(['ok', 'error']);

/** `GET /api/health` 的响应。后端按此类型返回，前端按此规则校验。 */
export const healthResponseSchema = z.object({
  status: healthStatusSchema,
  db: healthStatusSchema,
  /** 出错时的原因说明，正常时不返回。 */
  message: z.string().optional(),
});

export type HealthStatus = z.infer<typeof healthStatusSchema>;
export type HealthResponse = z.infer<typeof healthResponseSchema>;

// 故意写错类型，验证 CI 会失败（T002 验收第 1 条），下一个提交撤销。
export const ciTypeErrorDemo: number = 'not a number';
