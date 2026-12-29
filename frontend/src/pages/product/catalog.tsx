import React, { useState } from 'react';
import { Alert, Button, Card, Col, Descriptions, Divider, Input, InputNumber, List, Row, Select, Space, Table, Tag, Timeline, Upload, message } from 'antd';
import { PlusOutlined, ReloadOutlined, UploadOutlined } from '@ant-design/icons';
import { useNavigate, useSearchParams } from 'react-router-dom';
import type { PageDef } from '../../types';
import { PageHeader } from '../../components';
import {
  errorMessage,
  getProduct,
  listProducts,
  manualUploadProduct,
  uploadSharedFile,
  type Asset,
  type Product,
} from '../../api/product';
import {
  ErrorAlert,
  ProductStatusTag,
  formatTime,
  money,
  pageItems,
  statusLabel,
  useAsync,
} from './common';

export function ProductLibraryPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [keyword, setKeyword] = useState('');
  const [sourceType, setSourceType] = useState<string | undefined>();
  const [status, setStatus] = useState<string | undefined>();
  const [selectedId, setSelectedId] = useState<string | undefined>();
  const [pageNo, setPageNo] = useState(1);

  const listState = useAsync(
    () => listProducts({ q: keyword.trim() || undefined, source_type: sourceType, status, page: pageNo, page_size: 8 }),
    [keyword, sourceType, status, pageNo],
  );
  const rows = pageItems(listState.data);
  const selected = rows.find((r) => r.id === selectedId) || rows[0];

  return (
    <div>
      <PageHeader page={page} extra={<Button type="primary" icon={<PlusOutlined />} onClick={() => navigate('/product-manual-upload')}>手动上传商品</Button>} />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              <Input.Search placeholder="搜索 SPU / SKU / 商品名" style={{ width: 230 }} allowClear onSearch={(v) => { setKeyword(v); setPageNo(1); }} />
              <Select
                value={sourceType}
                onChange={(v) => { setSourceType(v); setPageNo(1); }}
                allowClear
                placeholder="入库方式：全部"
                style={{ width: 150 }}
                options={[
                  { value: 'dd_import', label: '尽调导入' },
                  { value: 'manual_upload', label: '手动上传' },
                ]}
              />
              <Select
                value={status}
                onChange={(v) => { setStatus(v); setPageNo(1); }}
                allowClear
                placeholder="状态：全部"
                style={{ width: 130 }}
                options={[
                  { value: 'normal', label: '正常' },
                  { value: 'incomplete', label: '待完善' },
                ]}
              />
              <Button icon={<ReloadOutlined />} onClick={listState.reload}>刷新</Button>
            </Space>
            <ErrorAlert error={listState.error} onRetry={listState.reload} />
            <Table
              size="small"
              rowKey="id"
              loading={listState.loading}
              dataSource={rows}
              pagination={{ current: pageNo, pageSize: 8, total: (listState.data as any)?.total || 0, onChange: setPageNo, showSizeChanger: false }}
              onRow={(r) => ({ onClick: () => setSelectedId(r.id) })}
              rowClassName={(r) => (r.id === selected?.id ? 'ant-table-row-selected' : '')}
              columns={[
                {
                  title: 'SPU / SKU', key: 'spu', render: (_: any, r: Product) => (
                    <Space>
                      <span className="candidate-thumb">图</span>
                      <span><b>{r.name}</b><div className="muted">{r.code} · {r.sku_count ?? 0} 个 SKU</div></span>
                    </Space>
                  ),
                },
                { title: '来源', dataIndex: 'source_type', render: (v) => <Tag color={v === 'manual_upload' ? 'purple' : 'blue'}>{v === 'manual_upload' ? '手动上传' : '尽调导入'}</Tag> },
                { title: '成本', dataIndex: 'cost_price', render: (v, r: Product) => money(v, r.currency || 'USD') },
                { title: '建议售价', dataIndex: 'suggested_price', render: (v, r: Product) => money(v, r.currency || 'USD') },
                { title: '站点数', dataIndex: 'site_count', render: (v) => v ?? 0 },
                { title: '状态', dataIndex: 'status', render: (v) => <ProductStatusTag status={v} /> },
                {
                  title: '操作', key: 'op', render: (_: any, r: Product) => (
                    <Space>
                      <Button type="link" size="small" onClick={(e) => { e.stopPropagation(); navigate(`/product-detail?id=${r.id}`); }}>详情</Button>
                      <Button type="link" size="small" onClick={(e) => { e.stopPropagation(); navigate(`/product-content?id=${r.id}`); }}>详情页</Button>
                      <Button type="link" size="small" onClick={(e) => { e.stopPropagation(); navigate(`/product-listing?spu=${r.id}`); }}>上架</Button>
                    </Space>
                  ),
                },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="当前商品快览">
            {selected ? (
              <>
                <div className="candidate-thumb" style={{ width: 48, height: 48, marginBottom: 8 }}>图</div>
                <b>{selected.name}</b>
                <div className="muted">{selected.code} · {selected.source_type === 'manual_upload' ? '手动上传' : '尽调导入'}</div>
                <Divider />
                <Descriptions size="small" column={1} items={[
                  { key: 'cost', label: '成本', children: money(selected.cost_price, selected.currency || 'USD') },
                  { key: 'price', label: '建议售价', children: money(selected.suggested_price, selected.currency || 'USD') },
                  { key: 'sites', label: '上架站点', children: selected.site_count ?? 0 },
                  { key: 'status', label: '状态', children: <ProductStatusTag status={selected.status} /> },
                  { key: 'dd', label: '关联尽调', children: selected.related_dd?.code || '—' },
                ]} />
                <Space wrap style={{ marginTop: 10 }}>
                  <Button size="small" type="primary" onClick={() => navigate(`/product-content?id=${selected.id}`)}>生成详情页</Button>
                  <Button size="small" onClick={() => navigate(`/product-listing?spu=${selected.id}`)}>上架</Button>
                </Space>
              </>
            ) : <div className="muted">暂无商品</div>}
          </Card>
          <Card className="soft-card" title="素材库与关联" style={{ marginTop: 12 }}>
            <div className="muted">已入库素材 {selected?.asset_count ?? 0} 个{selected?.related_dd ? ` · 关联尽调 ${selected.related_dd.code}` : ''}。</div>
            <Button size="small" style={{ marginTop: 8 }} onClick={() => navigate(`/product-media-gen?spu=${selected?.id || ''}`)}>去素材生成</Button>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

export function ManualUploadPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [name, setName] = useState('');
  const [category, setCategory] = useState('');
  const [brand, setBrand] = useState('');
  const [supplier, setSupplier] = useState('');
  const [skuCode, setSkuCode] = useState('');
  const [cost, setCost] = useState<number>(0);
  const [price, setPrice] = useState<number>(0);
  const [points, setPoints] = useState('');
  const [reason, setReason] = useState('');
  const [files, setFiles] = useState<Array<{ file_id: string; role: string; name?: string }>>([]);
  const [uploading, setUploading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const gross = price - cost;
  const margin = price ? (gross / price) * 100 : 0;

  const doUpload = async (file: File) => {
    setUploading(true);
    try {
      const uploaded = await uploadSharedFile(file, {
        purpose: 'product_upload',
        isShared: true,
        filename: file.name,
      });
      setFiles((prev) => [...prev, { file_id: uploaded.id, role: 'cover', name: file.name }]);
      message.success(`已上传 ${file.name}`);
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setUploading(false);
    }
    return false;
  };

  const submit = async () => {
    if (!name.trim() || !category.trim() || !skuCode.trim() || !reason.trim()) {
      message.warning('请填写商品名称、类目、SKU 编码与上传原因');
      return;
    }
    setSubmitting(true);
    try {
      const result = await manualUploadProduct({
        name: name.trim(),
        category: category.trim(),
        brand: brand.trim() || undefined,
        supplier: supplier.trim() || undefined,
        sku_code: skuCode.trim(),
        cost_price: cost,
        suggested_price: price,
        core_selling_points: points.split(/[,，]/).map((x) => x.trim()).filter(Boolean),
        reason: reason.trim(),
        files: files.map((f) => ({ file_id: f.file_id, role: f.role })),
        specs: {},
      });
      message.success('已上传到商品库（自主研发免尽调，保留上传留痕）');
      navigate(`/product-detail?id=${result.spu?.id || ''}`);
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <PageHeader page={page} extra={<Button onClick={() => navigate('/product-products')}>返回商品库</Button>} />
      <Row gutter={12}>
        <Col xs={24} lg={16}>
          <Card className="soft-card" title="自主研发商品信息">
            <Row gutter={10}>
              <Col span={12}><div className="muted">商品名称</div><Input value={name} onChange={(e) => setName(e.target.value)} placeholder="自主研发新品 A" /></Col>
              <Col span={6}><div className="muted">类目</div><Input value={category} onChange={(e) => setCategory(e.target.value)} placeholder="家居" /></Col>
              <Col span={6}><div className="muted">品牌 / 供应商</div><Input value={brand} onChange={(e) => setBrand(e.target.value)} placeholder="自有品牌" /></Col>
              <Col span={12}><div className="muted">自定义 SKU</div><Input value={skuCode} onChange={(e) => setSkuCode(e.target.value)} placeholder="SKU-OWN-001" /></Col>
              <Col span={6}><div className="muted">成本（$）</div><InputNumber value={cost} min={0} onChange={(v) => setCost(Number(v || 0))} style={{ width: '100%' }} /></Col>
              <Col span={6}><div className="muted">建议售价（$）</div><InputNumber value={price} min={0} onChange={(v) => setPrice(Number(v || 0))} style={{ width: '100%' }} /></Col>
              <Col span={12}><div className="muted">供应商（可选）</div><Input value={supplier} onChange={(e) => setSupplier(e.target.value)} /></Col>
              <Col span={12}><div className="muted">上传原因（必填，留痕）</div><Input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="自主研发免尽调上传" /></Col>
              <Col span={24}><div className="muted" style={{ marginTop: 8 }}>核心卖点（逗号分隔）</div><Input.TextArea rows={2} value={points} onChange={(e) => setPoints(e.target.value)} placeholder="轻便, 耐用, 高性价比" /></Col>
              <Col span={24}>
                <div className="muted" style={{ marginTop: 8 }}>图片与规格资料</div>
                <Upload beforeUpload={doUpload} showUploadList={false} multiple disabled={uploading}>
                  <Button icon={<UploadOutlined />} loading={uploading}>上传主图 / 细节图 / 规格资料</Button>
                </Upload>
                {files.length ? (
                  <List
                    size="small"
                    style={{ marginTop: 8 }}
                    dataSource={files}
                    renderItem={(f, idx) => (
                      <List.Item>
                        <Space>
                          <span>{f.name || f.file_id}</span>
                          <Select
                            size="small"
                            value={f.role}
                            style={{ width: 100 }}
                            onChange={(role) => setFiles((prev) => prev.map((x, i) => (i === idx ? { ...x, role } : x)))}
                            options={[['cover', '主图'], ['detail', '细节图'], ['scene', '场景图'], ['spec', '规格资料']].map(([value, label]) => ({ value, label }))}
                          />
                          <Button size="small" type="link" danger onClick={() => setFiles((prev) => prev.filter((_, i) => i !== idx))}>移除</Button>
                        </Space>
                      </List.Item>
                    )}
                  />
                ) : null}
              </Col>
            </Row>
            <Space style={{ marginTop: 14 }}>
              <Button type="primary" loading={submitting} onClick={submit}>确认上传到商品库</Button>
              <Button onClick={() => navigate('/product-products')}>取消</Button>
            </Space>
          </Card>
        </Col>
        <Col xs={24} lg={8}>
          <Card className="soft-card ai-card" title="实时预估与留痕">
            <Row gutter={8}>
              <Col span={12}><Card size="small" className="kpi-card"><div className="muted">预估毛利</div><div style={{ fontSize: 20, fontWeight: 700 }}>{money(gross)}</div></Card></Col>
              <Col span={12}><Card size="small" className="kpi-card"><div className="muted">毛利率</div><div style={{ fontSize: 20, fontWeight: 700 }}>{margin.toFixed(1)}%</div></Card></Col>
            </Row>
            <div className="muted" style={{ marginTop: 10 }}>来源：自主研发 · 免尽调 / 免审核；上传人 / 时间 / 原因留痕。</div>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

export function ProductDetailPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const id = params.get('id') || '';
  const detailState = useAsync(() => (id ? getProduct(id) : Promise.resolve(null)), [id]);
  const product: Product | null = (detailState.data as Product | null) || null;

  if (!id) {
    return (
      <div>
        <PageHeader page={page} extra={<Button onClick={() => navigate('/product-products')}>返回商品库</Button>} />
        <Alert type="info" showIcon message="未选择商品" description="请从商品库选择商品查看详情。" />
      </div>
    );
  }

  const spu = product?.spu || product;
  const skus = product?.skus || [];
  const provenance = product?.provenance || [];
  const relatedDd = product?.related_dd || [];
  const timeline = product?.timeline || [];
  const assets: Asset[] = product?.assets || [];
  const contents = product?.contents || [];

  return (
    <div>
      <PageHeader page={page} extra={<Button onClick={() => navigate('/product-products')}>返回商品库</Button>} />
      <ErrorAlert error={detailState.error} onRetry={detailState.reload} />
      <Row gutter={12}>
        <Col xs={24} lg={16}>
          <Card className="soft-card" title="商品信息" loading={detailState.loading}>
            {spu ? (
              <>
                <Descriptions
                  column={2}
                  size="small"
                  items={[
                    { key: 'spu', label: 'SPU', children: spu.code },
                    { key: 'sku', label: 'SKU', children: skus.map((s: any) => s.code).join('、') || '—' },
                    { key: 'name', label: '名称', children: spu.name },
                    { key: 'source', label: '来源', children: <Tag color={spu.source_type === 'manual_upload' ? 'purple' : 'blue'}>{spu.source_type === 'manual_upload' ? '手动上传' : '尽调导入'}</Tag> },
                    { key: 'cost', label: '成本', children: money(spu.cost_price, spu.currency || 'USD') },
                    { key: 'price', label: '建议售价', children: money(spu.suggested_price, spu.currency || 'USD') },
                    { key: 'gross', label: '单件毛利', children: money(Number(spu.suggested_price || 0) - Number(spu.cost_price || 0), spu.currency || 'USD') },
                    { key: 'sites', label: '上架站点', children: spu.site_count ?? 0 },
                    { key: 'category', label: '类目', children: spu.category || '—' },
                    { key: 'brand', label: '品牌', children: spu.brand || '—' },
                    { key: 'status', label: '状态', children: <ProductStatusTag status={spu.status} /> },
                    { key: 'points', label: '核心卖点', children: (spu.core_selling_points || []).join(' / ') || '—' },
                  ]}
                />
                <Divider />
                <div className="section-title">内容与上架</div>
                <Space wrap>
                  <Button type="primary" onClick={() => navigate(`/product-content?id=${spu.id}`)}>生成详情页</Button>
                  <Button onClick={() => navigate(`/product-media-gen?spu=${spu.id}`)}>素材生成</Button>
                  <Button onClick={() => navigate(`/product-listing?spu=${spu.id}`)}>上架</Button>
                </Space>
                <Divider />
                <div className="section-title">SKU（{skus.length}）</div>
                <Table
                  size="small"
                  rowKey="id"
                  pagination={false}
                  dataSource={skus}
                  locale={{ emptyText: '暂无 SKU' }}
                  columns={[
                    { title: 'SKU', dataIndex: 'code' },
                    { title: '名称', dataIndex: 'name' },
                    { title: '成本', dataIndex: 'cost_baseline', render: (v: any) => money(v) },
                    { title: '建议售价', dataIndex: 'suggested_price', render: (v: any) => money(v) },
                    { title: '状态', dataIndex: 'status', render: (v: any) => <ProductStatusTag status={v} /> },
                  ]}
                />
                <Divider />
                <div className="section-title">关联素材（{assets.length}）</div>
                {assets.length ? (
                  <List
                    size="small"
                    dataSource={assets}
                    renderItem={(a: Asset) => (
                      <List.Item>
                        <Space>
                          <Tag>{a.code}</Tag>
                          <span>{a.source}</span>
                          <span className="muted">角色：{a.role || '—'} · 合规：{a.compliance_status}</span>
                        </Space>
                      </List.Item>
                    )}
                  />
                ) : <div className="muted">暂无关联素材</div>}
                <Divider />
                <div className="section-title">详情页版本（{contents.length}）</div>
                {contents.length ? (
                  <Space wrap>
                    {contents.map((c: any) => (
                      <Button key={c.id} size="small" onClick={() => navigate(`/product-content?spu=${spu.id}&content=${c.id}`)}>
                        rev{c.revision} · {statusLabel(c.status)}
                      </Button>
                    ))}
                  </Space>
                ) : <div className="muted">暂无详情页草稿</div>}
              </>
            ) : null}
          </Card>
        </Col>
        <Col xs={24} lg={8}>
          <Card className="soft-card" title="来源与留痕" loading={detailState.loading}>
            {provenance.length ? provenance.map((p: any) => (
              <Descriptions
                key={p.id}
                column={1}
                size="small"
                style={{ marginBottom: 8 }}
                items={[
                  { key: 'src', label: '来源方式', children: p.source_type === 'manual_upload' ? '手动上传' : `尽调保存（${p.source_dd_id || '—'}）` },
                  { key: 'reason', label: '原因', children: p.reason || '—' },
                  { key: 'time', label: '入库时间', children: formatTime(p.uploaded_at || p.created_at) },
                  { key: 'by', label: '操作人', children: p.uploaded_by || '—' },
                  { key: 'files', label: '文件', children: (p.files || []).map((f: any) => f.file_id).join('、') || '—' },
                ]}
              />
            )) : <div className="muted">暂无来源记录</div>}
            {relatedDd.length ? (
              <>
                <Divider />
                <div className="section-title">关联尽调</div>
                {relatedDd.map((dd: any) => (
                  <Button key={dd.id} type="link" size="small" onClick={() => navigate(`/product-dd-detail?id=${dd.id}`)}>
                    {dd.code} · {statusLabel(dd.status)}
                  </Button>
                ))}
              </>
            ) : null}
          </Card>
          <Card className="soft-card" title="时间线" style={{ marginTop: 12 }} loading={detailState.loading}>
            <Timeline items={timeline.length ? timeline.map((e: any) => ({ children: `${e.summary} · ${formatTime(e.created_at)}` })) : [{ children: '暂无时间线' }]} />
          </Card>
        </Col>
      </Row>
    </div>
  );
}
