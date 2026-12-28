import React, { useMemo, useState } from 'react';
import {
  Alert, Button, Card, Checkbox, Col, Descriptions, Divider, Drawer, Form, Input, List, Modal,
  Progress, Row, Select, Space, Statistic, Steps, Table, Tag, Timeline, message,
} from 'antd';
import { useNavigate } from 'react-router-dom';
import type { PageDef } from '../types';
import { PageHeader, StatusTag } from '../components';

const SITE_PERF = [
  { site: 'S01', operator: '张三', gmv: 120000, orders: 7360, ad: 41000, roas: 2.3, net: 25800, rank: 1 },
  { site: 'S02', operator: '李四', gmv: 98000, orders: 6020, ad: 33000, roas: 1.9, net: 20200, rank: 2 },
  { site: 'S03', operator: '王五', gmv: 82000, orders: 5040, ad: 28000, roas: 2.0, net: 17500, rank: 3 },
];

const TREND = [
  { day: '11-12', gmv: 38, prev: 35 },
  { day: '11-13', gmv: 41, prev: 38 },
  { day: '11-14', gmv: 44, prev: 40 },
  { day: '11-15', gmv: 42, prev: 41 },
  { day: '11-16', gmv: 46, prev: 42 },
  { day: '11-17', gmv: 44, prev: 43 },
  { day: '11-18', gmv: 45, prev: 44 },
];

function fmtMoney(n: number) {
  return `$${n.toLocaleString()}`;
}

