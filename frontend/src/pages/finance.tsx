import React, { useMemo, useState } from 'react';
import {
  Alert, Button, Card, Col, Descriptions, Divider, Drawer, Form, Input, InputNumber, List, Modal,
  Progress, Row, Select, Space, Statistic, Table, Tag, Timeline, message,
} from 'antd';
import { useNavigate } from 'react-router-dom';
import type { PageDef } from '../types';
import { PageHeader, StatusTag } from '../components';

function FinanceKpis({ items }: { items: Array<[string, string | number, string?]> }) {
  return (
    <Row gutter={10} style={{ marginBottom: 12 }}>
      {items.map(([label, value, hint]) => (
        <Col key={label} xs={12} md={6}>
          <Card size="small" className="kpi-card">
            <Statistic title={label} value={value} suffix={hint ? <span className="delta">{hint}</span> : undefined} />
          </Card>
        </Col>
      ))}
    </Row>
  );
}

function money(n: number) {
  return `$${n.toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
}

type AssignmentRow = { site: string; operator: string; period: string; status: string; updated: string; snapshot: boolean };

const ASSIGN_SEED: AssignmentRow[] = [
  { site: 'S01', operator: '张三', period: '2026-11', status: '生效', updated: '11-18', snapshot: true },
  { site: 'S02', operator: '李四', period: '2026-11', status: '生效', updated: '11-18', snapshot: true },
  { site: 'S03', operator: '王五', period: '2026-11', status: '待确认', updated: '11-18', snapshot: false },
];

export function SiteAssignmentPage({ page }: { page: PageDef }) {
  const [rows, setRows] = useState(ASSIGN_SEED);
  const [selectedSite, setSelectedSite] = useState('S01');
  const [assignOpen, setAssignOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [form] = Form.useForm();
  const current = rows.find((r) => r.site === selectedSite) || rows[0];

  const assign = () => {
    form.validateFields().then((v) => {
      setRows((list) => list.map((r) => (r.site === v.site ? { ...r, operator: v.operator, period: v.period, status: '生效', updated: '11-18', snapshot: false } : r)));
      setAssignOpen(false);
      message.success('已分配运营（原型）：期间变更写入快照与审计');
    }).catch(() => undefined);
  };
  const snapshot = (site: string) => {
    setRows((list) => list.map((r) => (r.site === site ? { ...r, snapshot: true, status: '生效', updated: '11-18' } : r)));
    message.success(`${site} 期间归属快照已生成（原型）`);
  };

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={<Space wrap><Button type="primary" onClick={() => setAssignOpen(true)}>分配运营</Button><Button onClick={() => current && snapshot(current.site)}>生成快照</Button></Space>}
      />
      <Alert type="info" showIcon style={{ marginBottom: 10 }} message="站点归属按期间快照锁定核算口径；变更只追加历史，不回写业务域。" />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              <Select defaultValue="期间：2026-11" style={{ width: 150 }} options={['期间：2026-11', '期间：2026-10'].map((v) => ({ value: v, label: v }))} />
              <Select defaultValue="运营：全部" style={{ width: 130 }} options={['运营：全部', '张三', '李四', '王五'].map((v) => ({ value: v, label: v }))} />
            </Space>
            <Table
              size="small"
              rowKey="site"
              dataSource={rows}
              pagination={false}
              onRow={(r) => ({ onClick: () => setSelectedSite(r.site) })}
              rowClassName={(r) => (r.site === current.site ? 'ant-table-row-selected' : '')}
              columns={[
                { title: '站点', dataIndex: 'site', render: (v, r) => <Button type="link" size="small" style={{ padding: 0 }} onClick={() => setSelectedSite(r.site)}>{v}</Button> },
                { title: '运营', dataIndex: 'operator' },
                { title: '期间', dataIndex: 'period' },
                { title: '状态', dataIndex: 'status', render: (v) => <StatusTag value={v} /> },
                { title: '快照', dataIndex: 'snapshot', render: (v) => (v ? <Tag color="green">已生成</Tag> : <Tag color="orange">未生成</Tag>) },
                { title: '更新时间', dataIndex: 'updated' },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="归属详情" extra={<StatusTag value={current.status} />}>
            <Descriptions size="small" column={1} items={[
              { key: 'site', label: '站点', children: current.site },
              { key: 'operator', label: '运营', children: current.operator },
              { key: 'period', label: '期间', children: current.period },
              { key: 'snapshot', label: '快照', children: current.snapshot ? '已生成' : '未生成' },
              { key: 'rule', label: '核算基准', children: 'USD · 期间快照' },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" onClick={() => setHistoryOpen(true)}>查看历史</Button>
              <Button size="small" type="primary" onClick={() => snapshot(current.site)}>生成快照</Button>
            </Space>
          </Card>
        </Col>
      </Row>

      <Modal title="分配运营" open={assignOpen} onOk={assign} onCancel={() => setAssignOpen(false)} okText="确认分配" cancelText="取消" destroyOnHidden>
        <Form form={form} layout="vertical" initialValues={{ site: 'S03', operator: '王五', period: '2026-11' }}>
          <Form.Item name="site" label="站点" rules={[{ required: true, message: '请选择站点' }]}>
            <Select options={['S01', 'S02', 'S03', 'S04'].map((v) => ({ value: v, label: v }))} />
          </Form.Item>
          <Form.Item name="operator" label="运营" rules={[{ required: true, message: '请选择运营' }]}>
            <Select options={['张三', '李四', '王五', '赵六'].map((v) => ({ value: v, label: v }))} />
          </Form.Item>
          <Form.Item name="period" label="生效期间" rules={[{ required: true, message: '请选择期间' }]}>
            <Select options={['2026-11', '2026-12'].map((v) => ({ value: v, label: v }))} />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer title={`归属变更历史 · ${current.site}`} open={historyOpen} onClose={() => setHistoryOpen(false)} width={380}>
        <Timeline items={[
          { children: '2026-11-18 · 当前运营 ' + current.operator + ' · 确认生效' },
          { children: '2026-11-01 · 期间快照生成' },
          { children: '2026-10-25 · 运营由 李四 变更为 ' + current.operator },
          { children: '2026-10-01 · 创建站点归属' },
        ]} />
      </Drawer>
    </div>
  );
}

type RechargeRow = { id: string; site: string; operator: string; amount: number; status: string; date: string; note: string };

const RECHARGE_SEED: RechargeRow[] = [
  { id: 'RC-201', site: 'S01', operator: '张三', amount: 2000, status: '待审批', date: '2026-11-18', note: 'Meta 广告账户补充' },
  { id: 'RC-200', site: 'S02', operator: '李四', amount: 1500, status: '已审批', date: '2026-11-17', note: 'TikTok 广告账户' },
  { id: 'RC-199', site: 'S01', operator: '张三', amount: 800, status: '已分摊', date: '2026-11-15', note: 'Google 广告账户' },
];

export function RechargePage({ page }: { page: PageDef }) {
  const [rows, setRows] = useState(RECHARGE_SEED);
  const [selectedId, setSelectedId] = useState('RC-201');
  const [status, setStatus] = useState('全部');
  const [createOpen, setCreateOpen] = useState(false);
  const [form] = Form.useForm();
  const current = rows.find((r) => r.id === selectedId) || rows[0];
  const filtered = rows.filter((r) => status === '全部' || r.status === status);
  const approve = (id: string) => {
    Modal.confirm({
      title: `审批通过充值单 ${id}？`,
      content: '充值/统一充值属于资金动作，必须人工审批；审批通过后才可由平台域统一充值并分摊。',
      okText: '通过',
      onOk: () => {
        setRows((list) => list.map((r) => (r.id === id ? { ...r, status: '已审批' } : r)));
        message.success('充值单已审批通过（原型）');
      },
    });
  };
  const allocate = (id: string) => {
    setRows((list) => list.map((r) => (r.id === id ? { ...r, status: '已分摊' } : r)));
    message.success('已按站点期间分摊（原型）');
  };
  const submit = (id: string) => {
    setRows((list) => list.map((r) => (r.id === id ? { ...r, status: '待审批' } : r)));
    message.success('已提交审批（原型）');
  };
  const create = () => {
    form.validateFields().then((v) => {
      const next: RechargeRow = {
        id: `RC-${Math.max(...rows.map((r) => Number(r.id.replace('RC-', ''))), 200) + 1}`,
        site: v.site,
        operator: v.operator,
        amount: v.amount,
        status: '草稿',
        date: '2026-11-18',
        note: v.note || '充值提报',
      };
      setRows((list) => [next, ...list]);
      setSelectedId(next.id);
      setCreateOpen(false);
      form.resetFields();
      message.success('充值提报已保存为草稿（原型）');
    }).catch(() => undefined);
  };

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={<Space wrap><Button type="primary" onClick={() => setCreateOpen(true)}>新建提报</Button><Button disabled={current.status !== '待审批' && current.status !== '草稿'} onClick={() => (current.status === '待审批' ? approve(current.id) : submit(current.id))}>审批</Button><Button disabled={current.status !== '已审批'} onClick={() => allocate(current.id)}>分摊</Button></Space>}
      />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              <Select value={status} onChange={setStatus} style={{ width: 130 }} options={['全部', '草稿', '待审批', '已审批', '已分摊'].map((v) => ({ value: v, label: `状态：${v}` }))} />
              <Select defaultValue="店铺：全部" style={{ width: 130 }} options={['店铺：全部', 'S01', 'S02'].map((v) => ({ value: v, label: v }))} />
              <Select defaultValue="日期：近 30 天" style={{ width: 150 }} options={['日期：近 30 天', '日期：近 7 天'].map((v) => ({ value: v, label: v }))} />
            </Space>
            <Table
              size="small"
              rowKey="id"
              dataSource={filtered}
              pagination={false}
              onRow={(r) => ({ onClick: () => setSelectedId(r.id) })}
              rowClassName={(r) => (r.id === current.id ? 'ant-table-row-selected' : '')}
              columns={[
                { title: '提报单', dataIndex: 'id', render: (v, r) => <Button type="link" size="small" style={{ padding: 0 }} onClick={() => setSelectedId(r.id)}>{v}</Button> },
                { title: '站点', dataIndex: 'site' },
                { title: '运营', dataIndex: 'operator' },
                { title: '金额', dataIndex: 'amount', render: (v) => money(v) },
                { title: '日期', dataIndex: 'date' },
                { title: '状态', dataIndex: 'status', render: (v) => <StatusTag value={v} /> },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="充值详情" extra={<StatusTag value={current.status} />}>
            <Descriptions size="small" column={1} items={[
              { key: 'id', label: '提报单', children: current.id },
              { key: 'site', label: '站点 / 运营', children: `${current.site} · ${current.operator}` },
              { key: 'amount', label: '金额', children: money(current.amount) },
              { key: 'note', label: '用途', children: current.note },
              { key: 'approval', label: '审批', children: current.status === '待审批' ? '待平台审批（R3 资金动作）' : current.status === '草稿' ? '未提交' : '已通过' },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" type="primary" disabled={current.status !== '草稿'} onClick={() => submit(current.id)}>提交审批</Button>
              <Button size="small" disabled={current.status !== '待审批'} onClick={() => approve(current.id)}>通过审批</Button>
              <Button size="small" disabled={current.status !== '已审批'} onClick={() => allocate(current.id)}>分摊</Button>
              <Button size="small" onClick={() => message.info('查看审批单（原型）')}>查看审批单</Button>
            </Space>
            <Divider style={{ margin: '12px 0' }} />
            <Timeline items={[
              { children: '11-18 09:00 · 提报创建' },
              { children: current.status === '草稿' ? '待提交审批' : '11-18 09:20 · 提交审批' },
              { children: current.status === '已审批' || current.status === '已分摊' ? '11-18 10:00 · 审批通过' : '待审批' },
              { children: current.status === '已分摊' ? '11-18 10:30 · 已分摊至站点' : '待分摊' },
            ]} />
          </Card>
        </Col>
      </Row>

      <Modal title="新建充值提报" open={createOpen} onOk={create} onCancel={() => setCreateOpen(false)} okText="保存草稿" cancelText="取消" destroyOnHidden>
        <Form form={form} layout="vertical" initialValues={{ site: 'S01', operator: '张三', amount: 1000, note: 'Meta 广告账户补充' }}>
          <Row gutter={10}>
            <Col span={12}><Form.Item name="site" label="站点" rules={[{ required: true, message: '请选择站点' }]}><Select options={['S01', 'S02', 'S03'].map((v) => ({ value: v, label: v }))} /></Form.Item></Col>
            <Col span={12}><Form.Item name="operator" label="运营" rules={[{ required: true, message: '请选择运营' }]}><Select options={['张三', '李四', '王五'].map((v) => ({ value: v, label: v }))} /></Form.Item></Col>
          </Row>
          <Form.Item name="amount" label="金额（USD）" rules={[{ required: true, message: '请输入金额' }]}><InputNumber min={1} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="note" label="用途"><Input /></Form.Item>
          <Alert type="warning" showIcon message="充值需提交人工审批，通过后由平台域统一充值并按站点期间分摊。" />
        </Form>
      </Modal>
    </div>
  );
}

type CostRow = { type: string; site: string; sku: string; amount: number; period: string; source: string };

const COST_SEED: CostRow[] = [
  { type: '商品成本', site: 'S01', sku: 'SKU-001', amount: 6.8, period: '2026-11', source: '商品库' },
  { type: '物流成本', site: 'S01', sku: 'SKU-001', amount: 2.1, period: '2026-11', source: '物流导入' },
  { type: '平台费', site: 'S01', sku: '—', amount: 3200, period: '2026-11', source: '平台账单' },
  { type: '退款', site: 'S01', sku: '—', amount: 120, period: '2026-11', source: '订单事件' },
  { type: '商品成本', site: 'S02', sku: 'SKU-014', amount: 8.4, period: '2026-11', source: '商品库' },
  { type: '物流成本', site: 'S02', sku: 'SKU-014', amount: 2.6, period: '2026-11', source: '物流导入' },
];

export function CostPage({ page }: { page: PageDef }) {
  const [rows, setRows] = useState(COST_SEED);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [type, setType] = useState('全部');
  const [site, setSite] = useState('全部');
  const [adjustOpen, setAdjustOpen] = useState(false);
  const [adjustValue, setAdjustValue] = useState(0);
  const current = rows[selectedIdx] || rows[0];
  const filtered = rows.filter((r) => (type === '全部' || r.type === type) && (site === '全部' || r.site === site));
  const total = rows.reduce((s, r) => s + r.amount, 0);
  const byType = useMemo(() => {
    const map: Record<string, number> = {};
    rows.forEach((r) => { map[r.type] = (map[r.type] || 0) + r.amount; });
    return Object.entries(map).sort((a, b) => b[1] - a[1]);
  }, [rows]);

  const applyAdjust = () => {
    if (!adjustValue) { message.warning('请输入调整后的金额'); return; }
    setRows((list) => list.map((r, i) => (i === selectedIdx ? { ...r, amount: adjustValue, source: `${r.source} · 手工调整` } : r)));
    setAdjustOpen(false);
    message.success('成本已调整（原型）：账务只追加，冲正使用反向记录');
  };

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={<Space wrap><Button onClick={() => { setRows((list) => [...list, { type: '其他成本', site: 'S01', sku: '—', amount: 88, period: '2026-11', source: '成本导入' }]); message.success('已导入成本（原型）'); }}>导入成本</Button><Button onClick={() => { setAdjustOpen(true); setAdjustValue(current.amount); }}>调整</Button><Button onClick={() => message.info('已导出成本（原型）')}>导出</Button></Space>}
      />
      <FinanceKpis items={[
        ['成本合计', money(total), '当前筛选外全量'],
        ['商品成本', money(byType.find(([t]) => t === '商品成本')?.[1] || 0), '按 SKU'],
        ['物流成本', money(byType.find(([t]) => t === '物流成本')?.[1] || 0), '物流导入'],
        ['平台 / 其他', money(total - (byType.find(([t]) => t === '商品成本')?.[1] || 0) - (byType.find(([t]) => t === '物流成本')?.[1] || 0)), '含平台费与退款'],
      ]} />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              <Select value={type} onChange={setType} style={{ width: 130 }} options={['全部', '商品成本', '物流成本', '平台费', '退款', '其他成本'].map((v) => ({ value: v, label: `类型：${v}` }))} />
              <Select value={site} onChange={setSite} style={{ width: 120 }} options={['全部', 'S01', 'S02'].map((v) => ({ value: v, label: `站点：${v}` }))} />
              <Select defaultValue="期间：2026-11" style={{ width: 150 }} options={['期间：2026-11', '期间：2026-10'].map((v) => ({ value: v, label: v }))} />
            </Space>
            <Table
              size="small"
              rowKey={(r) => `${r.type}-${r.site}-${r.sku}-${r.source}`}
              dataSource={filtered}
              pagination={{ pageSize: 8, showSizeChanger: false }}
              onRow={(_, i) => ({ onClick: () => setSelectedIdx(i ?? 0) })}
              rowClassName={(_, i) => (i === selectedIdx ? 'ant-table-row-selected' : '')}
              columns={[
                { title: '类型', dataIndex: 'type' },
                { title: '站点', dataIndex: 'site' },
                { title: 'SKU', dataIndex: 'sku' },
                { title: '金额', dataIndex: 'amount', render: (v) => money(v) },
                { title: '期间', dataIndex: 'period' },
                { title: '来源', dataIndex: 'source' },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="成本明细">
            <Descriptions size="small" column={1} items={[
              { key: 'type', label: '类型', children: current?.type },
              { key: 'site', label: '站点 / SKU', children: `${current?.site} · ${current?.sku}` },
              { key: 'amount', label: '金额', children: money(current?.amount || 0) },
              { key: 'period', label: '期间', children: current?.period },
              { key: 'source', label: '来源', children: current?.source },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" onClick={() => { setAdjustOpen(true); setAdjustValue(current?.amount || 0); }}>调整</Button>
              <Button size="small" onClick={() => message.info('查看来源（原型）：引用的业务域记录只读')}>查看来源</Button>
            </Space>
            <Divider style={{ margin: '12px 0' }} />
            <div className="section-title">成本构成</div>
            {byType.map(([t, v]) => (
              <div key={t} style={{ marginBottom: 8 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}><span>{t}</span><span className="muted">{money(v)}</span></div>
                <Progress percent={Math.round((v / Math.max(total, 1)) * 100)} size="small" showInfo={false} />
              </div>
            ))}
          </Card>
        </Col>
      </Row>

      <Modal title={`调整成本 · ${current?.type} / ${current?.sku}`} open={adjustOpen} onOk={applyAdjust} onCancel={() => setAdjustOpen(false)} okText="确认调整" cancelText="取消">
        <Alert type="warning" showIcon message="账务只追加、冲正用反向记录；调整写入审计，不覆盖原始来源。" style={{ marginBottom: 10 }} />
        <div className="muted">原金额：{money(current?.amount || 0)}</div>
        <InputNumber value={adjustValue} onChange={(v) => setAdjustValue(Number(v) || 0)} min={0} style={{ width: '100%', marginTop: 6 }} />
      </Modal>
    </div>
  );
}

const PROFIT_ROWS = [
  { site: 'S01', sales: 120000, ad: 41000, cost: 52000, refund: 1200, net: 25800 },
  { site: 'S02', sales: 98000, ad: 33000, cost: 44000, refund: 800, net: 20200 },
  { site: 'S03', sales: 82000, ad: 28000, cost: 36000, refund: 500, net: 17500 },
];

export function ProfitPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [site, setSite] = useState('全部');
  const [drillSite, setDrillSite] = useState<string | null>(null);
  const rows = PROFIT_ROWS.filter((r) => site === '全部' || r.site === site);
  const totals = rows.reduce((acc, r) => ({
    sales: acc.sales + r.sales, ad: acc.ad + r.ad, cost: acc.cost + r.cost, refund: acc.refund + r.refund, net: acc.net + r.net,
  }), { sales: 0, ad: 0, cost: 0, refund: 0, net: 0 });
  const drill = PROFIT_ROWS.find((r) => r.site === drillSite);

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={<Space wrap><Button onClick={() => message.info('已导出利润报表（原型）')}>导出</Button><Button type="primary" onClick={() => { if (rows.length) setDrillSite(rows[0].site); }}>下钻</Button></Space>}
      />
      <Card className="soft-card" style={{ marginBottom: 12 }}>
        <Space wrap>
          <Select defaultValue="期间：2026-11" style={{ width: 150 }} options={['期间：2026-11', '期间：2026-10'].map((v) => ({ value: v, label: v }))} />
          <Select value={site} onChange={setSite} style={{ width: 120 }} options={['全部', 'S01', 'S02', 'S03'].map((v) => ({ value: v, label: `站点：${v}` }))} />
          <Tag color="blue">口径版本 v1.2 · USD</Tag>
          <span className="muted">净利润 = 销售额 - 广告费 - 成本 - 物流 - 退款</span>
        </Space>
      </Card>
      <FinanceKpis items={[
        ['销售额', money(totals.sales), site === '全部' ? '全部站点' : site],
        ['广告费', money(totals.ad), `${Math.round((totals.ad / Math.max(totals.sales, 1)) * 100)}% 占销售额`],
        ['成本', money(totals.cost), `${Math.round((totals.cost / Math.max(totals.sales, 1)) * 100)}% 占销售额`],
        ['净利润', money(totals.net), `${Math.round((totals.net / Math.max(totals.sales, 1)) * 100)}% 净利率`],
      ]} />
      <Row gutter={12}>
        <Col xs={24} lg={16}>
          <Card className="soft-card" title="站点利润明细">
            <Table
              size="small"
              rowKey="site"
              dataSource={rows}
              pagination={false}
              onRow={(r) => ({ onClick: () => setDrillSite(r.site) })}
              columns={[
                { title: '站点', dataIndex: 'site', render: (v) => <Button type="link" size="small" style={{ padding: 0 }} onClick={() => setDrillSite(v)}>{v}</Button> },
                { title: '销售额', dataIndex: 'sales', render: (v) => money(v) },
                { title: '广告费', dataIndex: 'ad', render: (v) => money(v) },
                { title: '成本', dataIndex: 'cost', render: (v) => money(v) },
                { title: '退款', dataIndex: 'refund', render: (v) => money(v) },
                { title: '净利润', dataIndex: 'net', render: (v) => <b style={{ color: v < 0 ? 'var(--danger)' : 'var(--success)' }}>{money(v)}</b> },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={8}>
          <Card className="soft-card" title="利润口径与检查" extra={<Tag color="blue">Finance Agent</Tag>}>
            <Descriptions size="small" column={1} items={[
              { key: 'v', label: '口径版本', children: 'v1.2（财务定义）' },
              { key: 'base', label: '记账基准', children: 'USD' },
              { key: 'formula', label: '净利润公式', children: '销售额 - 广告费 - 成本 - 物流 - 退款' },
              { key: 'reconcile', label: '对账差异', children: <Space>2 条<Button type="link" size="small" style={{ padding: 0 }} onClick={() => navigate('/finance-reconcile')}>处理</Button></Space> },
            ]} />
            <Alert style={{ marginTop: 10 }} type="info" showIcon message="AI 只读分析，不直接改动财务数据；口径由 Finance 定义并版本化。" />
          </Card>
        </Col>
      </Row>

      <Drawer title={`利润下钻 · ${drill?.site || ''}`} open={!!drillSite} onClose={() => setDrillSite(null)} width={420}>
        {drill ? (
          <>
            <Descriptions size="small" column={1} items={[
              { key: 'sales', label: '销售额', children: money(drill.sales) },
              { key: 'ad', label: '广告费', children: money(drill.ad) },
              { key: 'cost', label: '成本', children: money(drill.cost) },
              { key: 'refund', label: '退款', children: money(drill.refund) },
              { key: 'net', label: '净利润', children: <b>{money(drill.net)}</b> },
              { key: 'rate', label: '净利率', children: `${((drill.net / drill.sales) * 100).toFixed(1)}%` },
            ]} />
            <div className="section-title" style={{ marginTop: 14 }}>成本结构</div>
            {[['广告费', drill.ad], ['成本', drill.cost], ['退款', drill.refund], ['净利润', drill.net]].map(([k, v]) => (
              <div key={k as string} style={{ marginBottom: 8 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}><span>{k}</span><span className="muted">{(((v as number) / drill.sales) * 100).toFixed(1)}%</span></div>
                <Progress percent={Math.round(((v as number) / drill.sales) * 100)} size="small" showInfo={false} />
              </div>
            ))}
            <Button size="small" style={{ marginTop: 10 }} onClick={() => { navigate('/data-dashboard'); setDrillSite(null); }}>去经营看板</Button>
          </>
        ) : null}
      </Drawer>
    </div>
  );
}

const COMMISSION_SEED = [
  { operator: '张三', site: 'S01', net: 25800, commission: 2064, period: '2026-11', status: '待确认' },
  { operator: '李四', site: 'S02', net: 20200, commission: 1616, period: '2026-11', status: '待确认' },
  { operator: '王五', site: 'S03', net: 17500, commission: 1400, period: '2026-11', status: '已通过' },
];

export function CommissionPage({ page }: { page: PageDef }) {
  const [rows, setRows] = useState(COMMISSION_SEED);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [caliberOpen, setCaliberOpen] = useState(false);
  const current = rows[selectedIdx] || rows[0];
  const total = rows.reduce((s, r) => s + r.commission, 0);

  const recalc = () => {
    setRows((list) => list.map((r) => ({ ...r, commission: Math.round(r.net * 0.08 * 100) / 100, status: '待确认' })));
    message.success('已按 净利润 × 8% 重算（原型）；月结需提交审批');
  };
  const submit = () => {
    Modal.confirm({
      title: '提交提成结算审批？',
      content: `期间 2026-11 · 合计 ${money(total)} · 口径版本 v1.2。提成 = 净利润 × 8%，审批通过后月结。`,
      okText: '提交审批',
      onOk: () => {
        setRows((list) => list.map((r) => ({ ...r, status: '待审批' })));
        message.success('已提交提成结算审批（原型）');
      },
    });
  };

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={<Space wrap><Button onClick={recalc}>计算提成</Button><Button type="primary" onClick={submit}>提交审批</Button></Space>}
      />
      <Alert type="info" showIcon style={{ marginBottom: 10 }} message="提成 = 净利润 × 8%，按月结算；口径版本 v1.2，结算前需核对对账差异。" />
      <FinanceKpis items={[
        ['运营数', rows.length, '2026-11'],
        ['净利润合计', money(rows.reduce((s, r) => s + r.net, 0)), '口径 v1.2'],
        ['提成合计（8%）', money(total), '月结'],
        ['对账差异', 2, '条',],
      ]} />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              <Select defaultValue="期间：2026-11" style={{ width: 150 }} options={['期间：2026-11', '期间：2026-10'].map((v) => ({ value: v, label: v }))} />
              <Select defaultValue="运营：全部" style={{ width: 130 }} options={['运营：全部', '张三', '李四', '王五'].map((v) => ({ value: v, label: v }))} />
            </Space>
            <Table
              size="small"
              rowKey="operator"
              dataSource={rows}
              pagination={false}
              onRow={(_, i) => ({ onClick: () => setSelectedIdx(i ?? 0) })}
              rowClassName={(_, i) => (i === selectedIdx ? 'ant-table-row-selected' : '')}
              columns={[
                { title: '运营', dataIndex: 'operator' },
                { title: '站点', dataIndex: 'site' },
                { title: '净利润', dataIndex: 'net', render: (v) => money(v) },
                { title: '提成 8%', dataIndex: 'commission', render: (v) => <b>{money(v)}</b> },
                { title: '期间', dataIndex: 'period' },
                { title: '状态', dataIndex: 'status', render: (v) => <StatusTag value={v} /> },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="结算详情" extra={<StatusTag value={current.status} />}>
            <Descriptions size="small" column={1} items={[
              { key: 'op', label: '运营', children: `${current.operator} · ${current.site}` },
              { key: 'net', label: '净利润', children: money(current.net) },
              { key: 'commission', label: '提成（8%）', children: money(current.commission) },
              { key: 'version', label: '口径版本', children: 'v1.2' },
              { key: 'period', label: '期间', children: current.period },
              { key: 'diff', label: '对账差异', children: '2 条' },
              { key: 'approval', label: '审批', children: '小组负责人' },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" onClick={() => setCaliberOpen(true)}>查看口径</Button>
              <Button size="small" type="primary" onClick={submit}>提交审批</Button>
            </Space>
          </Card>
        </Col>
      </Row>

      <Drawer title="提成口径 v1.2" open={caliberOpen} onClose={() => setCaliberOpen(false)} width={380}>
        <Descriptions size="small" column={1} items={[
          { key: 'base', label: '计算基数', children: '站点期间净利润（USD）' },
          { key: 'rate', label: '提成比例', children: '8%' },
          { key: 'formula', label: '公式', children: '提成 = 净利润 × 8%' },
          { key: 'period', label: '结算周期', children: '月结' },
          { key: 'owner', label: '口径 owner', children: '财务' },
          { key: 'version', label: '生效版本', children: 'v1.2 · 2026-11-18' },
        ]} />
        <Alert style={{ marginTop: 12 }} type="info" showIcon message="口径由财务定义并版本化；重算留痕，审批通过后生效。" />
      </Drawer>
    </div>
  );
}

type ReconcileRow = { id: string; report: string; diff: number; status: string; updated: string; detail: string; impact: string };

const RECONCILE_SEED: ReconcileRow[] = [
  { id: 'REC-01', report: '2026-11 利润', diff: 2, status: '待处理', updated: '11-18', detail: '退款跨期 2 条', impact: '净利润 -$120' },
  { id: 'REC-02', report: '2026-11 提成', diff: 0, status: '已完成', updated: '11-18', detail: '无差异', impact: '—' },
  { id: 'REC-03', report: '2026-10 成本', diff: 5, status: '已完成', updated: '11-01', detail: '成本导入重复 5 条', impact: '成本 -$340' },
];

export function ReconcilePage({ page }: { page: PageDef }) {
  const [rows, setRows] = useState(RECONCILE_SEED);
  const [selectedId, setSelectedId] = useState('REC-01');
  const [status, setStatus] = useState('全部');
  const current = rows.find((r) => r.id === selectedId) || rows[0];
  const filtered = rows.filter((r) => status === '全部' || r.status === status);

  const start = () => {
    const next: ReconcileRow = {
      id: `REC-0${rows.length + 1}`,
      report: '2026-11 利润 / 提成 / 成本',
      diff: 2,
      status: '待处理',
      updated: '11-18',
      detail: '退款跨期 2 条（与 REC-01 关联）',
      impact: '净利润 -$120',
    };
    setRows((list) => [next, ...list]);
    setSelectedId(next.id);
    message.success('对账批次已生成（原型）：差异进入人工处理');
  };
  const resolve = (id: string) => {
    setRows((list) => list.map((r) => (r.id === id ? { ...r, status: '已完成', updated: '11-18' } : r)));
    message.success('已标记差异处理完成（原型）');
  };

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={<Space wrap><Button type="primary" onClick={start}>开始对账</Button><Button onClick={() => message.info('已导出差异（原型）')}>导出差异</Button></Space>}
      />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              <Select value={status} onChange={setStatus} style={{ width: 130 }} options={['全部', '待处理', '已完成'].map((v) => ({ value: v, label: `状态：${v}` }))} />
              <Select defaultValue="期间：2026-11" style={{ width: 150 }} options={['期间：2026-11', '期间：2026-10'].map((v) => ({ value: v, label: v }))} />
              <Select defaultValue="类型：全部" style={{ width: 130 }} options={['类型：全部', '利润', '提成', '成本'].map((v) => ({ value: v, label: v }))} />
            </Space>
            <Table
              size="small"
              rowKey="id"
              dataSource={filtered}
              pagination={false}
              onRow={(r) => ({ onClick: () => setSelectedId(r.id) })}
              rowClassName={(r) => (r.id === current.id ? 'ant-table-row-selected' : '')}
              columns={[
                { title: '批次', dataIndex: 'id', render: (v, r) => <Button type="link" size="small" style={{ padding: 0 }} onClick={() => setSelectedId(r.id)}>{v}</Button> },
                { title: '报表', dataIndex: 'report' },
                { title: '差异', dataIndex: 'diff', render: (v) => (v > 0 ? <Tag color="orange">{v} 条</Tag> : <Tag color="green">0</Tag>) },
                { title: '状态', dataIndex: 'status', render: (v) => <StatusTag value={v} /> },
                { title: '更新时间', dataIndex: 'updated' },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="差异明细" extra={<StatusTag value={current.status} />}>
            <Descriptions size="small" column={1} items={[
              { key: 'id', label: '批次', children: current.id },
              { key: 'report', label: '报表', children: current.report },
              { key: 'diff', label: '差异', children: current.detail },
              { key: 'impact', label: '影响', children: current.impact },
              { key: 'handler', label: '处理', children: current.status === '待处理' ? '待财务确认' : '已处理' },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" type="primary" disabled={current.status === '已完成'} onClick={() => resolve(current.id)}>标记已处理</Button>
              <Button size="small" onClick={() => message.info('已导出当前批次差异（原型）')}>导出</Button>
            </Space>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

export function FinancePage({ page }: { page: PageDef }) {
  switch (page.id) {
    case 'finance-assignment': return <SiteAssignmentPage page={page} />;
    case 'finance-recharge': return <RechargePage page={page} />;
    case 'finance-cost': return <CostPage page={page} />;
    case 'finance-profit': return <ProfitPage page={page} />;
    case 'finance-commission': return <CommissionPage page={page} />;
    case 'finance-reconcile': return <ReconcilePage page={page} />;
    default: return <ProfitPage page={page} />;
  }
}
