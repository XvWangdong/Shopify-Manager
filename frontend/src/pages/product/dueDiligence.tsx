import React, { useEffect, useMemo, useState } from 'react';
import { Alert, Button, Card, Col, Descriptions, Divider, Input, InputNumber, Radio, Row, Select, Space, Table, Tag, Timeline, message } from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { useNavigate, useSearchParams } from 'react-router-dom';
import type { PageDef } from '../../types';
import { PageHeader } from '../../components';
import {
  adoptDueDiligenceSuggestedPrice,
  createDueDiligence,
  errorMessage,
  generateDueDiligenceAi,
  getDueDiligence,
  getDueDiligenceEvidence,
  getDueDiligenceSummary,
  listCandidates,
  listDueDiligences,
  patchDueDiligence,
  returnDueDiligence,
  saveDueDiligenceDraft,
  saveDueDiligenceToLibrary,
  submitDueDiligence,
  type Candidate,
  type DueDiligence,
} from '../../api/product';
import {
  ErrorAlert,
  ProductStatusTag,
  formatTime,
  money,
  num,
  pageItems,
  pct,
  sourceLabel,
  statusLabel,
  useAsync,
} from './common';

function localCalc(values: { cost: number; logistics: number; price: number; roas: number; feePct: number; refundPct: number }) {
  const fee = values.price * values.feePct / 100;
  const refund = values.price * values.refundPct / 100;
  const contribution = values.price - values.cost - values.logistics - fee - refund;
  const adCost = values.roas > 0 ? values.price / values.roas : null;
  const net = adCost !== null ? contribution - adCost : null;
  const margin = net !== null && values.price > 0 ? (net / values.price) * 100 : null;
  const breakeven = contribution > 0 ? values.price / contribution : null;
  return { gross: values.price - values.cost - values.logistics, fee, refund, adCost, net, margin, breakeven };
}

const CONCLUSIONS = [
  { value: 'shelvable', label: '可上架' },
  { value: 'shelvable_with_note', label: '可上架（需备注）' },
  { value: 'need_more', label: '待补充' },
  { value: 'not_recommended', label: '不建议' },
];

const CONCLUSION_LABELS: Record<string, string> = {
  shelvable: '可上架',
  shelvable_with_note: '可上架（需备注）',
  need_more: '待补充',
  not_recommended: '不建议',
  unavailable: '无法判断',
};

function RiskTags({ dd }: { dd: DueDiligence }) {
  const checks = (dd.risk_checks && dd.risk_checks.length ? dd.risk_checks : dd.ai_suggestion?.risk_summary) || [];
  if (!checks.length) return <div className="muted">暂无风险检查数据</div>;
  return (
    <Space wrap>
      {checks.map((item: any, idx: number) => (
        <Tag key={item.key || idx} color={item.status === 'pass' ? 'green' : item.status === 'fail' ? 'red' : 'orange'}>
          {item.label || item.key}：{item.status === 'pass' ? '通过' : item.status === 'fail' ? '不通过' : '关注/待确认'}
        </Tag>
      ))}
    </Space>
  );
}

