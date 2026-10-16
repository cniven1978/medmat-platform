import { HealthStatus } from '@/components/health-status';
import { copy } from '@/copy/zh-CN';
import { fetchBackendHealth } from '@/lib/health';

// 每次访问都实时查询后端状态，不做静态生成。
export const dynamic = 'force-dynamic';

export default async function HomePage() {
  const result = await fetchBackendHealth();
  return (
    <main style={{ maxWidth: 720, margin: '0 auto', padding: '48px 16px' }}>
      <h1 style={{ fontSize: 28, marginBottom: 24 }}>{copy.platformName}</h1>
      <HealthStatus result={result} />
    </main>
  );
}
