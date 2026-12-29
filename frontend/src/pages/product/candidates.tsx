import React, { useMemo, useState } from 'react';
import { Alert, Button, Card, Col, Descriptions, Divider, Input, Row, Select, Space, Table, Tag, Timeline, message } from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { useNavigate, useSearchParams } from 'react-router-dom';
import type { PageDef } from '../../types';
import { PageHeader } from '../../components';
import {
  batchMarkCandidatesDuplicate,
  batchTransferCandidatesToDd,
  errorMessage,
  getCandidate,
  getCandidateRawArtifacts,
  getCandidatesSummary,
  listCandidates,
  markCandidateDuplicate,
  requestCandidateManualReview,
  transferCandidateToDd,
  type Candidate,
} from '../../api/product';
import {
  ErrorAlert,
  ProductStatusTag,
  SOURCE_LABELS,
  formatTime,
  money,
  pageItems,
  sourceLabel,
  statusLabel,
  useAsync,
} from './common';

const TABS = [
  { value: '', label: '全部' },
  { value: 'pending', label: '待处理' },
  { value: 'needs_review', label: '待确认' },
  { value: 'transferred', label: '已转尽调' },
  { value: 'duplicate', label: '重复' },
];

export function SelectionCandidatesPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [status, setStatus] = useState('');
  const [keyword, setKeyword] = useState('');
  const [sourceType, setSourceType] = useState<string | undefined>();
  const [confidenceBand, setConfidenceBand] = useState('all');
  const [selectedKeys, setSelectedKeys] = useState<string[]>([]);
  const [selectedId, setSelectedId] = useState<string | undefined>();
  const [pageNo, setPageNo] = useState(1);
  const [pageSize, setPageSize] = useState(8);

  const conf = useMemo(() => {
    if (confidenceBand === 'high') return { confidence_min: 0.9 };
    if (confidenceBand === 'mid') return { confidence_min: 0.8, confidence_max: 0.8999 };
    if (confidenceBand === 'low') return { confidence_max: 0.7999 };
    return {};
  }, [confidenceBand]);

  const filters = useMemo(
    () => ({ status: status || undefined, source_type: sourceType, q: keyword.trim() || undefined, ...conf }),
    [status, sourceType, keyword, conf],
  );

  const summaryState = useAsync(() => getCandidatesSummary({ source_type: sourceType, q: keyword.trim() || undefined, ...conf }), [sourceType, keyword, conf]);
  const listState = useAsync(
    () => listCandidates({ ...filters, page: pageNo, page_size: pageSize }),
    [filters, pageNo, pageSize],
  );

  const rows = pageItems(listState.data);
  const summary = summaryState.data || { all: 0, pending: 0, needs_review: 0, transferred: 0, duplicate: 0 };
  const current = rows.find((row) => row.id === selectedId) || rows[0];

  const refresh = () => {
    listState.reload();
    summaryState.reload();
  };

  const transferOne = async (candidate: Candidate) => {
    try {
      const result = await transferCandidateToDd(candidate.id, {});
      message.success('已转入尽调');
      refresh();
      navigate(`/product-due-diligence?dd=${result.due_diligence?.id || ''}`);
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const batchTransfer = async () => {
    if (!selectedKeys.length) return;
    try {
      const result = await batchTransferCandidatesToDd({ ids: selectedKeys });
      const okCount = (result.results || []).filter((x: any) => x.ok).length;
      message.success(`批量转尽调完成：成功 ${okCount} / ${selectedKeys.length}`);
      setSelectedKeys([]);
      refresh();
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const batchDuplicate = async () => {
    if (!selectedKeys.length) return;
    try {
      await batchMarkCandidatesDuplicate({ ids: selectedKeys });
      message.success('已批量标记重复');
      setSelectedKeys([]);
      refresh();
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const markDuplicate = async (candidateId: string) => {
    try {
      await markCandidateDuplicate(candidateId, {});
      message.success('已标记重复');
      refresh();
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const manualReview = async (candidateId: string) => {
    try {
      await requestCandidateManualReview(candidateId, {});
      message.success('已转人工复核');
      refresh();
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  return (
    <div>
      <PageHeader page={page} />
      <Row gutter={12} style={{ marginBottom: 10 }}>
        {[
          ['候选总数', summary.all],
          ['待处理', summary.pending],
          ['待确认', summary.needs_review],
          ['已转尽调', summary.transferred],
          ['重复', summary.duplicate],
        ].map(([label, value]) => (
          <Col key={String(label)} xs={8} md={4}>
            <Card size="small" className="kpi-card">
              <div className="muted">{label}</div>
              <div style={{ fontSize: 18, fontWeight: 700 }}>{value as number}</div>
            </Card>
          </Col>
        ))}
      </Row>
      <Row gutter={12}>
        <Col xs={24} lg={18}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              {TABS.map((tab) => (
                <Button
                  key={tab.value}
                  type={status === tab.value ? 'primary' : 'default'}
                  size="small"
                  onClick={() => { setStatus(tab.value); setPageNo(1); setSelectedKeys([]); }}
                >
                  {tab.label} {tab.value === '' ? summary.all : (summary as any)[tab.value] ?? 0}
                </Button>
              ))}
            </Space>
            <Space wrap style={{ marginBottom: 10 }}>
              <Input.Search placeholder="搜索标题 / ID / 类目" style={{ width: 220 }} allowClear onSearch={(v) => { setKeyword(v); setPageNo(1); }} />
              <Select
                value={sourceType}
                onChange={(v) => { setSourceType(v); setPageNo(1); }}
                allowClear
                placeholder="来源：全部"
                style={{ width: 150 }}
                options={Object.entries(SOURCE_LABELS).map(([value, label]) => ({ value, label }))}
              />
              <Select
                value={confidenceBand}
                onChange={(v) => { setConfidenceBand(v); setPageNo(1); }}
                style={{ width: 140 }}
                options={[
                  { value: 'all', label: '置信度：全部' },
                  { value: 'high', label: '≥90%' },
                  { value: 'mid', label: '80–89%' },
                  { value: 'low', label: '<80%' },
                ]}
              />
              <Button icon={<ReloadOutlined />} onClick={refresh}>刷新</Button>
            </Space>
            <ErrorAlert error={listState.error} onRetry={refresh} />
            <Table
              size="small"
              rowKey="id"
              loading={listState.loading}
              dataSource={rows}
              pagination={{
                current: pageNo,
                pageSize,
                total: (listState.data as any)?.total || 0,
                onChange: (p, ps) => { setPageNo(p); setPageSize(ps); },
              }}
              rowSelection={{ selectedRowKeys: selectedKeys, onChange: (keys) => setSelectedKeys(keys as string[]) }}
              onRow={(record) => ({ onClick: () => setSelectedId(record.id) })}
              rowClassName={(record) => (record.id === current?.id ? 'ant-table-row-selected' : '')}
              columns={[
                {
                  title: '商品', key: 'title', render: (_: any, r: Candidate) => (
                    <Space>
                      <span className="candidate-thumb">{String(r.code || '').slice(-2)}</span>
                      <span>
                        <b>{r.title}</b>
                        <div className="muted">{r.code} · {sourceLabel(r.source_type)} · {r.category || '未分类'}</div>
                      </span>
                    </Space>
                  ),
                },
                { title: '价格', key: 'price', render: (_: any, r: Candidate) => money(r.price_amount, r.currency || 'USD') },
                { title: '置信度', key: 'confidence', render: (_: any, r: Candidate) => <Tag color={Number(r.confidence) >= 0.85 ? 'green' : Number(r.confidence) >= 0.7 ? 'orange' : 'red'}>{Math.round(Number(r.confidence || 0) * 100)}%</Tag> },
                { title: '状态', key: 'status', render: (_: any, r: Candidate) => <ProductStatusTag status={r.status} /> },
                { title: '抓取时间', key: 'created_at', render: (_: any, r: Candidate) => <span className="muted">{formatTime(r.created_at)}</span> },
                {
                  title: '操作', key: 'op', render: (_: any, r: Candidate) => (
                    <Space>
                      <Button type="link" size="small" onClick={(e) => { e.stopPropagation(); navigate(`/product-candidate-detail?id=${r.id}`); }}>查看详情</Button>
                      <Button type="link" size="small" disabled={['duplicate', 'rejected'].includes(r.status)} onClick={(e) => { e.stopPropagation(); transferOne(r); }}>转尽调</Button>
                    </Space>
                  ),
                },
              ]}
            />
            <Space style={{ marginTop: 10 }}>
              <Button type="primary" disabled={!selectedKeys.length} onClick={batchTransfer}>批量转尽调 ({selectedKeys.length})</Button>
              <Button disabled={!selectedKeys.length} onClick={batchDuplicate}>批量标记重复</Button>
            </Space>
          </Card>
        </Col>
        <Col xs={24} lg={6}>
          <Card
            className="soft-card"
            title="候选详情"
            extra={current ? <ProductStatusTag status={current.status} /> : null}
          >
            {!current ? (
              <div className="muted">暂无候选，请先从「商品抓取动作」确认入库。</div>
            ) : (
              <>
                <div className="candidate-thumb" style={{ width: 48, height: 48, fontSize: 13, marginBottom: 8 }}>图</div>
                <div style={{ fontWeight: 700, fontSize: 14 }}>{current.title}</div>
                <div className="muted">{current.code} · {sourceLabel(current.source_type)} · {current.category || '未分类'}</div>
                <Divider />
                <Descriptions
                  size="small"
                  column={1}
                  items={[
                    { key: 'price', label: '价格', children: money(current.price_amount, current.currency || 'USD') },
                    { key: 'conf', label: '字段置信度', children: <Tag color={Number(current.confidence) >= 0.85 ? 'green' : 'orange'}>{Math.round(Number(current.confidence || 0) * 100)}%</Tag> },
                    { key: 'dedupe', label: '去重', children: current.dedupe_status === 'duplicate' ? '重复' : '新商品' },
                    { key: 'next', label: '下一步', children: current.status === 'needs_review' ? '人工复核后再转尽调' : statusLabel(current.status) },
                  ]}
                />
                <Space wrap style={{ marginTop: 10 }}>
                  <Button type="primary" size="small" disabled={['duplicate', 'rejected'].includes(current.status)} onClick={() => transferOne(current)}>转尽调</Button>
                  <Button size="small" onClick={() => navigate(`/product-candidate-detail?id=${current.id}`)}>查看详情</Button>
                  <Button size="small" onClick={() => manualReview(current.id)}>转人工复核</Button>
                  <Button size="small" onClick={() => markDuplicate(current.id)}>标记重复</Button>
                </Space>
              </>
            )}
          </Card>
        </Col>
      </Row>
    </div>
  );
}

export function CandidateDetailPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const id = params.get('id') || '';
  const [artifactText, setArtifactText] = useState('');
  const detailState = useAsync(() => (id ? getCandidate(id) : Promise.resolve(null)), [id]);
  const current = detailState.data as Candidate | null | undefined;

  const loadArtifacts = async () => {
    if (!id) return;
    try {
      const data = await getCandidateRawArtifacts(id);
      const items = data.items || [];
      setArtifactText(items.length ? `${items.length} 条快照：${items.map((x: any) => x.source_url || x.object_ref || x.id).join('；')}` : '暂无原始快照');
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const transfer = async () => {
    if (!id) return;
    try {
      const result = await transferCandidateToDd(id, {});
      message.success('已转入尽调');
      navigate(`/product-due-diligence?dd=${result.due_diligence?.id || ''}`);
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const markDuplicate = async () => {
    if (!id) return;
    try {
      await markCandidateDuplicate(id, {});
      message.success('已标记重复');
      detailState.reload();
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const manualReview = async () => {
    if (!id) return;
    try {
      await requestCandidateManualReview(id, {});
      message.success('已转人工复核');
      detailState.reload();
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  if (!id) {
    return (
      <div>
        <PageHeader page={page} extra={<Button onClick={() => navigate('/product-candidates')}>返回商品候选库</Button>} />
        <Alert type="info" showIcon message="未选择候选记录" description="请从商品候选库点击「查看详情」进入。" />
      </div>
    );
  }

  const fieldConfidence = Object.entries(current?.field_confidence || {});
  const parsedFields = Object.entries(current?.parsed_fields || {});
  const relatedDd = current?.related_dd || [];
  const sources = current?.sources || [];
  const timeline = current?.timeline || [];

  return (
    <div>
      <PageHeader page={page} extra={<Button onClick={() => navigate('/product-candidates')}>返回商品候选库</Button>} />
      <ErrorAlert error={detailState.error} onRetry={detailState.reload} />
      <Row gutter={12}>
        <Col xs={24} lg={16}>
          <Card className="soft-card" title="候选商品信息" loading={detailState.loading}>
            {current ? (
              <>
                <Descriptions
                  column={2}
                  size="small"
                  items={[
                    { key: 'code', label: '候选编号', children: current.code },
                    { key: 'source', label: '来源', children: sourceLabel(current.source_type) },
                    { key: 'title', label: '标题', children: current.title },
                    { key: 'price', label: '价格', children: money(current.price_amount, current.currency || 'USD') },
                    { key: 'category', label: '类目', children: current.category || '—' },
                    { key: 'brand', label: '品牌', children: current.brand || '—' },
                    { key: 'dedupe', label: '去重', children: current.dedupe_status === 'duplicate' ? <Tag>重复</Tag> : <Tag color="green">新商品</Tag> },
                    { key: 'status', label: '状态', children: <ProductStatusTag status={current.status} /> },
                    { key: 'time', label: '抓取时间', children: formatTime(current.created_at) },
                    { key: 'url', label: '源链接', children: current.source_url ? <a href={current.source_url} target="_blank" rel="noreferrer">查看原页面</a> : '—' },
                  ]}
                />
                <Divider />
                <div className="section-title">AI 解析字段与置信度</div>
                <Table
                  size="small"
                  rowKey="k"
                  pagination={false}
                  dataSource={[...fieldConfidence.map(([k, v]) => ({ k, c: v, v: (parsedFields.find(([pk]) => pk === k) || [])[1] }))]}
                  locale={{ emptyText: '暂无字段置信度数据' }}
                  columns={[
                    { title: '字段', dataIndex: 'k' },
                    { title: '值', dataIndex: 'v', render: (v: any) => (v === undefined || v === null ? '—' : typeof v === 'object' ? JSON.stringify(v) : String(v)) },
                    { title: '置信度', dataIndex: 'c', render: (v: any) => <Tag color={Number(v) > 0.8 ? 'green' : 'orange'}>{Number(v).toFixed(2)}</Tag> },
                  ]}
                />
              </>
            ) : null}
          </Card>
        </Col>
        <Col xs={24} lg={8}>
          <Card className="soft-card ai-card" title="下一步" loading={detailState.loading}>
            <div className="muted">复核来源与字段置信度；可转尽调、转人工复核、标记重复。</div>
            <Space wrap style={{ marginTop: 12 }}>
              <Button type="primary" disabled={!current || ['duplicate', 'rejected'].includes(current.status)} onClick={transfer}>转尽调</Button>
              <Button onClick={manualReview}>转人工复核</Button>
              <Button onClick={markDuplicate}>标记重复</Button>
            </Space>
            <Divider />
            <Button size="small" onClick={loadArtifacts}>查看原页面/快照</Button>
            {artifactText ? <div className="muted" style={{ marginTop: 8 }}>{artifactText}</div> : null}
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
          <Card className="soft-card" title="来源与时间线" style={{ marginTop: 12 }} loading={detailState.loading}>
            {sources.length ? (
              <div style={{ marginBottom: 10 }}>
                {sources.map((s: any) => <div key={s.id} className="muted">{sourceLabel(s.source_type)} · {formatTime(s.last_seen_at)}</div>)}
              </div>
            ) : null}
            <Timeline
              items={timeline.length ? timeline.map((e: any) => ({ children: `${e.summary} · ${formatTime(e.created_at)}` })) : [{ children: '暂无时间线' }]}
            />
          </Card>
        </Col>
      </Row>
    </div>
  );
}