export function DdPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const ddId = params.get('dd') || '';
  const [candidateId, setCandidateId] = useState<string | undefined>();
  const [creating, setCreating] = useState(false);
  const ddState = useAsync(() => (ddId ? getDueDiligence(ddId) : Promise.resolve(null)), [ddId]);
  const dd: DueDiligence | null = (ddState.data as DueDiligence | null) || null;
  const candidatesState = useAsync(
    () => (ddId ? Promise.resolve(null) : listCandidates({ status: 'pending', page_size: 50 })),
    [ddId],
  );

  const [cost, setCost] = useState<number>(0);
  const [logistics, setLogistics] = useState<number>(0);
  const [price, setPrice] = useState<number>(0);
  const [roas, setRoas] = useState<number>(0);
  const [feePct, setFeePct] = useState<number>(3);
  const [refundPct, setRefundPct] = useState<number>(2);
  const [conclusion, setConclusion] = useState('');
  const [note, setNote] = useState('');
  const [returnReason, setReturnReason] = useState('');
  const [busy, setBusy] = useState('');
  const [evidence, setEvidence] = useState<Record<string, any> | null>(null);

  useEffect(() => {
    if (!dd) return;
    setCost(Number(dd.product_cost ?? 0));
    setLogistics(Number(dd.logistics_cost ?? 0));
    setPrice(Number(dd.sale_price ?? 0));
    setRoas(Number(dd.target_roas ?? 0));
    setFeePct(dd.platform_fee_pct !== null && dd.platform_fee_pct !== undefined ? Number(dd.platform_fee_pct) * 100 : 3);
    setRefundPct(dd.refund_rate_pct !== null && dd.refund_rate_pct !== undefined ? Number(dd.refund_rate_pct) * 100 : 2);
    setConclusion(dd.ops_suggestion?.conclusion || '');
    setNote(dd.ops_suggestion?.note || '');
  }, [dd?.id, dd?.version]);

  const calc = useMemo(() => localCalc({ cost, logistics, price, roas, feePct, refundPct }), [cost, logistics, price, roas, feePct, refundPct]);

  const startDd = async () => {
    if (!candidateId) {
      message.warning('请选择候选商品');
      return;
    }
    setCreating(true);
    try {
      const created = await createDueDiligence({ candidate_id: candidateId });
      message.success(`已创建尽调 ${created.code}`);
      navigate(`/product-due-diligence?dd=${created.id}`);
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setCreating(false);
    }
  };

  const inputPayload = () => ({
    product_cost: cost,
    logistics_cost: logistics,
    sale_price: price,
    target_roas: roas,
    platform_fee_pct: feePct / 100,
    refund_rate_pct: refundPct / 100,
    ops_suggestion: { conclusion: conclusion || undefined, note: note || undefined },
    version: dd?.version,
  });

  const persistInputs = async () => {
    if (!dd) return null;
    const updated = await patchDueDiligence(dd.id, inputPayload());
    ddState.setData(updated);
    return updated;
  };

  const saveRecord = async () => {
    if (!dd) return;
    setBusy('save');
    try {
      const updated = await persistInputs();
      if (updated && updated.status === 'draft') {
        const saved = await saveDueDiligenceDraft(dd.id, {
          ops_suggestion: { conclusion: conclusion || undefined, note: note || undefined },
          version: updated.version,
        });
        ddState.setData(saved);
      }
      message.success('尽调记录已保存');
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setBusy('');
    }
  };

  const submitRecord = async () => {
    if (!dd) return;
    if (!conclusion) {
      message.warning('请先选择运营结论');
      return;
    }
    setBusy('submit');
    try {
      const updated = await persistInputs();
      if (updated) {
        const submitted = await submitDueDiligence(dd.id, { version: updated.version });
        ddState.setData(submitted);
        message.success('尽调已提交确认');
      }
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setBusy('');
    }
  };

  const generateAi = async () => {
    if (!dd) return;
    setBusy('ai');
    try {
      const result = await generateDueDiligenceAi(dd.id, { force: false });
      if (result?.status === 'existing' && result.ai_suggestion) {
        ddState.setData({ ...dd, ai_suggestion: result.ai_suggestion });
        message.success('已存在 AI 建议');
      } else {
        message.success('已触发 AI 建议生成');
        window.setTimeout(() => ddState.reload(), 600);
      }
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setBusy('');
    }
  };

  const adoptPrice = async () => {
    if (!dd) return;
    setBusy('adopt');
    try {
      const updated = await adoptDueDiligenceSuggestedPrice(dd.id, { version: dd.version });
      ddState.setData(updated);
      setPrice(Number(updated.sale_price ?? price));
      message.success(`已采纳建议售价 ${money(updated.sale_price, updated.currency || 'USD')}`);
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setBusy('');
    }
  };

  const saveToLibrary = async () => {
    if (!dd) return;
    setBusy('library');
    try {
      const updated = await persistInputs();
      const result = await saveDueDiligenceToLibrary(dd.id, { confirm_ai_unavailable: true, version: updated?.version ?? dd.version });
      message.success('已保存到公司商品库');
      navigate(`/product-detail?id=${result.spu?.id || ''}`);
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setBusy('');
    }
  };

  const returnToCandidate = async () => {
    if (!dd) return;
    if (!returnReason.trim()) {
      message.warning('请填写退回原因');
      return;
    }
    setBusy('return');
    try {
      const updated = await returnDueDiligence(dd.id, { reason: returnReason.trim(), version: dd.version });
      ddState.setData(updated);
      message.success('已退回候选');
      setReturnReason('');
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setBusy('');
    }
  };

  const loadEvidence = async () => {
    if (!dd) return;
    try {
      setEvidence(await getDueDiligenceEvidence(dd.id));
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  if (!ddId) {
    const candidates = pageItems(candidatesState.data);
    return (
      <div>
        <PageHeader page={page} extra={<Button onClick={() => navigate('/product-candidates')}>返回候选库</Button>} />
        <ErrorAlert error={candidatesState.error} onRetry={candidatesState.reload} />
        <Card className="soft-card" title="从候选商品开始尽调">
          <Space wrap>
            <Select
              value={candidateId}
              onChange={setCandidateId}
              placeholder="选择待处理 / 待确认候选"
              style={{ width: 360 }}
              loading={candidatesState.loading}
              options={candidates.map((c: Candidate) => ({
                value: c.id,
                label: `${c.code} · ${c.title} · ${sourceLabel(c.source_type)}`,
              }))}
            />
            <Button type="primary" loading={creating} onClick={startDd}>创建尽调</Button>
            <Button onClick={() => navigate('/product-candidates')}>去候选库</Button>
          </Space>
          <Alert
            style={{ marginTop: 12 }}
            type="info"
            showIcon
            message="尽调记录从候选库转入；已有草稿会幂等复用。"
          />
        </Card>
      </div>
    );
  }

  const ai = dd?.ai_suggestion || {};
  const status = dd?.status;
  const canSaveLibrary = conclusion === 'shelvable' && status === 'pending_confirm';
  const timeline = dd?.timeline || [];

  return (
    <div>
      <PageHeader
        page={page}
        extra={
          <Space wrap>
            <Button onClick={() => navigate('/product-dd-records')}>尽调历史</Button>
            {dd?.candidate ? <Button onClick={() => navigate(`/product-candidate-detail?id=${dd.candidate.id}`)}>查看候选</Button> : null}
          </Space>
        }
      />
      <ErrorAlert error={ddState.error} onRetry={ddState.reload} />
      {!dd && !ddState.loading ? <Alert type="warning" showIcon message="尽调记录不存在" /> : null}
      {dd ? (
        <>
          <Card className="soft-card" style={{ marginBottom: 12 }}>
            <Space wrap>
              <b>{dd.code}</b>
              <ProductStatusTag status={dd.status} />
              <Tag>{dd.revision ? `版本 rev${dd.revision}` : ''}</Tag>
              <span className="muted">候选：{dd.candidate?.code} · {dd.candidate?.title}</span>
              <span className="muted">当前售价 {money(price, dd.currency || 'USD')} · 预估毛利 {money(calc.gross)} · 单件净利 {money(calc.net)} · 净利率 {calc.margin === null ? '—' : `${calc.margin.toFixed(1)}%`} · 保本 ROAS {calc.breakeven === null ? '—' : calc.breakeven.toFixed(2)}</span>
            </Space>
          </Card>
          <Row gutter={12}>
            <Col xs={24} lg={16}>
              <Card className="soft-card" title="1 · 成本与定价">
                <Row gutter={10}>
                  <Col span={8}><div className="muted">产品成本（$）</div><InputNumber value={cost} min={0} onChange={(v) => setCost(Number(v || 0))} style={{ width: '100%' }} /></Col>
                  <Col span={8}><div className="muted">物流成本（$）</div><InputNumber value={logistics} min={0} onChange={(v) => setLogistics(Number(v || 0))} style={{ width: '100%' }} /></Col>
                  <Col span={8}><div className="muted">售价（$）</div><InputNumber value={price} min={0} onChange={(v) => setPrice(Number(v || 0))} style={{ width: '100%' }} /></Col>
                  <Col span={8}><div className="muted">目标 ROAS</div><InputNumber value={roas} min={0} step={0.1} onChange={(v) => setRoas(Number(v || 0))} style={{ width: '100%' }} /></Col>
                  <Col span={8}><div className="muted">平台/支付费率（%）</div><InputNumber value={feePct} min={0} max={100} step={0.1} onChange={(v) => setFeePct(Number(v || 0))} style={{ width: '100%' }} /></Col>
                  <Col span={8}><div className="muted">退款率预估（%）</div><InputNumber value={refundPct} min={0} max={100} step={0.1} onChange={(v) => setRefundPct(Number(v || 0))} style={{ width: '100%' }} /></Col>
                </Row>
              </Card>
              <Card className="soft-card" title="2 · 利润测算" style={{ marginTop: 12 }}>
                <Row gutter={10}>
                  {[
                    ['预估毛利', money(calc.gross)],
                    ['单件净利', money(calc.net)],
                    ['净利率', calc.margin === null ? '—' : `${calc.margin.toFixed(1)}%`],
                    ['保本 ROAS', calc.breakeven === null ? '—' : calc.breakeven.toFixed(2)],
                    ['广告费/单', money(calc.adCost)],
                  ].map(([k, v]) => (
                    <Col key={k} span={4}><Card size="small" className="kpi-card"><div className="muted">{k}</div><div style={{ fontSize: 17, fontWeight: 700, marginTop: 4 }}>{v}</div></Card></Col>
                  ))}
                </Row>
                <div className="muted" style={{ marginTop: 10 }}>口径：售价 − 成本 − 物流 − 平台费 − 退款 − 广告费（售价 ÷ 目标 ROAS）；保存时由服务端按同一口径重算。</div>
              </Card>
              <Card className="soft-card" title="3 · 风险检查" style={{ marginTop: 12 }}>
                <RiskTags dd={dd} />
                <Alert style={{ marginTop: 10 }} type="warning" showIcon message="AI 侵权初筛仅作风险初筛，不构成法律意见。" />
              </Card>
            </Col>
            <Col xs={24} lg={8}>
              <Card className="soft-card ai-card" title="AI 分析建议" extra={<Tag color="blue">Product Agent</Tag>}>
                {ai && Object.keys(ai).length ? (
                  <>
                    <b>结论：{ai.conclusion_label || CONCLUSION_LABELS[ai.conclusion] || ai.conclusion || '—'}</b>
                    <div className="muted" style={{ marginTop: 6 }}>
                      建议售价 {money(ai.suggested_price, dd.currency || 'USD')} · 风险 {ai.risk_level || '—'} · 潜力分 {ai.potential_score ?? '—'} · 置信度 {ai.confidence || '—'}
                    </div>
                    {ai.evidence?.length ? <div className="muted" style={{ marginTop: 6 }}>依据：{ai.evidence.join('；')}</div> : null}
                    {ai.model_version ? <div className="muted" style={{ marginTop: 4 }}>{ai.model_version} · {ai.prompt_version}</div> : null}
                    <Space wrap style={{ marginTop: 10 }}>
                      <Button size="small" loading={busy === 'adopt'} onClick={adoptPrice}>采纳建议售价</Button>
                      <Button size="small" onClick={loadEvidence}>查看原始依据</Button>
                    </Space>
                  </>
                ) : (
                  <>
                    <div className="muted">尚未生成 AI 建议。</div>
                    <Button size="small" type="primary" style={{ marginTop: 10 }} loading={busy === 'ai'} onClick={generateAi}>生成 AI 建议</Button>
                  </>
                )}
                {ai && Object.keys(ai).length ? (
                  <Button size="small" style={{ marginTop: 8 }} loading={busy === 'ai'} onClick={generateAi}>重新生成 AI 建议</Button>
                ) : null}
                {evidence ? (
                  <div style={{ marginTop: 10 }}>
                    <Divider style={{ margin: '8px 0' }} />
                    <div className="muted">AI 依据：{(evidence.evidence || []).join('；') || '—'}</div>
                    <div className="muted">模型 {evidence.model_version || '—'} · Prompt {evidence.prompt_version || '—'}</div>
                  </div>
                ) : null}
              </Card>
              <Card className="soft-card" title="运营分析建议（必填）" style={{ marginTop: 12 }}>
                <div className="muted">AI 建议与运营结论并存；运营结论选择「可上架」并提交后才能保存到商品库。</div>
                <Radio.Group style={{ marginTop: 10, display: 'flex', flexDirection: 'column', gap: 6 }} value={conclusion} onChange={(e) => setConclusion(e.target.value)}>
                  {CONCLUSIONS.map((c) => <Radio key={c.value} value={c.value}>{c.label}</Radio>)}
                </Radio.Group>
                <Input.TextArea rows={2} placeholder="结论备注…" style={{ marginTop: 8 }} value={note} onChange={(e) => setNote(e.target.value)} />
                <div className="muted" style={{ marginTop: 8 }}>当前状态：{statusLabel(status)} · 运营结论：{CONCLUSION_LABELS[conclusion] || '未选择'}</div>
              </Card>
              <Card className="soft-card" title="提交 / 退回" style={{ marginTop: 12 }}>
                <Space wrap>
                  <Button loading={busy === 'save'} onClick={saveRecord}>保存尽调记录</Button>
                  <Button type="primary" loading={busy === 'submit'} onClick={submitRecord}>提交确认</Button>
                </Space>
                <Divider />
                <Space.Compact style={{ width: '100%' }}>
                  <Input placeholder="退回原因" value={returnReason} onChange={(e) => setReturnReason(e.target.value)} />
                  <Button danger loading={busy === 'return'} onClick={returnToCandidate}>退回候选</Button>
                </Space.Compact>
              </Card>
              <Space wrap style={{ marginTop: 12 }}>
                <Button type="primary" disabled={!canSaveLibrary} loading={busy === 'library'} onClick={saveToLibrary}>根据建议保存到商品库</Button>
                {!canSaveLibrary ? <span className="muted">需状态「待确认」且运营结论「可上架」</span> : null}
              </Space>
              <Card className="soft-card" title="时间线" style={{ marginTop: 12 }}>
                <Timeline items={timeline.length ? timeline.map((e: any) => ({ children: `${e.summary} · ${formatTime(e.created_at)}` })) : [{ children: '暂无时间线' }]} />
              </Card>
            </Col>
          </Row>
        </>
      ) : null}
    </div>
  );
}

export function DdRecordsPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [status, setStatus] = useState('');
  const [keyword, setKeyword] = useState('');
  const [selectedId, setSelectedId] = useState<string | undefined>();
  const [pageNo, setPageNo] = useState(1);

  const summaryState = useAsync(() => getDueDiligenceSummary({ q: keyword.trim() || undefined }), [keyword]);
  const listState = useAsync(
    () => listDueDiligences({ status: status || undefined, q: keyword.trim() || undefined, page: pageNo, page_size: 8 }),
    [status, keyword, pageNo],
  );
  const rows = pageItems(listState.data);
  const summary = summaryState.data || { all: 0, draft: 0, pending_confirm: 0, in_library: 0, returned: 0 };
  const current = rows.find((r) => r.id === selectedId) || rows[0];

  const tabs = [
    { value: '', label: '全部', count: summary.all },
    { value: 'draft', label: '草稿', count: summary.draft },
    { value: 'pending_confirm', label: '待确认', count: summary.pending_confirm },
    { value: 'in_library', label: '已入商品库', count: summary.in_library },
    { value: 'returned', label: '已退回候选', count: summary.returned },
  ];

  const exportRows = () => {
    try {
      const blob = new Blob([JSON.stringify(rows, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'due-diligences.json';
      a.click();
      URL.revokeObjectURL(url);
      message.success('已导出当前页尽调历史');
    } catch {
      message.info('当前环境不支持文件导出');
    }
  };

  const refresh = () => { listState.reload(); summaryState.reload(); };

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={
          <Space wrap>
            <Button onClick={exportRows}>导出历史</Button>
            <Button type="primary" onClick={() => navigate('/product-candidates')}>从候选库开始尽调</Button>
          </Space>
        }
      />
      <Alert type="info" showIcon style={{ marginBottom: 10 }} message="流程：候选库（只存商品信息）→ 尽调历史记录（AI 建议 + 运营建议 + 测算）→ 商品库（按建议生成）" />
      <Row gutter={12} style={{ marginBottom: 10 }}>
        {[
          ['历史记录总数', summary.all],
          ['进行中', (summary.draft || 0) + (summary.pending_confirm || 0)],
          ['已入商品库', summary.in_library],
          ['已退回候选', summary.returned],
        ].map(([k, v]) => (
          <Col key={String(k)} xs={12} md={6}><Card size="small" className="kpi-card"><div className="muted">{k}</div><div style={{ fontSize: 18, fontWeight: 700 }}>{v as number}</div></Card></Col>
        ))}
      </Row>
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              {tabs.map((tab) => (
                <Button key={tab.value} size="small" type={status === tab.value ? 'primary' : 'default'} onClick={() => { setStatus(tab.value); setPageNo(1); }}>
                  {tab.label} {tab.count ?? 0}
                </Button>
              ))}
            </Space>
            <Space wrap style={{ marginBottom: 10 }}>
              <Input.Search placeholder="搜索记录编号 / 候选商品" allowClear style={{ width: 220 }} onSearch={(v) => { setKeyword(v); setPageNo(1); }} />
              <Button icon={<ReloadOutlined />} onClick={refresh}>刷新</Button>
            </Space>
            <ErrorAlert error={listState.error || summaryState.error} onRetry={refresh} />
            <Table
              size="small"
              rowKey="id"
              loading={listState.loading}
              dataSource={rows}
              pagination={{ current: pageNo, pageSize: 8, total: (listState.data as any)?.total || 0, onChange: setPageNo, showSizeChanger: false }}
              onRow={(r) => ({ onClick: () => setSelectedId(r.id) })}
              rowClassName={(r) => (r.id === current?.id ? 'ant-table-row-selected' : '')}
              columns={[
                { title: '记录编号', dataIndex: 'code', render: (v, r: DueDiligence) => <Button type="link" size="small" style={{ padding: 0 }} onClick={(e) => { e.stopPropagation(); setSelectedId(r.id); navigate(`/product-dd-detail?id=${r.id}`); }}>{v}</Button> },
                { title: '候选商品', render: (_: any, r: DueDiligence) => r.candidate?.title || r.candidate_title || r.candidate?.code || r.candidate_code || r.candidate_id || '—' },
                { title: '潜力分', dataIndex: 'potential_score', render: (v: any) => <Tag color={v >= 80 ? 'green' : v >= 70 ? 'blue' : 'orange'}>{v ?? '—'}</Tag> },
                { title: '预估毛利', dataIndex: 'gross_profit', render: (v: any) => money(v) },
                { title: '建议售价', dataIndex: 'sale_price', render: (v: any, r: DueDiligence) => money(v, r.currency || 'USD') },
                { title: '运营结论', dataIndex: 'ops_conclusion', render: (v: any) => CONCLUSION_LABELS[v] || v || '—' },
                { title: '状态', dataIndex: 'status', render: (v: any) => <ProductStatusTag status={v} /> },
                { title: '更新时间', dataIndex: 'updated_at', render: (v: any) => <span className="muted">{formatTime(v)}</span> },
                { title: '操作', key: 'op', render: (_: any, r: DueDiligence) => <Button type="link" size="small" onClick={(e) => { e.stopPropagation(); navigate(`/product-dd-detail?id=${r.id}`); }}>查看详情</Button> },
              ]}
            />
            <div className="muted" style={{ marginTop: 8 }}>保存尽调记录 → 草稿；运营结论「可上架」保存 → 待确认；按建议保存商品库 → 已入商品库；不建议/退回 → 已退回候选。</div>
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="尽调记录" extra={current ? <ProductStatusTag status={current.status} /> : null}>
            {!current ? <div className="muted">暂无尽调记录</div> : (
              <>
                <Descriptions size="small" column={1} items={[
                  { key: 'code', label: '记录', children: current.code },
                  { key: 'candidate', label: '候选', children: current.candidate?.title || current.candidate_title || current.candidate?.code || current.candidate_code || current.candidate_id || '-' },
                  { key: 'score', label: '潜力分', children: current.potential_score ?? '—' },
                  { key: 'gross', label: '预估毛利', children: money(current.gross_profit) },
                  { key: 'price', label: '建议售价', children: money(current.sale_price, current.currency || 'USD') },
                  { key: 'conclusion', label: '运营结论', children: CONCLUSION_LABELS[current.ops_conclusion] || '—' },
                  { key: 'next', label: '下一步', children: statusLabel(current.status) },
                ]} />
                <Space wrap style={{ marginTop: 10 }}>
                  <Button type="primary" size="small" onClick={() => navigate(`/product-dd-detail?id=${current.id}`)}>查看详情</Button>
                  <Button size="small" onClick={() => navigate(`/product-due-diligence?dd=${current.id}`)}>{current.status === 'draft' ? '继续尽调' : '编辑尽调'}</Button>
                  {current.status === 'in_library' ? <Button size="small" onClick={() => navigate('/product-products')}>去商品库</Button> : null}
                </Space>
              </>
            )}
          </Card>
        </Col>
      </Row>
    </div>
  );
}

export function DdDetailPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const ddId = params.get('id') || '';
  const detailState = useAsync(() => (ddId ? getDueDiligence(ddId) : Promise.resolve(null)), [ddId]);
  const dd: DueDiligence | null = (detailState.data as DueDiligence | null) || null;
  const [busy, setBusy] = useState(false);

  if (!ddId) {
    return (
      <div>
        <PageHeader page={page} extra={<Button onClick={() => navigate('/product-dd-records')}>返回尽调历史记录</Button>} />
        <Alert type="info" showIcon message="未选择尽调记录" description="请从尽调历史记录选择一条记录查看详情。" />
      </div>
    );
  }

  const saveToLibrary = async () => {
    if (!dd) return;
    setBusy(true);
    try {
      const result = await saveDueDiligenceToLibrary(dd.id, { confirm_ai_unavailable: true, version: dd.version });
      message.success('已保存到公司商品库');
      navigate(`/product-detail?id=${result.spu?.id || ''}`);
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const ai = dd?.ai_suggestion || {};
  const canSave = dd?.status === 'pending_confirm' && dd?.ops_conclusion === 'shelvable';
  const timeline = dd?.timeline || [];

  return (
    <div>
      <PageHeader
        page={page}
        extra={
          <Space wrap>
            <Button onClick={() => navigate('/product-dd-records')}>返回尽调历史记录</Button>
            {dd ? <Button onClick={() => navigate(`/product-due-diligence?dd=${dd.id}`)}>编辑尽调</Button> : null}
            <Button type="primary" disabled={!canSave} loading={busy} onClick={saveToLibrary}>根据建议保存到商品库</Button>
          </Space>
        }
      />
      <ErrorAlert error={detailState.error} onRetry={detailState.reload} />
      {dd ? (
        <Row gutter={12}>
          <Col xs={24} lg={16}>
            <Card className="soft-card" title={`尽调记录 ${dd.code} · 关联候选 ${dd.candidate?.code || dd.candidate_id}`} extra={<ProductStatusTag status={dd.status} />} loading={detailState.loading}>
              <Descriptions
                column={2}
                size="small"
                items={[
                  { key: 'cost', label: '产品成本', children: money(dd.product_cost, dd.currency || 'USD') },
                  { key: 'logistics', label: '物流成本', children: money(dd.logistics_cost, dd.currency || 'USD') },
                  { key: 'price', label: '当前售价', children: money(dd.sale_price, dd.currency || 'USD') },
                  { key: 'roas', label: '目标 ROAS', children: num(dd.target_roas, 2) },
                  { key: 'fee', label: '平台/支付费率', children: pct(dd.platform_fee_pct) },
                  { key: 'refund', label: '退款率预估', children: pct(dd.refund_rate_pct) },
                  { key: 'gross', label: '预估毛利', children: money(dd.gross_profit) },
                  { key: 'net', label: '单件净利', children: money(dd.unit_net_profit) },
                  { key: 'margin', label: '净利率', children: pct(dd.net_margin) },
                  { key: 'breakeven', label: '保本 ROAS', children: num(dd.breakeven_roas, 2) },
                  { key: 'score', label: '潜力分', children: dd.potential_score ?? '—' },
                  { key: 'ops', label: '运营结论', children: CONCLUSION_LABELS[dd.ops_conclusion] || '未选择' },
                ]}
              />
              <Divider />
              <div className="section-title">风险检查</div>
              <RiskTags dd={dd} />
            </Card>
          </Col>
          <Col xs={24} lg={8}>
            <Card className="soft-card ai-card" title="AI 分析建议" loading={detailState.loading}>
              {ai && Object.keys(ai).length ? (
                <>
                  <b>结论：{ai.conclusion_label || CONCLUSION_LABELS[ai.conclusion] || ai.conclusion || '—'}</b>
                  <div className="muted" style={{ marginTop: 6 }}>
                    建议售价 {money(ai.suggested_price, dd.currency || 'USD')} · 风险 {ai.risk_level || '—'} · 潜力分 {ai.potential_score ?? dd.potential_score ?? '—'} · 置信度 {ai.confidence || '—'}
                  </div>
                  {ai.evidence?.length ? <div className="muted" style={{ marginTop: 6 }}>依据：{ai.evidence.join('；')}</div> : null}
                  <div className="muted" style={{ marginTop: 6 }}>{ai.model_version || ''} · {ai.prompt_version || ''}</div>
                </>
              ) : <div className="muted">暂无 AI 建议</div>}
            </Card>
            <Card className="soft-card" title="运营分析建议" style={{ marginTop: 12 }} loading={detailState.loading}>
              <div className="muted">运营结论：{CONCLUSION_LABELS[dd.ops_conclusion] || '未选择'}</div>
              <div className="muted" style={{ marginTop: 6 }}>备注：{dd.ops_suggestion?.note || '—'}</div>
            </Card>
            <Card className="soft-card" title="时间线" style={{ marginTop: 12 }} loading={detailState.loading}>
              <Timeline items={timeline.length ? timeline.map((e: any) => ({ children: `${e.summary} · ${formatTime(e.created_at)}` })) : [{ children: '暂无时间线' }]} />
            </Card>
          </Col>
        </Row>
      ) : null}
    </div>
  );
}
