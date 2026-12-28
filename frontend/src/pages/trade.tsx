import React, { useMemo, useState } from 'react';
import {
  Alert, Button, Card, Col, Descriptions, Divider, Drawer, Form, Input, InputNumber, List, Modal,
  Row, Select, Space, Statistic, Steps, Table, Tag, Timeline, message,
} from 'antd';
import { useNavigate } from 'react-router-dom';
import type { PageDef } from '../types';
import { PageHeader, StatusTag } from '../components';

function SummaryCards({ items }: { items: Array<[string, string | number, string?]> }) {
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

const ORDER_SEED = [
  { id: 'SO-8821', site: 'S01', customer: 'C-102', amount: '$59.98', status: '待发货', logistics: '未生成', risk: '低', items: 'Example A × 3', pay: '已支付', fulfillment: '待拣货' },
  { id: 'SO-8822', site: 'S01', customer: 'C-103', amount: '$24.00', status: '已发货', logistics: 'SF123…', risk: '低', items: 'Example B × 1', pay: '已支付', fulfillment: '已发货' },
  { id: 'SO-8823', site: 'S02', customer: 'C-104', amount: '$19.99', status: '异常', logistics: '—', risk: '高', items: 'Example C × 1', pay: '已支付', fulfillment: '待处理' },
  { id: 'SO-8824', site: 'S02', customer: 'C-105', amount: '$128.40', status: '待发货', logistics: '未生成', risk: '中', items: 'Example A × 2 · Example C × 4', pay: '已支付', fulfillment: '已拣货' },
  { id: 'SO-8825', site: 'S03', customer: 'C-106', amount: '$42.50', status: '已发货', logistics: 'YT998…', risk: '低', items: 'Example E × 1', pay: '已支付', fulfillment: '已发货' },
];

export function OrdersPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [orders, setOrders] = useState(ORDER_SEED);
  const [selectedId, setSelectedId] = useState('SO-8821');
  const [site, setSite] = useState('全部');
  const [status, setStatus] = useState('全部');
  const [risk, setRisk] = useState('全部');
  const [keyword, setKeyword] = useState('');
  const current = orders.find((o) => o.id === selectedId) || orders[0];
  const rows = useMemo(() => orders.filter((o) => (
    (site === '全部' || o.site === site)
    && (status === '全部' || o.status === status)
    && (risk === '全部' || o.risk === risk)
    && (!keyword || `${o.id} ${o.customer} ${o.items}`.toLowerCase().includes(keyword.toLowerCase()))
  )), [orders, site, status, risk, keyword]);

  const markAbnormal = (id: string) => {
    Modal.confirm({
      title: `标记订单 ${id} 为异常？`,
      content: '标记后进入人工处理队列，不会自动退款或取消订单，处理结果写入审计。',
      okText: '确认标记',
      cancelText: '取消',
      onOk: () => {
        setOrders((list) => list.map((o) => (o.id === id ? { ...o, status: '异常', risk: '高' } : o)));
        message.success('已标记异常（原型）');
      },
    });
  };

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={
          <Space wrap>
            <Button onClick={() => message.success('订单已同步（原型）：幂等处理，不重复写入')}>同步订单</Button>
            <Button onClick={() => message.info('已导出当前筛选（原型）')}>导出</Button>
          </Space>
        }
      />
      <SummaryCards items={[
        ['今日订单', orders.length, '全部站点'],
        ['待发货', orders.filter((o) => o.status === '待发货').length, '需生成运单'],
        ['异常', orders.filter((o) => o.status === '异常').length, '需人工处理'],
        ['已发货', orders.filter((o) => o.status === '已发货').length, '物流已回写'],
      ]} />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              <Select value={site} onChange={setSite} style={{ width: 120 }} options={['全部', 'S01', 'S02', 'S03'].map((v) => ({ value: v, label: `店铺：${v}` }))} />
              <Select value={status} onChange={setStatus} style={{ width: 130 }} options={['全部', '待发货', '已发货', '异常'].map((v) => ({ value: v, label: `状态：${v}` }))} />
              <Select value={risk} onChange={setRisk} style={{ width: 120 }} options={['全部', '低', '中', '高'].map((v) => ({ value: v, label: `风险：${v}` }))} />
              <Select defaultValue="近 30 天" style={{ width: 130 }} options={['近 7 天', '近 30 天', '全部'].map((v) => ({ value: v, label: `日期：${v}` }))} />
              <Input.Search placeholder="搜索订单号 / 客户 / 商品" allowClear style={{ width: 220 }} value={keyword} onChange={(e) => setKeyword(e.target.value)} />
            </Space>
            <Table
              size="small"
              rowKey="id"
              dataSource={rows}
              pagination={{ pageSize: 8, showSizeChanger: false }}
              onRow={(r) => ({ onClick: () => setSelectedId(r.id) })}
              rowClassName={(r) => (r.id === current.id ? 'ant-table-row-selected' : '')}
              columns={[
                { title: '订单号', dataIndex: 'id', render: (v, r) => <Button type="link" size="small" style={{ padding: 0 }} onClick={(e) => { e.stopPropagation(); setSelectedId(r.id); }}>{v}</Button> },
                { title: '店铺', dataIndex: 'site' },
                { title: '客户', dataIndex: 'customer' },
                { title: '金额', dataIndex: 'amount' },
                { title: '状态', dataIndex: 'status', render: (v) => <StatusTag value={v} /> },
                { title: '物流', dataIndex: 'logistics' },
                {
                  title: '操作', key: 'op', render: (_, r) => (
                    <Space>
                      {r.status === '异常'
                        ? <Button type="link" size="small" onClick={(e) => { e.stopPropagation(); message.info('已进入异常处理（原型）'); }}>处理</Button>
                        : <Button type="link" size="small" onClick={(e) => { e.stopPropagation(); setSelectedId(r.id); navigate('/trade-fulfillment'); }}>履约</Button>}
                      <Button type="link" size="small" onClick={(e) => { e.stopPropagation(); setSelectedId(r.id); }}>查看</Button>
                    </Space>
                  ),
                },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="订单详情" extra={<StatusTag value={current.status} />}>
            <Descriptions size="small" column={1} items={[
              { key: 'id', label: '订单号', children: current.id },
              { key: 'customer', label: '客户', children: <Space>{current.customer}<Button type="link" size="small" style={{ padding: 0 }} onClick={() => navigate('/service-customer360')}>客户 360</Button></Space> },
              { key: 'items', label: '商品明细', children: current.items },
              { key: 'pay', label: '支付', children: current.pay },
              { key: 'risk', label: '风险', children: <Tag color={current.risk === '高' ? 'red' : current.risk === '中' ? 'orange' : 'green'}>{current.risk}</Tag> },
              { key: 'logistics', label: '物流', children: current.logistics },
              { key: 'fulfillment', label: '履约', children: current.fulfillment },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button type="primary" size="small" onClick={() => navigate('/trade-fulfillment')}>履约</Button>
              <Button size="small" danger disabled={current.status === '异常'} onClick={() => markAbnormal(current.id)}>标记异常</Button>
            </Space>
            <Divider style={{ margin: '12px 0' }} />
            <div className="section-title">操作审计</div>
            <Timeline items={[
              { children: '11-18 10:20 · 订单同步 · 幂等写入' },
              { children: '11-18 10:21 · 支付确认' },
              { children: current.status === '已发货' ? '11-18 11:05 · 已发货 · 运单回写' : '待履约 / 待发货' },
            ]} />
          </Card>
        </Col>
      </Row>
    </div>
  );
}

type PurchaseRow = { id: string; supplier: string; sku: string; qty: number; amount: string; status: string; basis: string; eta: string };

const PURCHASE_SEED: PurchaseRow[] = [
  { id: 'PO-102', supplier: '供应商 A', sku: 'SKU-001', qty: 200, amount: '$3,200', status: '待审批', basis: '低于安全库存', eta: '11-25' },
  { id: 'PO-101', supplier: '供应商 B', sku: 'SKU-014', qty: 80, amount: '$1,120', status: '已审批', basis: '补货点触发', eta: '11-22' },
  { id: 'PO-100', supplier: '供应商 A', sku: 'SKU-009', qty: 150, amount: '$2,400', status: '已入库', basis: '常规备货', eta: '11-15' },
];

export function PurchasePage({ page }: { page: PageDef }) {
  const [rows, setRows] = useState(PURCHASE_SEED);
  const [selectedId, setSelectedId] = useState('PO-102');
  const [selectedKeys, setSelectedKeys] = useState<string[]>([]);
  const [status, setStatus] = useState('全部');
  const [supplier, setSupplier] = useState('全部');
  const [keyword, setKeyword] = useState('');
  const [createOpen, setCreateOpen] = useState(false);
  const [form] = Form.useForm();
  const current = rows.find((r) => r.id === selectedId) || rows[0];
  const filtered = rows.filter((r) => (
    (status === '全部' || r.status === status)
    && (supplier === '全部' || r.supplier === supplier)
    && (!keyword || `${r.id} ${r.sku} ${r.supplier}`.toLowerCase().includes(keyword.toLowerCase()))
  ));

  const updateStatus = (ids: string[], next: string, tip: string) => {
    setRows((list) => list.map((r) => (ids.includes(r.id) ? { ...r, status: next } : r)));
    setSelectedKeys([]);
    message.success(tip);
  };

  const createPurchase = () => {
    form.validateFields().then((v) => {
      const next: PurchaseRow = {
        id: `PO-${Math.max(...rows.map((r) => Number(r.id.replace('PO-', ''))), 100) + 1}`,
        supplier: v.supplier,
        sku: v.sku,
        qty: v.qty,
        amount: `$${Math.round(v.qty * v.price).toLocaleString()}`,
        status: '草稿',
        basis: v.basis || '人工新建',
        eta: '待确认',
      };
      setRows((list) => [next, ...list]);
      setSelectedId(next.id);
      setCreateOpen(false);
      form.resetFields();
      message.success('采购单已保存为草稿（原型）；下单需提交审批');
    }).catch(() => undefined);
  };

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={
          <Space wrap>
            <Button type="primary" onClick={() => setCreateOpen(true)}>新建采购</Button>
            <Button
              disabled={!selectedKeys.length}
              onClick={() => {
                Modal.confirm({
                  title: `批量审批 ${selectedKeys.length} 个采购单？`,
                  content: '采购下单属于资金动作，审批通过后才会对供应商下单；请在审批中心留痕。',
                  okText: '确认审批',
                  onOk: () => updateStatus(selectedKeys, '已审批', '已批量审批（原型）'),
                });
              }}
            >
              批量审批
            </Button>
          </Space>
        }
      />
      <Alert type="info" showIcon style={{ marginBottom: 10 }} message="单仓备货，不做多仓/海外仓；采购下单必须人工审批，审批通过后由平台域审批中心留痕。" />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              <Select value={status} onChange={setStatus} style={{ width: 130 }} options={['全部', '草稿', '待审批', '已审批', '已入库', '已取消'].map((v) => ({ value: v, label: `状态：${v}` }))} />
              <Select value={supplier} onChange={setSupplier} style={{ width: 130 }} options={['全部', '供应商 A', '供应商 B'].map((v) => ({ value: v, label: `供应商：${v}` }))} />
              <Select defaultValue="近 30 天" style={{ width: 130 }} options={['近 30 天', '全部'].map((v) => ({ value: v, label: `日期：${v}` }))} />
              <Input.Search placeholder="搜索采购单 / SKU" allowClear style={{ width: 200 }} value={keyword} onChange={(e) => setKeyword(e.target.value)} />
            </Space>
            <Table
              size="small"
              rowKey="id"
              dataSource={filtered}
              pagination={{ pageSize: 8, showSizeChanger: false }}
              rowSelection={{ selectedRowKeys: selectedKeys, onChange: (k) => setSelectedKeys(k as string[]) }}
              onRow={(r) => ({ onClick: () => setSelectedId(r.id) })}
              rowClassName={(r) => (r.id === current?.id ? 'ant-table-row-selected' : '')}
              columns={[
                { title: '采购单', dataIndex: 'id', render: (v, r) => <Button type="link" size="small" style={{ padding: 0 }} onClick={(e) => { e.stopPropagation(); setSelectedId(r.id); }}>{v}</Button> },
                { title: '供应商', dataIndex: 'supplier' },
                { title: 'SKU', dataIndex: 'sku' },
                { title: '数量', dataIndex: 'qty' },
                { title: '金额', dataIndex: 'amount' },
                { title: '状态', dataIndex: 'status', render: (v) => <StatusTag value={v} /> },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="采购详情" extra={<StatusTag value={current?.status} />}>
            <Descriptions size="small" column={1} items={[
              { key: 'id', label: '采购单', children: current?.id },
              { key: 'supplier', label: '供应商', children: current?.supplier },
              { key: 'sku', label: 'SKU / 数量', children: `${current?.sku} × ${current?.qty}` },
              { key: 'amount', label: '金额', children: current?.amount },
              { key: 'basis', label: '补货依据', children: current?.basis },
              { key: 'eta', label: '预计到货', children: current?.eta },
              { key: 'approval', label: '审批', children: current?.status === '待审批' ? '待平台审批（R3 资金动作）' : current?.status === '草稿' ? '未提交' : current?.status === '已取消' ? '已取消' : '已通过 / 无需审批' },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button type="primary" size="small" disabled={!current || !['草稿', '待审批'].includes(current.status)} onClick={() => current && updateStatus([current.id], '待审批', '已提交审批（原型）：R3 资金动作需人工审批')}>提交审批</Button>
              <Button size="small" danger disabled={!current || current.status === '已入库' || current.status === '已取消'} onClick={() => current && updateStatus([current.id], '已取消', '采购单已取消（原型）')}>取消</Button>
            </Space>
          </Card>
        </Col>
      </Row>
      <Modal title="新建采购" open={createOpen} onOk={createPurchase} onCancel={() => setCreateOpen(false)} okText="保存草稿" cancelText="取消" destroyOnHidden>
        <Form form={form} layout="vertical" initialValues={{ supplier: '供应商 A', sku: 'SKU-001', qty: 100, price: 16, basis: '低于安全库存' }}>
          <Form.Item name="supplier" label="供应商" rules={[{ required: true, message: '请选择供应商' }]}>
            <Select options={['供应商 A', '供应商 B'].map((v) => ({ value: v, label: v }))} />
          </Form.Item>
          <Form.Item name="sku" label="SKU" rules={[{ required: true, message: '请输入 SKU' }]}><Input /></Form.Item>
          <Row gutter={10}>
            <Col span={12}><Form.Item name="qty" label="数量" rules={[{ required: true, message: '请输入数量' }]}><InputNumber min={1} style={{ width: '100%' }} /></Form.Item></Col>
            <Col span={12}><Form.Item name="price" label="单价（USD）" rules={[{ required: true, message: '请输入单价' }]}><InputNumber min={0.01} step={0.5} style={{ width: '100%' }} /></Form.Item></Col>
          </Row>
          <Form.Item name="basis" label="补货依据"><Input /></Form.Item>
          <Alert type="warning" showIcon message="采购下单需提交审批；审批通过后才会向供应商下单。" />
        </Form>
      </Modal>
    </div>
  );
}

type InventoryRow = { sku: string; product: string; warehouse: string; available: number; reserved: number; safety: number; category: string; logs: Array<[string, string, number]> };

const INVENTORY_SEED: InventoryRow[] = [
  {
    sku: 'SKU-001', product: 'Example A', warehouse: '国内单仓', available: 320, reserved: 40, safety: 100, category: '家居',
    logs: [['11-18 10:20', '订单预留', -40], ['11-17 15:00', '采购入库 PO-100', 200], ['11-16 09:10', '库存调整', -20]],
  },
  {
    sku: 'SKU-014', product: 'Example B', warehouse: '国内单仓', available: 28, reserved: 20, safety: 80, category: '厨房',
    logs: [['11-18 09:30', '订单预留', -20], ['11-17 11:20', '采购审批中 PO-101', 0]],
  },
  {
    sku: 'SKU-009', product: 'Example C', warehouse: '国内单仓', available: 640, reserved: 0, safety: 120, category: '家居',
    logs: [['11-18 08:00', '采购入库 PO-100', 150], ['11-15 14:00', '盘点调整', 0]],
  },
];

function inventoryStatus(row: InventoryRow) {
  if (row.available < row.safety) return '缺货';
  if (row.available < row.safety * 1.2) return '关注';
  return '正常';
}

export function InventoryPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [rows, setRows] = useState(INVENTORY_SEED);
  const [selectedSku, setSelectedSku] = useState('SKU-001');
  const [category, setCategory] = useState('全部');
  const [warning, setWarning] = useState('全部');
  const [keyword, setKeyword] = useState('');
  const [adjustOpen, setAdjustOpen] = useState(false);
  const [adjustValue, setAdjustValue] = useState(0);
  const [logsOpen, setLogsOpen] = useState(false);
  const current = rows.find((r) => r.sku === selectedSku) || rows[0];
  const filtered = rows.filter((r) => (
    (category === '全部' || r.category === category)
    && (warning === '全部' || inventoryStatus(r) === warning)
    && (!keyword || `${r.sku} ${r.product}`.toLowerCase().includes(keyword.toLowerCase()))
  ));

  const applyAdjust = () => {
    if (!adjustValue) { message.warning('请输入非 0 调整数量'); return; }
    setRows((list) => list.map((r) => (r.sku === current.sku ? {
      ...r,
      available: Math.max(0, r.available + adjustValue),
      logs: [[new Date().toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }), adjustValue > 0 ? '人工调整（增加）' : '人工调整（减少）', adjustValue], ...r.logs],
    } : r)));
    setAdjustOpen(false);
    setAdjustValue(0);
    message.success('库存已调整并留痕（原型）；不允许负库存');
  };

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={
          <Space wrap>
            <Button type="primary" onClick={() => setAdjustOpen(true)}>库存调整</Button>
            <Button onClick={() => navigate('/trade-purchase')}>补货</Button>
            <Button onClick={() => message.info('已导出库存（原型）')}>导出</Button>
          </Space>
        }
      />
      <SummaryCards items={[
        ['SKU 数', rows.length, '国内单仓'],
        ['可用库存', rows.reduce((s, r) => s + r.available, 0), '总可用'],
        ['已预留', rows.reduce((s, r) => s + r.reserved, 0), '订单占用'],
        ['预警 SKU', rows.filter((r) => inventoryStatus(r) !== '正常').length, '需补货'],
      ]} />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              <Input.Search placeholder="搜索 SKU / 商品" allowClear style={{ width: 200 }} value={keyword} onChange={(e) => setKeyword(e.target.value)} />
              <Select value={category} onChange={setCategory} style={{ width: 120 }} options={['全部', '家居', '厨房'].map((v) => ({ value: v, label: `类目：${v}` }))} />
              <Select value={warning} onChange={setWarning} style={{ width: 130 }} options={['全部', '正常', '关注', '缺货'].map((v) => ({ value: v, label: `预警：${v}` }))} />
            </Space>
            <Table
              size="small"
              rowKey="sku"
              dataSource={filtered}
              pagination={{ pageSize: 8, showSizeChanger: false }}
              onRow={(r) => ({ onClick: () => setSelectedSku(r.sku) })}
              rowClassName={(r) => (r.sku === current.sku ? 'ant-table-row-selected' : '')}
              columns={[
                { title: 'SKU', dataIndex: 'sku', render: (v, r) => <Button type="link" size="small" style={{ padding: 0 }} onClick={(e) => { e.stopPropagation(); setSelectedSku(r.sku); }}>{v}</Button> },
                { title: '商品', dataIndex: 'product' },
                { title: '仓库', dataIndex: 'warehouse' },
                { title: '可用', dataIndex: 'available', render: (v) => <b style={{ color: v < 50 ? 'var(--danger)' : undefined }}>{v}</b> },
                { title: '预留', dataIndex: 'reserved' },
                { title: '安全库存', dataIndex: 'safety' },
                { title: '状态', key: 'status', render: (_, r) => <StatusTag value={inventoryStatus(r)} /> },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="库存详情" extra={<StatusTag value={inventoryStatus(current)} />}>
            <Descriptions size="small" column={1} items={[
              { key: 'sku', label: 'SKU', children: current.sku },
              { key: 'product', label: '商品', children: current.product },
              { key: 'warehouse', label: '仓库', children: current.warehouse },
              { key: 'available', label: '可用', children: current.available },
              { key: 'reserved', label: '预留', children: current.reserved },
              { key: 'safety', label: '安全库存', children: current.safety },
              { key: 'warning', label: '预警', children: inventoryStatus(current) === '正常' ? '无' : inventoryStatus(current) },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button type="primary" size="small" onClick={() => setAdjustOpen(true)}>调整库存</Button>
              <Button size="small" onClick={() => setLogsOpen(true)}>查看流水</Button>
              {inventoryStatus(current) !== '正常' ? <Button size="small" onClick={() => navigate('/trade-purchase')}>补货</Button> : null}
            </Space>
          </Card>
        </Col>
      </Row>

      <Modal title={`调整库存 · ${current.sku}`} open={adjustOpen} onOk={applyAdjust} onCancel={() => setAdjustOpen(false)} okText="确认调整" cancelText="取消">
        <Alert type="warning" showIcon message="库存调整必须人工确认并留痕；系统不允许负库存。" style={{ marginBottom: 10 }} />
        <div className="muted">当前可用：{current.available}（正数增加，负数减少）</div>
        <InputNumber value={adjustValue} onChange={(v) => setAdjustValue(Number(v) || 0)} style={{ width: '100%', marginTop: 6 }} placeholder="调整数量" />
        <div className="muted" style={{ marginTop: 8 }}>调整后可用：{Math.max(0, current.available + adjustValue)}</div>
      </Modal>

      <Drawer title={`出入库流水 · ${current.sku}`} open={logsOpen} onClose={() => setLogsOpen(false)} width={380}>
        <Table
          size="small"
          rowKey={(r) => `${r[0]}-${r[1]}-${r[2]}`}
          pagination={false}
          dataSource={current.logs}
          columns={[
            { title: '时间', dataIndex: 0 },
            { title: '类型', dataIndex: 1 },
            { title: '变化', dataIndex: 2, render: (v: number) => <span style={{ color: v > 0 ? 'var(--success)' : v < 0 ? 'var(--danger)' : undefined }}>{v > 0 ? `+${v}` : v}</span> },
          ]}
        />
      </Drawer>
    </div>
  );
}

type FulfillRow = { id: string; pick: string; pack: string; ship: string; tracking: string; carrier: string; status: string };

const FULFILL_SEED: FulfillRow[] = [
  { id: 'SO-8821', pick: '待拣货', pack: '—', ship: '—', tracking: '—', carrier: '待选择', status: '待处理' },
  { id: 'SO-8822', pick: '已完成', pack: '已完成', ship: '已发货', tracking: 'SF123…', carrier: '顺丰', status: '已发货' },
  { id: 'SO-8824', pick: '已拣货', pack: '待打包', ship: '—', tracking: '—', carrier: '待选择', status: '处理中' },
];

export function FulfillmentPage({ page }: { page: PageDef }) {
  const [rows, setRows] = useState(FULFILL_SEED);
  const [selectedId, setSelectedId] = useState('SO-8821');
  const [status, setStatus] = useState('全部');
  const current = rows.find((r) => r.id === selectedId) || rows[0];
  const filtered = rows.filter((r) => status === '全部' || r.status === status);
  const patch = (id: string, next: Partial<FulfillRow>, tip: string) => {
    setRows((list) => list.map((r) => (r.id === id ? { ...r, ...next } : r)));
    message.success(tip);
  };
  const pick = (id: string) => patch(id, { pick: '已拣货', pack: '待打包', status: '处理中' }, `订单 ${id} 已拣货（原型）`);
  const pack = (id: string) => patch(id, { pack: '已完成', carrier: '顺丰' }, `订单 ${id} 已打包（原型）`);
  const ship = (id: string) => patch(id, { ship: '已发货', tracking: `SF${Math.floor(100000 + Math.random() * 899999)}`, status: '已发货' }, `订单 ${id} 已发货并回写运单（原型）`);

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={<Space wrap><Button onClick={() => message.info('已打印面单（原型）')}>打印</Button><Button onClick={() => message.success('物流轨迹已回写（原型）')}>回写</Button></Space>}
      />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              <Select value={status} onChange={setStatus} style={{ width: 130 }} options={['全部', '待处理', '处理中', '已发货'].map((v) => ({ value: v, label: `状态：${v}` }))} />
              <Select defaultValue="承运商：全部" style={{ width: 150 }} options={['承运商：全部', '顺丰', '圆通', '云途'].map((v) => ({ value: v, label: v }))} />
              <Select defaultValue="日期：近 7 天" style={{ width: 150 }} options={['日期：近 7 天', '日期：近 30 天', '日期：全部'].map((v) => ({ value: v, label: v }))} />
            </Space>
            <Table
              size="small"
              rowKey="id"
              dataSource={filtered}
              pagination={{ pageSize: 8, showSizeChanger: false }}
              onRow={(r) => ({ onClick: () => setSelectedId(r.id) })}
              rowClassName={(r) => (r.id === current.id ? 'ant-table-row-selected' : '')}
              columns={[
                { title: '订单号', dataIndex: 'id', render: (v, r) => <Button type="link" size="small" style={{ padding: 0 }} onClick={(e) => { e.stopPropagation(); setSelectedId(r.id); }}>{v}</Button> },
                { title: '拣货', dataIndex: 'pick' },
                { title: '打包', dataIndex: 'pack' },
                { title: '发货', dataIndex: 'ship' },
                { title: '运单', dataIndex: 'tracking' },
                { title: '状态', dataIndex: 'status', render: (v) => <StatusTag value={v} /> },
                {
                  title: '操作', key: 'op', render: (_, r) => (
                    <Space>
                      {r.pick === '待拣货' ? <Button type="link" size="small" onClick={(e) => { e.stopPropagation(); pick(r.id); }}>拣货</Button> : null}
                      {r.pack === '待打包' ? <Button type="link" size="small" onClick={(e) => { e.stopPropagation(); pack(r.id); }}>打包</Button> : null}
                      {r.pick !== '待拣货' && r.ship !== '已发货' ? <Button type="link" size="small" onClick={(e) => { e.stopPropagation(); ship(r.id); }}>发货</Button> : null}
                    </Space>
                  ),
                },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="履约详情" extra={<StatusTag value={current.status} />}>
            <Steps direction="vertical" size="small" current={current.status === '已发货' ? 3 : current.pick === '已拣货' ? 1 : 0} items={[
              { title: '拣货', description: current.pick },
              { title: '打包', description: current.pack },
              { title: '发货', description: current.ship },
              { title: '运单回写', description: current.tracking },
            ]} />
            <Descriptions size="small" column={1} items={[
              { key: 'order', label: '订单', children: current.id },
              { key: 'package', label: '包裹', children: '1' },
              { key: 'carrier', label: '承运商', children: current.carrier },
              { key: 'tracking', label: '运单号', children: current.tracking },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" onClick={() => message.success('已生成运单（原型）')}>生成运单</Button>
              <Button size="small" type="primary" disabled={current.ship === '已发货' || current.pick === '待拣货'} onClick={() => ship(current.id)}>标记发货</Button>
            </Space>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

type AftersaleRow = { id: string; order: string; customer: string; type: string; amount: string; status: string; reason: string; evidence: string };

const AFTERSALE_SEED: AftersaleRow[] = [
  { id: 'AS-301', order: 'SO-8821', customer: 'C-102', type: '未收到货', amount: '$59.98', status: '待审批', reason: '物流超过 10 天未更新', evidence: '物流截图 1 张 · 客户确认' },
  { id: 'AS-300', order: 'SO-8790', customer: 'C-098', type: '质量问题', amount: '$24.00', status: '处理中', reason: '商品破损', evidence: '收货照片 2 张' },
  { id: 'AS-299', order: 'SO-8755', customer: 'C-081', type: '仅退款', amount: '$19.99', status: '已完成', reason: '拍错规格', evidence: '聊天记录' },
  { id: 'AS-298', order: 'SO-8740', customer: 'C-077', type: '退货退款', amount: '$42.50', status: '待审核', reason: '与描述不符', evidence: '对比照片 3 张' },
];

export function AftersalesPage({ page }: { page: PageDef }) {
  const [rows, setRows] = useState(AFTERSALE_SEED);
  const [selectedId, setSelectedId] = useState('AS-301');
  const [status, setStatus] = useState('全部');
  const [type, setType] = useState('全部');
  const current = rows.find((r) => r.id === selectedId) || rows[0];
  const filtered = rows.filter((r) => (status === '全部' || r.status === status) && (type === '全部' || r.type === type));
  const update = (id: string, next: string, tip: string) => {
    setRows((list) => list.map((r) => (r.id === id ? { ...r, status: next } : r)));
    message.success(tip);
  };
  const refund = (row: AftersaleRow) => {
    Modal.confirm({
      title: `确认退款 ${row.amount}？`,
      content: `售后单 ${row.id} · 订单 ${row.order}。退款/赔偿属于资金动作，必须人工审批且幂等执行，不可由 AI 自动完成。`,
      okText: '确认提交退款审批',
      okButtonProps: { danger: true },
      cancelText: '取消',
      onOk: () => update(row.id, '已完成', `退款 ${row.amount} 已完成并写入退款记录（原型）`),
    });
  };

  return (
    <div>
      <PageHeader page={{ ...page, actions: [] }} />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              <Select value={status} onChange={setStatus} style={{ width: 130 }} options={['全部', '待审核', '待审批', '处理中', '已完成', '已拒绝'].map((v) => ({ value: v, label: `状态：${v}` }))} />
              <Select value={type} onChange={setType} style={{ width: 130 }} options={['全部', '未收到货', '质量问题', '仅退款', '退货退款'].map((v) => ({ value: v, label: `类型：${v}` }))} />
              <Select defaultValue="日期：近 30 天" style={{ width: 150 }} options={['日期：近 30 天', '日期：近 7 天', '日期：全部'].map((v) => ({ value: v, label: v }))} />
            </Space>
            <Table
              size="small"
              rowKey="id"
              dataSource={filtered}
              pagination={{ pageSize: 8, showSizeChanger: false }}
              onRow={(r) => ({ onClick: () => setSelectedId(r.id) })}
              rowClassName={(r) => (r.id === current.id ? 'ant-table-row-selected' : '')}
              columns={[
                { title: '售后单', dataIndex: 'id', render: (v, r) => <Button type="link" size="small" style={{ padding: 0 }} onClick={(e) => { e.stopPropagation(); setSelectedId(r.id); }}>{v}</Button> },
                { title: '订单', dataIndex: 'order' },
                { title: '客户', dataIndex: 'customer' },
                { title: '类型', dataIndex: 'type' },
                { title: '金额', dataIndex: 'amount' },
                { title: '状态', dataIndex: 'status', render: (v) => <StatusTag value={v} /> },
                {
                  title: '操作', key: 'op', render: (_, r) => (
                    <Space>
                      {r.status === '待审核' ? <Button type="link" size="small" onClick={(e) => { e.stopPropagation(); update(r.id, '待审批', '已审核并提交审批（原型）'); }}>审核</Button> : null}
                      {r.status === '待审批' ? <Button type="link" size="small" onClick={(e) => { e.stopPropagation(); refund(r); }}>退款</Button> : null}
                    </Space>
                  ),
                },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="售后详情" extra={<StatusTag value={current.status} />}>
            <Descriptions size="small" column={1} items={[
              { key: 'id', label: '售后单', children: current.id },
              { key: 'order', label: '订单', children: current.order },
              { key: 'customer', label: '客户', children: current.customer },
              { key: 'type', label: '类型', children: current.type },
              { key: 'amount', label: '金额', children: current.amount },
              { key: 'reason', label: '原因', children: current.reason },
              { key: 'evidence', label: '证据', children: current.evidence },
              { key: 'approval', label: '审批', children: current.status === '待审批' ? '待财务 / 负责人审批' : current.status === '待审核' ? '待客服审核' : '—' },
              { key: 'refund', label: '退款', children: <Tag color="red">不可自动</Tag> },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" type="primary" disabled={current.status !== '待审批'} onClick={() => refund(current)}>提交审批</Button>
              <Button size="small" danger disabled={current.status === '已完成' || current.status === '已拒绝'} onClick={() => update(current.id, '已拒绝', '售后已拒绝（原型）')}>拒绝</Button>
            </Space>
            <Divider style={{ margin: '12px 0' }} />
            <Timeline items={[
              { children: '11-18 09:20 · 客户发起售后' },
              { children: current.status === '待审核' ? '待客服审核' : '11-18 09:40 · 客服审核通过' },
              { children: current.status === '已完成' ? '11-18 14:00 · 退款完成（幂等）' : '待审批 / 退款' },
            ]} />
          </Card>
        </Col>
      </Row>
    </div>
  );
}

export function TradePage({ page }: { page: PageDef }) {
  switch (page.id) {
    case 'trade-orders': return <OrdersPage page={page} />;
    case 'trade-purchase': return <PurchasePage page={page} />;
    case 'trade-inventory': return <InventoryPage page={page} />;
    case 'trade-fulfillment': return <FulfillmentPage page={page} />;
    case 'trade-aftersales': return <AftersalesPage page={page} />;
    default: return <OrdersPage page={page} />;
  }
}
