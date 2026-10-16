import { healthResponseSchema, type HealthResponse } from '@medmat/shared';
import { copy } from '@/copy/zh-CN';

export type BackendHealth =
  { reachable: true; health: HealthResponse } | { reachable: false; message: string };

/** 在服务端请求后端健康检查。后端返回 503 时仍会带回原因，一并展示。 */
export async function fetchBackendHealth(): Promise<BackendHealth> {
  const apiUrl = process.env.API_URL ?? 'http://localhost:3001';
  let body: unknown;
  try {
    const res = await fetch(`${apiUrl}/api/health`, {
      cache: 'no-store',
      signal: AbortSignal.timeout(5000),
    });
    body = await res.json();
  } catch {
    return { reachable: false, message: copy.health.unreachable };
  }
  const parsed = healthResponseSchema.safeParse(body);
  if (!parsed.success) {
    return { reachable: false, message: copy.health.invalidResponse };
  }
  return { reachable: true, health: parsed.data };
}
