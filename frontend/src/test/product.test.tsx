import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  ApiError,
  apiRequest,
  createCrawlTask,
  errorMessage,
  listCandidates,
  newIdempotencyKey,
} from '../api/product';
import { SelectionCrawlPage } from '../pages/product/crawl';
import { resetOptionCaches } from '../pages/product/common';
import type { PageDef } from '../types';

function envelope(data: any, code = 'OK', message = 'success') {
  return { code, message, data, request_id: 'req_test', trace_id: 'trace_test' };
}

function jsonResponse(body: any, status = 200) {
  return {
    status,
    ok: status >= 200 && status < 300,
    text: async () => JSON.stringify(body),
  } as unknown as Response;
}

const CRAWL_PAGE: PageDef = {
  id: 'product-discovery',
  domain: '商品',
  name: '商品抓取动作',
  type: 'selection-crawl',
  desc: '抓取并预览候选商品',
};

describe('product api client', () => {
  beforeEach(() => {
    resetOptionCaches();
    vi.unstubAllGlobals();
  });

  it('parses unified envelope and returns data', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(envelope({ items: [], total: 0 })));
    vi.stubGlobal('fetch', fetchMock);
    const data = await apiRequest('/product/candidates');
    expect(data).toEqual({ items: [], total: 0 });
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/product/candidates', expect.objectContaining({ method: 'GET' }));
  });

  it('throws ApiError with code and details on domain error', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse(
          { code: 'PRODUCT_SKU_DUPLICATE', message: 'SKU 编码重复', details: [{ field: 'sku', message: '重复' }] },
          409,
        ),
      ),
    );
    await expect(apiRequest('/product/products/manual-uploads', { body: {} })).rejects.toMatchObject({
      code: 'PRODUCT_SKU_DUPLICATE',
      status: 409,
    });
    try {
      await apiRequest('/product/products/manual-uploads', { body: {} });
    } catch (err) {
      expect(err).toBeInstanceOf(ApiError);
      expect(errorMessage(err)).toContain('SKU 编码重复');
      expect(errorMessage(err)).toContain('重复');
    }
  });

  it('adds Idempotency-Key and serializes query params', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse(envelope({ task_id: 't1', status: 'queued' }, 'OK'), 202),
    );
    vi.stubGlobal('fetch', fetchMock);
    await createCrawlTask({ source_type: 'meta_ad_library', query: { keyword: 'x' } });
    const [, init] = fetchMock.mock.calls[0];
    expect(init.method).toBe('POST');
    expect(init.headers['Idempotency-Key']).toMatch(/^crawl-/);
    expect(JSON.parse(init.body).source_type).toBe('meta_ad_library');

    fetchMock.mockClear();
    fetchMock.mockResolvedValue(jsonResponse(envelope({ items: [], page: 1, page_size: 20, total: 0 })));
    await listCandidates({ status: 'pending', q: 'test', page: 2 });
    expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/product/candidates?status=pending&q=test&page=2');
  });

  it('generates unique idempotency keys with prefix', () => {
    const a = newIdempotencyKey('demo');
    const b = newIdempotencyKey('demo');
    expect(a).toMatch(/^demo-/);
    expect(a).not.toBe(b);
  });
});

describe('SelectionCrawlPage', () => {
  beforeEach(() => {
    resetOptionCaches();
    vi.unstubAllGlobals();
  });

  it('loads recent tasks and templates from real API', async () => {
    const fetchMock = vi.fn().mockImplementation(async (url: string) => {
      if (url.includes('/product/crawl-tasks')) {
        return jsonResponse(envelope({
          items: [{ id: 'task-1', task_id: 'task-1', code: 'CR-001', source_type: 'meta_ad_library', status: 'succeeded', created_at: '2026-12-29T01:02:03Z' }],
          page: 1,
          page_size: 10,
          total: 1,
        }));
      }
      if (url.includes('/product/crawl-templates')) {
        return jsonResponse(envelope({ items: [{ id: 'tpl-1', name: 'Meta 模板', source_type: 'meta_ad_library' }], page: 1, page_size: 20, total: 1 }));
      }
      return jsonResponse(envelope({}));
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<MemoryRouter><SelectionCrawlPage page={CRAWL_PAGE} /></MemoryRouter>);
    expect(screen.getByRole('button', { name: /开始抓取并预览/ })).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText(/CR-001/)).toBeInTheDocument());
    expect(screen.getByText('Meta 模板')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining('/api/v1/product/crawl-tasks?page_size=10'), expect.any(Object));
  });
});