export function DataDashboardPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [site, setSite] = useState('全部');
  const [drillSite, setDrillSite] = useState<string | null>(null);
  const rows = SITE_PERF.filter((r) => site === '全部' || r.site === site);
  const total = rows.reduce((acc, r) => ({ gmv: acc.gmv + r.gmv, orders: acc.orders + r.orders, ad: acc.ad + r.ad, net: acc.net + r.net, roasSum: acc.roasSum + r.roas * r.ad }), { gmv: 0, orders: 0, ad: 0, net: 0, roasSum: 0 });
  const roas = total.ad ? (total.roasSum / total.ad).toFixed(1) : '—';
  const drill = SITE_PERF.find((r) => r.site === drillSite);
  const maxGmv = Math.max(...TREND.map((t) => t.gmv));

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={<Space wrap><Button onClick={() => message.info('已导出经营看板（原型）')}>导出</Button><Button type="primary" onClick={() => { if (rows.length) setDrillSite(rows[0].site); }}>下钻</Button></Space>}
      />
      <Card className="soft-card" style={{ marginBottom: 12 }}>
        <Space wrap>
          <Select defaultValue="期间：2026-11" style={{ width: 150 }} options={['期间：2026-11', '期间：2026-10', '近 7 天'].map((v) => ({ value: v, label: v }))} />
          <Select value={site} onChange={setSite} style={{ width: 120 }} options={['全部', 'S01', 'S02', 'S03'].map((v) => ({ value: v, label: `站点：${v}` }))} />
          <Tag color="blue">语义层 v1.2</Tag>
          <span className="muted">只读分析 · 按站点 / 角色裁剪 · 口径版本化</span>
        </Space>
      </Card>

      <Row gutter={12} style={{ marginBottom: 12 }}>
        {[
          ['GMV', fmtMoney(total.gmv), '+6.1%'],
          ['订单', total.orders.toLocaleString(), '+5.0%'],
          ['广告花费', fmtMoney(total.ad), '+8.4%'],
          ['ROAS', String(roas), '-0.2'],
          ['净利润', fmtMoney(total.net), '-2.3%'],
        ].map(([title, value, delta]) => (
          <Col key={title} xs={12} md={8} xl={4}>
            <Card className="soft-card kpi-card"><Statistic title={title} value={value} suffix={<span className="delta">{delta}</span>} /></Card>
          </Col>
        ))}
      </Row>

      <Row gutter={12}>
        <Col xs={24} lg={16}>
          <Card className="soft-card" title="GMV 趋势（近 7 天 vs 上期）">
            <div style={{ display: 'flex', alignItems: 'flex-end', gap: 16, height: 170, padding: '6px 4px 0' }}>
              {TREND.map((t) => (
                <div key={t.day} style={{ flex: 1, textAlign: 'center' }}>
                  <div style={{ display: 'flex', gap: 4, alignItems: 'flex-end', justifyContent: 'center', height: 120 }}>
                    <div title={`上期 $${t.prev}k`} style={{ width: 12, height: `${(t.prev / 50) * 110}px`, background: '#dbe7ff', borderRadius: '4px 4px 0 0' }} />
                    <div title={`本期 $${t.gmv}k`} style={{ width: 12, height: `${(t.gmv / maxGmv) * 110}px`, background: 'linear-gradient(180deg,#60a5fa,#2f6bff)', borderRadius: '4px 4px 0 0' }} />
                  </div>
                  <div className="muted" style={{ marginTop: 6 }}>{t.day}</div>
                </div>
              ))}
            </div>
          </Card>
          <Card className="soft-card" title="站点排名与明细" style={{ marginTop: 12 }}>
            <Table
              size="small"
              rowKey="site"
              dataSource={rows}
              pagination={false}
              onRow={(r) => ({ onClick: () => setDrillSite(r.site) })}
              columns={[
                { title: '排名', dataIndex: 'rank', render: (v) => <Tag color={v === 1 ? 'gold' : 'default'}>#{v}</Tag> },
                { title: '站点', dataIndex: 'site', render: (v) => <Button type="link" size="small" style={{ padding: 0 }} onClick={() => setDrillSite(v)}>{v}</Button> },
                { title: '运营', dataIndex: 'operator' },
                { title: 'GMV', dataIndex: 'gmv', render: (v) => fmtMoney(v) },
                { title: 'ROAS', dataIndex: 'roas', render: (v) => <Tag color={v >= 2.2 ? 'green' : v >= 2 ? 'blue' : 'orange'}>{v}</Tag> },
                { title: '广告费', dataIndex: 'ad', render: (v) => fmtMoney(v) },
                { title: '净利润', dataIndex: 'net', render: (v) => fmtMoney(v) },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={8}>
          <Card className="soft-card ai-card" title="经营建议" extra={<Tag color="blue">Intelligence Agent</Tag>}>
            <div style={{ lineHeight: 1.7 }}>
              S02 ROAS 1.9 低于站点均值，建议优先复盘 Meta 素材 A 点击率；S01 净利润领先但广告费占比 34%。
            </div>
            <div className="muted" style={{ marginTop: 6 }}>依据：语义层 v1.2 · 2026-11-01..18 · 样本 18 天 · 置信度 0.81</div>
            <Alert style={{ marginTop: 10 }} type="info" showIcon message="只读分析，不回写业务数据；建议需人工确认后执行。" />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" type="primary" onClick={() => navigate('/data-semantic')}>语义问答下钻</Button>
              <Button size="small" onClick={() => navigate('/marketing-review')}>去复盘参考库</Button>
            </Space>
          </Card>
          <Card className="soft-card" title="站点排名" style={{ marginTop: 12 }}>
            {SITE_PERF.map((r) => (
              <div key={r.site} style={{ marginBottom: 10 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}><span>{r.rank}. {r.site} · {r.operator}</span><span className="muted">{fmtMoney(r.gmv)}</span></div>
                <Progress percent={Math.round((r.gmv / SITE_PERF[0].gmv) * 100)} size="small" showInfo={false} />
              </div>
            ))}
          </Card>
        </Col>
      </Row>

      <Drawer title={`站点下钻 · ${drill?.site || ''}`} open={!!drillSite} onClose={() => setDrillSite(null)} width={420}>
        {drill ? (
          <>
            <Descriptions size="small" column={1} items={[
              { key: 'site', label: '站点 / 运营', children: `${drill.site} · ${drill.operator}` },
              { key: 'gmv', label: 'GMV', children: fmtMoney(drill.gmv) },
              { key: 'orders', label: '订单', children: drill.orders.toLocaleString() },
              { key: 'ad', label: '广告费', children: fmtMoney(drill.ad) },
              { key: 'roas', label: 'ROAS', children: drill.roas },
              { key: 'net', label: '净利润', children: fmtMoney(drill.net) },
            ]} />
            <Space wrap style={{ marginTop: 12 }}>
              <Button size="small" onClick={() => { navigate('/finance-profit'); setDrillSite(null); }}>利润明细</Button>
              <Button size="small" onClick={() => { navigate('/data-funnel'); setDrillSite(null); }}>站内漏斗</Button>
              <Button size="small" onClick={() => { navigate('/trade-orders'); setDrillSite(null); }}>订单</Button>
            </Space>
          </>
        ) : null}
      </Drawer>
    </div>
  );
}

const FUNNEL_STEPS = [
  { step: '访问', base: 120000, rate: '—', delta: '+3.2%' },
  { step: '加购', base: 18000, rate: '15.0%', delta: '+1.8%' },
  { step: '下单', base: 6200, rate: '34.4%', delta: '-2.1%' },
  { step: '支付', base: 5800, rate: '93.5%', delta: '-1.9%' },
];

export function FunnelPage({ page }: { page: PageDef }) {
  const [site, setSite] = useState('全部');
  const [channel, setChannel] = useState('全部');
  const [compare, setCompare] = useState(true);
  const [drillStep, setDrillStep] = useState<string | null>(null);
  const factor = (site === 'S01' ? 0.4 : site === 'S02' ? 0.33 : site === 'S03' ? 0.27 : 1) * (channel === '全部' ? 1 : channel === 'Meta' ? 0.62 : channel === 'TikTok' ? 0.23 : 0.15);
  const rows = FUNNEL_STEPS.map((s, idx) => ({
    ...s,
    count: Math.round(s.base * factor),
    rate: idx === 0 ? '—' : s.rate,
  }));
  const max = rows[0].count || 1;
  const conv = ((rows[3].count / Math.max(rows[0].count, 1)) * 100).toFixed(1);
  const drill = rows.find((r) => r.step === drillStep);

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={<Space wrap><Button onClick={() => setCompare((v) => !v)}>{compare ? '关闭对比' : '对比上期'}</Button><Button type="primary" onClick={() => message.info('已下钻到明细（原型）')}>下钻</Button></Space>}
      />
      <Card className="soft-card" style={{ marginBottom: 12 }}>
        <Space wrap>
          <Select value={site} onChange={setSite} style={{ width: 120 }} options={['全部', 'S01', 'S02', 'S03'].map((v) => ({ value: v, label: `站点：${v}` }))} />
          <Select defaultValue="日期：近 7 天" style={{ width: 150 }} options={['日期：近 7 天', '日期：近 30 天'].map((v) => ({ value: v, label: v }))} />
          <Select value={channel} onChange={setChannel} style={{ width: 130 }} options={['全部', 'Meta', 'TikTok', 'Google'].map((v) => ({ value: v, label: `渠道：${v}` }))} />
          <Checkbox checked={compare} onChange={(e) => setCompare(e.target.checked)}>对比上期</Checkbox>
        </Space>
      </Card>
      <Row gutter={10} style={{ marginBottom: 12 }}>
        {[
          ['访问', rows[0].count.toLocaleString(), '+3.2%'],
          ['加购', rows[1].count.toLocaleString(), '+1.8%'],
          ['下单', rows[2].count.toLocaleString(), '-2.1%'],
          ['支付', rows[3].count.toLocaleString(), '-1.9%'],
          ['转化率', `${conv}%`, '-0.2%'],
        ].map(([title, value, delta]) => (
          <Col key={title} xs={12} md={8} xl={4}>
            <Card size="small" className="kpi-card"><Statistic title={title} value={value} suffix={<span className="delta">{delta}</span>} /></Card>
          </Col>
        ))}
      </Row>
      <Row gutter={12}>
        <Col xs={24} lg={15}>
          <Card className="soft-card" title="站内漏斗">
            {rows.map((r, idx) => (
              <div key={r.step} style={{ marginBottom: 14 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                  <span><b>{r.step}</b> <span className="muted">{r.count.toLocaleString()}</span></span>
                  <Space><span className="muted">{idx === 0 ? '—' : `上一步转化 ${r.rate}`}</span><Tag color={r.delta.startsWith('+') ? 'green' : 'red'}>{r.delta}</Tag></Space>
                </div>
                <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                  <div style={{ flex: 1, background: '#eef2f9', borderRadius: 6, height: 26, overflow: 'hidden' }}>
                    <div style={{ width: `${Math.max(4, (r.count / max) * 100)}%`, height: '100%', borderRadius: 6, background: idx === 0 ? '#2f6bff' : idx === 1 ? '#4f86ff' : idx === 2 ? '#7aa4ff' : '#a5c2ff', cursor: 'pointer' }} onClick={() => setDrillStep(r.step)} />
                  </div>
                  {compare ? <div style={{ width: 100, height: 26, background: '#f8fafc', border: '1px dashed var(--border)', borderRadius: 6, display: 'grid', placeItems: 'center' }} className="muted">上期 {Math.round(r.count / (1 + parseFloat(r.delta) / 100)).toLocaleString()}</div> : null}
                </div>
              </div>
            ))}
          </Card>
        </Col>
        <Col xs={24} lg={9}>
          <Card className="soft-card" title="漏斗明细">
            <Table
              size="small"
              rowKey="step"
              pagination={false}
              dataSource={rows}
              onRow={(r) => ({ onClick: () => setDrillStep(r.step) })}
              columns={[
                { title: '步骤', dataIndex: 'step' },
                { title: '人数', dataIndex: 'count', render: (v) => v.toLocaleString() },
                { title: '转化率', dataIndex: 'rate' },
                { title: '环比', dataIndex: 'delta', render: (v) => <Tag color={v.startsWith('+') ? 'green' : 'red'}>{v}</Tag> },
              ]}
            />
            <Alert style={{ marginTop: 12 }} type="info" showIcon message="口径：站内埋点 + 归因窗口 7 天；只读分析，不拥有源业务数据。" />
          </Card>
        </Col>
      </Row>

      <Drawer title={`漏斗下钻 · ${drill?.step || ''}`} open={!!drillStep} onClose={() => setDrillStep(null)} width={380}>
        {drill ? (
          <>
            <Descriptions size="small" column={1} items={[
              { key: 'step', label: '步骤', children: drill.step },
              { key: 'count', label: '人数', children: drill.count.toLocaleString() },
              { key: 'rate', label: '转化率', children: drill.rate },
              { key: 'delta', label: '环比', children: drill.delta },
              { key: 'site', label: '站点 / 渠道', children: `${site} · ${channel}` },
            ]} />
            <Alert style={{ marginTop: 12 }} type="info" showIcon message="可继续下钻到商品 / 渠道 / 时间维度（原型）。" />
          </>
        ) : null}
      </Drawer>
    </div>
  );
}

type QAItem = { q: string; metrics: Array<[string, string, string]>; answer: string; evidence: string; confidence: string };

const QA_SEED: QAItem[] = [
  {
    q: 'S01 最近 7 天 ROAS 下降的原因是什么？',
    metrics: [['ROAS', '1.9', '-18%'], ['花费', '$12,400', '+12%'], ['转化', '182', '-9%']],
    answer: '素材 A 点击率下降；Meta 账户 B 花费上升；客单价持平。',
    evidence: '语义层 v1.2 · 2026-11-11..18 · 样本 7 天',
    confidence: '0.86',
  },
];

export function SemanticQaPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [items, setItems] = useState<QAItem[]>(QA_SEED);
  const [input, setInput] = useState('');

  const ask = (text?: string) => {
    const q = (text ?? input).trim();
    if (!q) return;
    setItems((prev) => [...prev, {
      q,
      metrics: [['GMV', '$300,000', '+6.1%'], ['ROAS', '2.1', '-0.2'], ['净利润', '$46,000', '-2.3%']],
      answer: '已通过语义层只读查询生成建议（原型）：S02 ROAS 下滑主要来自素材 A 点击率下降与花费上升；结论需人工确认后执行。',
      evidence: '语义层 v1.2 · 2026-11-01..18 · 样本 18 天 · 权限：按站点裁剪',
      confidence: '0.79',
    }]);
    setInput('');
  };

  return (
    <div>
      <PageHeader page={{ ...page, actions: [] }} />
      <Alert type="info" showIcon style={{ marginBottom: 10 }} message="AI 只能经语义层只读问数，不直连业务库；每次查询写入审计，结论带依据、样本量与置信度。" />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card" title="语义问答">
            {items.map((it, idx) => (
              <div key={idx} style={{ marginBottom: 16 }}>
                <div className="agent-msg user" style={{ marginBottom: 8 }}>问：{it.q}</div>
                <Row gutter={8} style={{ marginBottom: 8 }}>
                  {it.metrics.map(([k, v, d]) => (
                    <Col key={k} xs={8}>
                      <Card size="small" className="kpi-card"><Statistic title={k} value={v} suffix={<span className="delta">{d}</span>} /></Card>
                    </Col>
                  ))}
                </Row>
                <Card size="small" className="ai-card">
                  <div className="ai-card-title"><Tag color="blue">AI 建议</Tag><span className="muted">结论 + 依据 + 置信度 {it.confidence}</span></div>
                  <div style={{ margin: '8px 0', lineHeight: 1.7 }}>{it.answer}</div>
                  <div className="muted">依据：{it.evidence}</div>
                  <Space wrap style={{ marginTop: 8 }}>
                    <Button size="small" onClick={() => navigate('/marketing-review')}>下钻素材</Button>
                    <Button size="small" onClick={() => navigate('/trade-orders')}>查看订单</Button>
                    <Button size="small" onClick={() => message.success('已保存为报告（原型）')}>保存为报告</Button>
                    <Button size="small" type="primary" onClick={() => { message.info('已发起 Agent 追问（原型）'); navigate('/agent-copilot'); }}>问 Agent</Button>
                  </Space>
                </Card>
              </div>
            ))}
            <Space.Compact style={{ width: '100%' }}>
              <Input value={input} onChange={(e) => setInput(e.target.value)} onPressEnter={() => ask()} placeholder="输入业务问题，如：S02 最近 7 天 ROAS 为什么下降？" />
              <Button type="primary" onClick={() => ask()}>提问</Button>
            </Space.Compact>
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="快捷提问">
            <Space direction="vertical" style={{ width: '100%' }}>
              {['S01 最近 7 天 ROAS 下降的原因是什么？', 'S03 哪些 SKU 低于安全库存？', '本月净利润与上月对比如何？'].map((q) => (
                <Button key={q} block style={{ textAlign: 'left', whiteSpace: 'normal', height: 'auto', padding: '6px 10px' }} onClick={() => ask(q)}>{q}</Button>
              ))}
            </Space>
            <Divider style={{ margin: '12px 0' }} />
            <div className="section-title">查询记录</div>
            <List size="small" dataSource={items} renderItem={(it) => <List.Item><span className="muted">{it.q}</span></List.Item>} />
          </Card>
          <Card className="soft-card" title="口径与权限" style={{ marginTop: 12 }}>
            <Descriptions size="small" column={1} items={[
              { key: 'v', label: '语义层版本', children: 'v1.2' },
              { key: 'scope', label: '数据权限', children: '按站点 / 角色裁剪' },
              { key: 'audit', label: '审计', children: '查询写入审计' },
              { key: 'rule', label: '边界', children: '只读，不回写业务数据' },
            ]} />
            <Button size="small" style={{ marginTop: 8 }} onClick={() => navigate('/data-semantic-layer')}>查看指标口径</Button>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

type MetricRow = { metric: string; version: string; owner: string; dims: string; status: string; updated: string; definition: string; lineage: string[] };

const METRIC_SEED: MetricRow[] = [
  { metric: 'GMV', version: 'v1.2', owner: '数据组', dims: '站点/期间', status: '生效', updated: '11-18', definition: '支付订单金额合计（USD）', lineage: ['订单.支付', '退款.冲减'] },
  { metric: '净利润', version: 'v1.2', owner: '财务', dims: '站点/期间', status: '生效', updated: '11-18', definition: '销售额 - 广告费 - 成本 - 物流 - 退款', lineage: ['订单', '广告', '成本', '退款'] },
  { metric: '广告费', version: 'v1.1', owner: '营销', dims: '站点/平台', status: '生效', updated: '11-10', definition: '平台回传花费 + 分摊调整', lineage: ['广告.花费', '充值分摊'] },
  { metric: '提成', version: 'v1.2', owner: '财务', dims: '运营/期间', status: '草稿', updated: '11-18', definition: '净利润 × 8%', lineage: ['净利润'] },
];

export function SemanticLayerPage({ page }: { page: PageDef }) {
  const [rows, setRows] = useState(METRIC_SEED);
  const [selectedMetric, setSelectedMetric] = useState('净利润');
  const [status, setStatus] = useState('全部');
  const [owner, setOwner] = useState('全部');
  const [lineageOpen, setLineageOpen] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [form] = Form.useForm();
  const current = rows.find((r) => r.metric === selectedMetric) || rows[0];
  const filtered = rows.filter((r) => (status === '全部' || r.status === status) && (owner === '全部' || r.owner === owner));

  const publish = () => {
    Modal.confirm({
      title: `发布 ${current.metric} ${current.version}？`,
      content: '发布新口径版本会生成新版本并留痕；历史报表按原版本口径可追溯，不覆盖历史数据。',
      okText: '发布版本',
      onOk: () => {
        const nextVersion = current.version.replace(/v(\d+)\.(\d+)/, (_, major, minor) => `v${major}.${Number(minor) + 1}`);
        setRows((list) => list.map((r) => (r.metric === current.metric ? { ...r, version: nextVersion, status: '生效', updated: '11-18' } : r)));
        message.success(`已发布 ${current.metric} ${nextVersion}（原型）`);
      },
    });
  };
  const create = () => {
    form.validateFields().then((v) => {
      const next: MetricRow = {
        metric: v.metric,
        version: 'v0.1',
        owner: v.owner,
        dims: v.dims,
        status: '草稿',
        updated: '11-18',
        definition: v.definition,
        lineage: v.lineage ? String(v.lineage).split(/[、,，/]/).map((x: string) => x.trim()).filter(Boolean) : ['业务域数据'],
      };
      setRows((list) => [next, ...list]);
      setSelectedMetric(next.metric);
      setCreateOpen(false);
      form.resetFields();
      message.success('指标草稿已新增（原型）；需定义血缘并发布版本');
    }).catch(() => undefined);
  };

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={<Space wrap><Button type="primary" onClick={() => setCreateOpen(true)}>新增指标</Button><Button onClick={publish}>发布版本</Button></Space>}
      />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              <Select value={status} onChange={setStatus} style={{ width: 130 }} options={['全部', '生效', '草稿'].map((v) => ({ value: v, label: `状态：${v}` }))} />
              <Select value={owner} onChange={setOwner} style={{ width: 130 }} options={['全部', '数据组', '财务', '营销'].map((v) => ({ value: v, label: `owner：${v}` }))} />
              <Select defaultValue="主题：全部" style={{ width: 140 }} options={['主题：全部', '经营', '利润', '营销', '提成'].map((v) => ({ value: v, label: v }))} />
            </Space>
            <Table
              size="small"
              rowKey="metric"
              dataSource={filtered}
              pagination={false}
              onRow={(r) => ({ onClick: () => setSelectedMetric(r.metric) })}
              rowClassName={(r) => (r.metric === current.metric ? 'ant-table-row-selected' : '')}
              columns={[
                { title: '指标', dataIndex: 'metric', render: (v, r) => <Button type="link" size="small" style={{ padding: 0 }} onClick={() => setSelectedMetric(r.metric)}>{v}</Button> },
                { title: '口径版本', dataIndex: 'version' },
                { title: 'owner', dataIndex: 'owner' },
                { title: '维度', dataIndex: 'dims' },
                { title: '状态', dataIndex: 'status', render: (v) => <StatusTag value={v} /> },
                { title: '更新时间', dataIndex: 'updated' },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="指标详情" extra={<StatusTag value={current.status} />}>
            <Descriptions size="small" column={1} items={[
              { key: 'metric', label: '指标', children: current.metric },
              { key: 'definition', label: '定义', children: current.definition },
              { key: 'version', label: '版本', children: current.version },
              { key: 'owner', label: 'owner', children: current.owner },
              { key: 'dims', label: '维度', children: current.dims },
              { key: 'permission', label: '权限', children: '按站点' },
              { key: 'lineage', label: '血缘', children: current.lineage.join(' / ') },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" onClick={() => setLineageOpen(true)}>查看血缘</Button>
              <Button size="small" type="primary" onClick={publish}>发布版本</Button>
            </Space>
          </Card>
        </Col>
      </Row>

      <Drawer title={`指标血缘 · ${current.metric} ${current.version}`} open={lineageOpen} onClose={() => setLineageOpen(false)} width={400}>
        <Steps direction="vertical" size="small" current={current.lineage.length - 1} items={current.lineage.map((x) => ({ title: x, description: '源业务域只读引用 · 语义层加工' }))} />
        <Divider />
        <Descriptions size="small" column={1} items={[
          { key: 'def', label: '口径定义', children: current.definition },
          { key: 'owner', label: '口径 owner', children: current.owner },
          { key: 'version', label: '当前版本', children: current.version },
          { key: 'audit', label: '变更记录', children: '11-18 口径评审通过 · 11-10 初始化' },
        ]} />
        <Alert style={{ marginTop: 12 }} type="info" showIcon message="语义层只读，不拥有源业务数据；口径变更版本化并记录 owner 审批。" />
      </Drawer>

      <Modal title="新增指标" open={createOpen} onOk={create} onCancel={() => setCreateOpen(false)} okText="保存草稿" cancelText="取消" destroyOnHidden>
        <Form form={form} layout="vertical" initialValues={{ metric: '客单价', owner: '数据组', dims: '站点/期间', definition: '销售额 ÷ 订单数', lineage: '订单' }}>
          <Form.Item name="metric" label="指标名称" rules={[{ required: true, message: '请输入指标名称' }]}><Input /></Form.Item>
          <Row gutter={10}>
            <Col span={12}><Form.Item name="owner" label="owner" rules={[{ required: true, message: '请选择 owner' }]}><Select options={['数据组', '财务', '营销'].map((v) => ({ value: v, label: v }))} /></Form.Item></Col>
            <Col span={12}><Form.Item name="dims" label="维度" rules={[{ required: true, message: '请输入维度' }]}><Input /></Form.Item></Col>
          </Row>
          <Form.Item name="definition" label="口径定义" rules={[{ required: true, message: '请输入口径定义' }]}><Input.TextArea rows={2} /></Form.Item>
          <Form.Item name="lineage" label="血缘（逗号分隔）"><Input /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
}

export function IntelligencePage({ page }: { page: PageDef }) {
  switch (page.id) {
    case 'data-dashboard': return <DataDashboardPage page={page} />;
    case 'data-funnel': return <FunnelPage page={page} />;
    case 'data-semantic': return <SemanticQaPage page={page} />;
    case 'data-semantic-layer': return <SemanticLayerPage page={page} />;
    default: return <DataDashboardPage page={page} />;
  }
}
