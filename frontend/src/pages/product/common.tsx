import React, { useCallback, useEffect, useState } from 'react';
import { Alert, Button, Select, Tag } from 'antd';
import { errorMessage, listProducts, listStores, type PageResult, type Product, type Store } from '../../api/product';

export type AsyncState<T> = {
  data: T | undefined;
  loading: boolean;
  error: unknown;
  reload: () => Promise<void>;
  setData: React.Dispatch<React.SetStateAction<T | undefined>>;
};

export function useAsync<T>(loader: () => Promise<T>, deps: React.DependencyList = []): AsyncState<T> {
  const [data, setData] = useState<T | undefined>(undefined);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await loader();
      setData(result);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(() => {
    load();
  }, [load]);
  return { data, loading, error, reload: load, setData };
}

export function ErrorAlert({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  if (!error) return null;
  return (
    <Alert
      type="error"
      showIcon
      style={{ marginBottom: 12 }}
      message={errorMessage(error)}
      action={onRetry ? <Button size="small" onClick={onRetry}>重试</Button> : undefined}
    />
  );
}

export function pageItems<T>(data: PageResult<T> | T[] | undefined | null): T[] {
  if (!data) return [];
  if (Array.isArray(data)) return data;
  return Array.isArray((data as PageResult<T>).items) ? (data as PageResult<T>).items : [];
}

const STATUS_LABELS: Record<string, string> = {
  pending: '待处理',
  needs_review: '待确认',
  transferred: '已转尽调',
  duplicate: '重复',
  rejected: '已拒绝',
  draft: '草稿',
  pending_confirm: '待确认',
  in_library: '已入商品库',
  returned: '已退回候选',
  generated: '已生成',
  compliance_failed: '合规未通过',
  published: '已发布',
  archived: '已归档',
  not_published: '未上架',
  publishing: '发布中',
  awaiting_approval: '待审批',
  failed: '失败',
  unpublished: '已下架',
  queued: '排队中',
  running: '运行中',
  succeeded: '已完成',
  cancelled: '已取消',
  selected: '已选用',
  active: '使用中',
  disabled: '已停用',
  normal: '正常',
  incomplete: '待完善',
};

const STATUS_COLORS: Record<string, string> = {
  pending: 'blue',
  needs_review: 'orange',
  transferred: 'blue',
  duplicate: 'default',
  rejected: 'red',
  draft: 'orange',
  pending_confirm: 'blue',
  in_library: 'green',
  returned: 'red',
  generated: 'green',
  compliance_failed: 'red',
  published: 'green',
  archived: 'default',
  not_published: 'default',
  publishing: 'blue',
  awaiting_approval: 'orange',
  failed: 'red',
  unpublished: 'default',
  queued: 'blue',
  running: 'blue',
  succeeded: 'green',
  cancelled: 'default',
  selected: 'green',
  active: 'green',
  disabled: 'default',
  normal: 'green',
  incomplete: 'orange',
};

export function statusLabel(status?: string | null): string {
  if (!status) return '—';
  return STATUS_LABELS[status] || status;
}

export function ProductStatusTag({ status }: { status?: string | null }) {
  return <Tag color={STATUS_COLORS[status || ''] || 'default'}>{statusLabel(status)}</Tag>;
}

export const SOURCE_LABELS: Record<string, string> = {
  meta_ad_library: 'Meta 广告库',
  sellersprite: '卖家精灵',
  single_url: '单链接',
  competitor_list_page: '竞品列表页',
};

export function sourceLabel(value?: string | null): string {
  if (!value) return '—';
  return SOURCE_LABELS[value] || value;
}

export function money(value: unknown, currency = 'USD'): string {
  if (value === null || value === undefined || value === '') return '—';
  const n = Number(value);
  if (Number.isNaN(n)) return String(value);
  const symbol = currency === 'USD' ? '$' : currency === 'CNY' ? '¥' : currency === 'EUR' ? '€' : `${currency} `;
  return `${symbol}${n.toFixed(2)}`;
}

export function num(value: unknown, digits = 2): string {
  if (value === null || value === undefined || value === '') return '—';
  const n = Number(value);
  if (Number.isNaN(n)) return String(value);
  return n.toFixed(digits);
}

export function pct(value: unknown, digits = 1): string {
  if (value === null || value === undefined || value === '') return '—';
  const n = Number(value);
  if (Number.isNaN(n)) return String(value);
  return `${(n * 100).toFixed(digits)}%`;
}

export function formatTime(value?: string | null): string {
  if (!value) return '—';
  return value.replace('T', ' ').replace('Z', '').slice(0, 19);
}

let storesCache: Store[] | null = null;
let productsCache: Product[] | null = null;

export function resetOptionCaches() {
  storesCache = null;
  productsCache = null;
}

async function loadStores(): Promise<Store[]> {
  if (!storesCache) {
    const data = await listStores({ page_size: 100 });
    storesCache = pageItems(data);
  }
  return storesCache;
}

async function loadProducts(): Promise<Product[]> {
  if (!productsCache) {
    const data = await listProducts({ page_size: 100 });
    productsCache = pageItems(data);
  }
  return productsCache;
}

export function useStores() {
  return useAsync(loadStores, []);
}

export function useProducts() {
  return useAsync(loadProducts, []);
}

export function StoreSelect({
  value,
  onChange,
  placeholder = '选择站点',
  allowClear = true,
  style,
}: {
  value?: string;
  onChange?: (value: string | undefined) => void;
  placeholder?: string;
  allowClear?: boolean;
  style?: React.CSSProperties;
}) {
  const { data, loading, error } = useAsync(loadStores, []);
  return (
    <Select
      value={value}
      onChange={onChange}
      placeholder={placeholder}
      allowClear={allowClear}
      loading={loading}
      style={{ width: '100%', ...style }}
      status={error ? 'error' : undefined}
      options={(data || []).map((store) => ({
        value: store.id,
        label: `${store.code} · ${store.name}`,
      }))}
    />
  );
}

export function ProductSelect({
  value,
  onChange,
  placeholder = '选择商品',
  style,
}: {
  value?: string;
  onChange?: (value: string | undefined) => void;
  placeholder?: string;
  style?: React.CSSProperties;
}) {
  const { data, loading, error } = useAsync(loadProducts, []);
  return (
    <Select
      value={value}
      onChange={onChange}
      placeholder={placeholder}
      allowClear
      showSearch
      optionFilterProp="label"
      loading={loading}
      style={{ width: '100%', ...style }}
      status={error ? 'error' : undefined}
      options={(data || []).map((product) => ({
        value: product.id,
        label: `${product.code} · ${product.name}`,
      }))}
    />
  );
}
