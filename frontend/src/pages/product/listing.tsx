import React, { useEffect, useState } from 'react';
import { Alert, Button, Card, Descriptions, Modal, Select, Space, Table, Tag, Timeline, message } from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { useNavigate, useSearchParams } from 'react-router-dom';
import type { PageDef } from '../../types';
import { PageHeader } from '../../components';
import {
  approveApproval,
  errorMessage,
  getListing,
  listListingRecords,
  listListings,
  publishListings,
  rejectApproval,
  retryListing,
  unpublishListing,
  type Listing,
  type ListingPublishRecord,
  type Product,
  type Store,
} from '../../api/product';
import {
  ErrorAlert,
  ProductStatusTag,
  formatTime,
  pageItems,
  useAsync,
  useProducts,
  useStores,
} from './common';

export function ListingPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialSpu = searchParams.get('spu') || '';
  const [keyword, setKeyword] = useState('');
  const [status, setStatus] = useState<string | undefined>();
  const [storeFilter, setStoreFilter] = useState<string | undefined>();
  const [publishOpen, setPublishOpen] = useState(!!initialSpu);
  const [publishSpu, setPublishSpu] = useState<string | undefined>(initialSpu || undefined);
  const [publishStores, setPublishStores] = useState<string[]>([]);
  const [selectedListingId, setSelectedListingId] = useState<string | undefined>();
  const [busy, setBusy] = useState('');
  const [detailVisible, setDetailVisible] = useState(false);

  const productsState = useProducts();
  const storesState = useStores();
  const listState = useAsync(
    () => listListings({ q: keyword.trim() || undefined, status, store_id: storeFilter, page_size: 100 }),
    [keyword, status, storeFilter],
  );
  const detailState = useAsync(
    () => (selectedListingId ? getListing(selectedListingId) : Promise.resolve(null)),
    [selectedListingId],
  );
  const recordsState = useAsync(
    () => (selectedListingId ? listListingRecords(selectedListingId, { page_size: 50 }) : Promise.resolve(null)),
    [selectedListingId],
  );

  const products = pageItems(productsState.data) as Product[];
  const stores = pageItems(storesState.data) as Store[];
  const groups = pageItems(listState.data) as any[];
  const detail = detailState.data as Listing | null;
  const records = pageItems(recordsState.data);

  useEffect(() => {
    if (initialSpu) setPublishSpu(initialSpu);
  }, [initialSpu]);

  const refresh = () => {
    listState.reload();
    productsState.reload();
    storesState.reload();
    if (selectedListingId) {
      detailState.reload();
      recordsState.reload();
    }
  };

  const doPublish = async () => {
    if (!publishSpu) {
      message.warning('请选择商品');
      return;
    }
    if (!publishStores.length) {
      message.warning('请至少选择一个店铺');
      return;
    }
    setBusy('publish');
    try {
      const result = await publishListings({
        spu_id: publishSpu,
        items: publishStores.map((storeId) => ({ store_id: storeId })),
      });
      const waiting = (result.results || []).filter((r: any) => r.status === 'awaiting_approval').length;
      const queued = (result.results || []).filter((r: any) => r.status === 'queued').length;
      message.success(`上架请求已提交：排队 ${queued}，待审批 ${waiting}`);
      setPublishOpen(false);
      setPublishStores([]);
      refresh();
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setBusy('');
    }
  };

  const openDetail = (listingId: string) => {
    setSelectedListingId(listingId);
    setDetailVisible(true);
  };

  const retry = async (listingId: string) => {
    setBusy('retry');
    try {
      const result = await retryListing(listingId, {});
      if (result.record?.approval_id) {
        message.success(`已重新发起上架并进入审批：${result.record.approval_id}`);
      } else {
        message.success('已重新发起上架');
      }
      refresh();
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setBusy('');
    }
  };

  const unpublish = (listingId: string) => {
    Modal.confirm({
      title: '确认下架',
      content: '下架需人工确认；平台引用与审计会保留。',
      okText: '确认下架',
      cancelText: '取消',
      onOk: async () => {
        setBusy('unpublish');
        try {
          await unpublishListing(listingId, { confirm: true, reason: '页面人工确认下架' });
          message.success('下架请求已提交');
          refresh();
        } catch (err) {
          message.error(errorMessage(err));
        } finally {
          setBusy('');
        }
      },
    });
  };

  const decideApproval = async (approvalId: string, action: 'approve' | 'reject') => {
    try {
      if (action === 'approve') await approveApproval(approvalId, { note: '开发审批通过' });
      else await rejectApproval(approvalId, { note: '开发审批拒绝' });
      message.success(action === 'approve' ? '审批已通过' : '审批已拒绝');
      refresh();
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const columns: any[] = [
    {
      title: '商品', key: 'product', fixed: 'left', width: 220,
      render: (_: any, row: any) => (
        <Space>
          <span className="candidate-thumb">SP</span>
          <span>
            <b>{row.spu.name}</b>
            <div className="muted">{row.spu.code} · {row.spu.source_type === 'manual_upload' ? '手动上传' : '尽调导入'}</div>
          </span>
        </Space>
      ),
    },
    ...stores.map((store) => ({
      title: `${store.code}`,
      key: store.id,
      render: (_: any, row: any) => {
        const listing: Listing | undefined = (row.listings || []).find((l: Listing) => l.store_id === store.id);
        if (!listing) {
          return (
            <Space direction="vertical" size={4}>
              <Tag>未上架</Tag>
              <Button size="small" type="link" onClick={() => { setPublishSpu(row.spu.id); setPublishStores([store.id]); setPublishOpen(true); }}>发布</Button>
            </Space>
          );
        }
        return (
          <Space direction="vertical" size={4}>
            <ProductStatusTag status={listing.status} />
            {listing.failure_message ? <Tag color="red">{listing.failure_message}</Tag> : null}
            <Space wrap>
              <Button size="small" type="link" onClick={() => openDetail(listing.id)}>详情</Button>
              {listing.status === 'failed' ? <Button size="small" type="link" onClick={() => retry(listing.id)}>重试</Button> : null}
              {['published', 'failed'].includes(listing.status) ? <Button size="small" type="link" danger onClick={() => unpublish(listing.id)}>下架</Button> : null}
            </Space>
          </Space>
        );
      },
    })),
    {
      title: '操作', key: 'op', fixed: 'right', width: 150,
      render: (_: any, row: any) => (
        <Space direction="vertical" size={4}>
          <Button size="small" type="primary" onClick={() => { setPublishSpu(row.spu.id); setPublishStores(stores.map((s) => s.id)); setPublishOpen(true); }}>批量发布/更新</Button>
          <Button size="small" onClick={() => navigate(`/product-detail?id=${row.spu.id}`)}>商品详情</Button>
        </Space>
      ),
    },
  ];

  const matrixRows = (groups.length ? groups.map((g: any) => ({ spu: g.spu, listings: g.listings || [] })) : products.map((p) => ({ spu: p, listings: [] })))
    .filter((row: any) => {
      const q = keyword.trim().toLowerCase();
      if (q && !`${row.spu.code} ${row.spu.name}`.toLowerCase().includes(q)) return false;
      if (status && !(row.listings || []).some((l: Listing) => l.status === status)) return false;
      if (storeFilter && !(row.listings || []).some((l: Listing) => l.store_id === storeFilter)) return false;
      return true;
    });

  return (
    <div>
      <PageHeader page={{ ...page, actions: [] }} extra={<Space wrap><Button icon={<ReloadOutlined />} onClick={refresh}>刷新</Button></Space>} />
      <Alert type="info" showIcon message="上架统一经平台连接网关；重复上架识别为更新 Listing；失败可重试；批量上架/Agent 发起会进入审批。" style={{ marginBottom: 12 }} />
      <Card className="soft-card" style={{ marginBottom: 12 }}>
        <Space wrap>
          <Select
            allowClear
            showSearch
            placeholder="筛选商品"
            optionFilterProp="label"
            style={{ width: 260 }}
            value={keyword || undefined}
            onChange={(value) => setKeyword(value || '')}
            options={products.map((p) => ({ value: p.code, label: `${p.code} · ${p.name}` }))}
          />
          <Select
            allowClear
            placeholder="Listing 状态"
            style={{ width: 150 }}
            value={status}
            onChange={setStatus}
            options={[
              { value: 'not_published', label: '未上架' },
              { value: 'publishing', label: '发布中' },
              { value: 'awaiting_approval', label: '待审批' },
              { value: 'published', label: '已上架' },
              { value: 'failed', label: '失败' },
              { value: 'unpublished', label: '已下架' },
            ]}
          />
          <Select
            allowClear
            placeholder="筛选店铺"
            style={{ width: 160 }}
            value={storeFilter}
            onChange={setStoreFilter}
            options={stores.map((s) => ({ value: s.id, label: `${s.code} · ${s.name}` }))}
          />
          <Button onClick={refresh}>刷新矩阵</Button>
        </Space>
      </Card>
      <ErrorAlert error={listState.error || productsState.error || storesState.error} onRetry={refresh} />
      {!stores.length && !storesState.loading ? (
        <Alert type="warning" showIcon style={{ marginBottom: 12 }} message="尚未配置站点，无法展示商品 × 店铺矩阵" description="请先在共享底座创建站点（/api/v1/shared/stores）。" />
      ) : null}
      <Card className="soft-card" title="商品 × 店铺上架矩阵">
        <Table
          size="small"
          rowKey={(r: any) => r.spu.id}
          loading={listState.loading || productsState.loading || storesState.loading}
          dataSource={matrixRows}
          columns={columns}
          pagination={{ pageSize: 8 }}
          scroll={{ x: 'max-content' }}
          locale={{ emptyText: '暂无商品，请先从尽调保存或手动上传商品' }}
        />
      </Card>

      <Modal
        title="发布 / 更新 Listing"
        open={publishOpen}
        onCancel={() => setPublishOpen(false)}
        onOk={doPublish}
        okText="提交"
        confirmLoading={busy === 'publish'}
      >
        <Space direction="vertical" style={{ width: '100%' }} size={12}>
          <div>
            <div className="muted">商品（必选）</div>
            <Select
              style={{ width: '100%' }}
              showSearch
              optionFilterProp="label"
              value={publishSpu}
              onChange={setPublishSpu}
              placeholder="选择商品"
              options={products.map((p) => ({ value: p.id, label: `${p.code} · ${p.name}` }))}
            />
          </div>
          <div>
            <div className="muted">目标店铺（可多选，多选将进入审批）</div>
            <Select
              mode="multiple"
              style={{ width: '100%' }}
              value={publishStores}
              onChange={setPublishStores}
              placeholder="选择店铺"
              options={stores.map((s) => ({ value: s.id, label: `${s.code} · ${s.name}` }))}
            />
          </div>
          <div className="muted">上架要求：商品已有已发布详情页且已关联可用素材；重复上架会按更新处理。</div>
        </Space>
      </Modal>

      <Modal
        title={detail ? `Listing 详情 · ${detail.spu_id}` : 'Listing 详情'}
        open={detailVisible}
        width={860}
        onCancel={() => setDetailVisible(false)}
        footer={null}
      >
        <ErrorAlert error={detailState.error || recordsState.error} onRetry={refresh} />
        {detail ? (
          <>
            <Descriptions
              column={2}
              size="small"
              items={[
                { key: 'id', label: 'Listing ID', children: detail.id },
                { key: 'store', label: '店铺', children: detail.store_code || detail.store_id },
                { key: 'status', label: '状态', children: <ProductStatusTag status={detail.status} /> },
                { key: 'platform', label: '平台', children: detail.platform || 'shopify' },
                { key: 'product', label: '平台商品 ID', children: detail.platform_product_id || '—' },
                { key: 'handle', label: 'Handle', children: detail.platform_handle || '—' },
                { key: 'published_at', label: '最近发布', children: formatTime(detail.last_published_at) },
                { key: 'failure', label: '失败原因', children: detail.failure_message || '—' },
              ]}
            />
            <Space wrap style={{ marginTop: 10 }}>
              {detail.status === 'failed' ? <Button size="small" loading={busy === 'retry'} onClick={() => retry(detail.id)}>重试上架</Button> : null}
              {['published', 'failed'].includes(detail.status) ? <Button size="small" danger loading={busy === 'unpublish'} onClick={() => unpublish(detail.id)}>下架</Button> : null}
              {detail.platform_admin_url ? <Button size="small" onClick={() => window.open(detail.platform_admin_url, '_blank')}>平台后台</Button> : null}
            </Space>
            <div className="section-title" style={{ marginTop: 14 }}>发布记录（{records.length}）</div>
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={records}
              locale={{ emptyText: '暂无发布记录' }}
              columns={[
                { title: '尝试', dataIndex: 'attempt_no' },
                { title: '动作', dataIndex: 'action' },
                { title: '状态', dataIndex: 'status', render: (v) => <ProductStatusTag status={v} /> },
                { title: '审批单', dataIndex: 'approval_id', render: (v) => v || '—' },
                { title: '失败原因', dataIndex: 'error_message', render: (v) => v || '—' },
                { title: '创建时间', dataIndex: 'created_at', render: (v) => formatTime(v) },
                {
                  title: '审批操作', key: 'approval', render: (_: any, r: ListingPublishRecord) => (
                    r.approval_id && r.status === 'awaiting_approval' ? (
                      <Space>
                        <Button size="small" type="primary" onClick={() => decideApproval(r.approval_id!, 'approve')}>通过</Button>
                        <Button size="small" danger onClick={() => decideApproval(r.approval_id!, 'reject')}>拒绝</Button>
                      </Space>
                    ) : '—'
                  ),
                },
              ]}
            />
            {detail.timeline?.length ? (
              <>
                <div className="section-title" style={{ marginTop: 14 }}>时间线</div>
                <Timeline items={detail.timeline.map((e: any) => ({ children: `${e.summary} · ${formatTime(e.created_at)}` }))} />
              </>
            ) : null}
          </>
        ) : <div className="muted">{detailVisible ? '加载中…' : '点击矩阵单元格「详情」查看发布记录与审批。'}</div>}
      </Modal>
    </div>
  );
}
