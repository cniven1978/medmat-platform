'use client';

import { Alert, Card, Descriptions, Tag } from 'antd';
import { copy } from '@/copy/zh-CN';
import type { BackendHealth } from '@/lib/health';

function StatusTag({ ok }: { ok: boolean }) {
  return <Tag color={ok ? 'success' : 'error'}>{ok ? copy.health.ok : copy.health.error}</Tag>;
}

export function HealthStatus({ result }: { result: BackendHealth }) {
  return (
    <Card title={copy.health.title}>
      <Descriptions column={1}>
        <Descriptions.Item label={copy.health.backend}>
          <StatusTag ok={result.reachable} />
        </Descriptions.Item>
        <Descriptions.Item label={copy.health.database}>
          <StatusTag ok={result.reachable && result.health.db === 'ok'} />
        </Descriptions.Item>
      </Descriptions>
      {!result.reachable && (
        <Alert style={{ marginTop: 16 }} type="error" showIcon title={result.message} />
      )}
      {result.reachable && result.health.message && (
        <Alert style={{ marginTop: 16 }} type="error" showIcon title={result.health.message} />
      )}
    </Card>
  );
}
