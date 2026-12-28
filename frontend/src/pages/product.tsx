import React, { useMemo, useState } from 'react';
import {
  Alert, Button, Card, Checkbox, Col, Descriptions, Divider, Input, InputNumber, List, Progress,
  Radio, Row, Select, Space, Steps, Table, Tag, Timeline, Upload, message,
} from 'antd';
import { PlusOutlined, ReloadOutlined, UploadOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import type { PageDef } from '../types';
import { PageHeader, StatusTag } from '../components';

export function SelectionCrawlPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [source, setSource] = useState('Meta 广告库');
  const [selected, setSelected] = useState<string[]>(['C-1005', 'C-1001']);
  const rows = [
    { id: 'C-1005', name: 'New Arrival E', price: '$29.99', confidence: '94%', dedupe: '新商品', decision: '可入库' },
    { id: 'C-1001', name: 'New Arrival A', price: '$21.50', confidence: '91%', dedupe: '新商品', decision: '可入库' },
    { id: 'C-1002', name: 'New Arrival B', price: '$24.00', confidence: '62%', dedupe: '新商品', decision: '待确认' },
    { id: 'C-1004', name: 'New Arrival D', price: '$18.00', confidence: '95%', dedupe: '重复', decision: '跳过' },
  ];
  const sources = ['Meta 广告库', '卖家精灵', '单链接', '竞品列表页'];
  return (
    <div>
      <PageHeader page={page} />
      <Row gutter={12}>
        <Col xs={24} lg={15}>
          <Card className="soft-card" title={`${source} · 采集条件`} extra={<Tag color="blue">当前任务：待确认入库</Tag>}>
            <Space wrap style={{ marginBottom: 12 }}>
              <Radio.Group value={source} onChange={(e) => setSource(e.target.value)} options={sources.map((x) => ({ label: x, value: x }))} optionType="button" />
            </Space>
            {source === 'Meta 广告库' ? (
              <Row gutter={10}>
                <Col span={12}><div className="muted">关键词</div><Input defaultValue="protein powder" /></Col>
                <Col span={6}><div className="muted">国家</div><Select defaultValue="US" style={{ width: '100%' }} options={['US', 'UK', 'CA', 'AU'].map((x) => ({ value: x, label: x }))} /></Col>
                <Col span={6}><div className="muted">在投天数</div><Select defaultValue="≥14 天" style={{ width: '100%' }} options={['≥7 天', '≥14 天', '≥30 天'].map((x) => ({ value: x, label: x }))} /></Col>
              </Row>
            ) : source === '卖家精灵' ? (
              <Row gutter={10}>
                <Col span={12}><div className="muted">关键词 / 类目</div><Input defaultValue="kitchen organizer" /></Col>
                <Col span={6}><div className="muted">月销量</div><Input defaultValue="≥ 300" /></Col>
                <Col span={6}><div className="muted">BSR</div><Input defaultValue="≤ 5000" /></Col>
              </Row>
            ) : (
              <Row gutter={10}>
                <Col span={24}><div className="muted">{source === '单链接' ? '商品链接（可批量）' : '竞品列表页 URL（可批量）'}</div><Input.TextArea rows={2} defaultValue="https://example.com/product/1" /></Col>
              </Row>
            )}
            <Divider />
            <Row gutter={10}>
              <Col span={6}><div className="muted">抓取数量上限</div><InputNumber defaultValue={50} min={1} style={{ width: '100%' }} /></Col>
              <Col span={8}><div className="muted">去重范围</div><Select defaultValue="候选库 + 本次" style={{ width: '100%' }} options={['候选库 + 本次', '仅本次'].map((x) => ({ value: x, label: x }))} /></Col>
              <Col span={10}><div className="muted">低置信度阈值</div><InputNumber defaultValue={0.8} min={0} max={1} step={0.05} style={{ width: '100%' }} /></Col>
            </Row>
            <Space wrap style={{ marginTop: 14 }}>
              <Button type="primary" onClick={() => message.success('已抓取并生成预览（原型）；先预览，不污染候选库')}>开始抓取并预览</Button>
              <Button onClick={() => message.success('模板已保存（原型）')}>保存模板</Button>
              <Button icon={<UploadOutlined />} onClick={() => message.info('批量导入链接（原型）')}>批量导入链接</Button>
            </Space>
          </Card>
          <Card className="soft-card" title={`最近一次任务 · 预览结果（已选 ${selected.length}）`} style={{ marginTop: 12 }}>
            <Alert type="info" showIcon message="先预览再入库；抓取结果只写入候选库，不直达公司商品。" style={{ marginBottom: 10 }} />
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={rows}
              rowSelection={{ selectedRowKeys: selected, onChange: (keys) => setSelected(keys as string[]) }}
              columns={[
                { title: '商品', dataIndex: 'name', key: 'name', render: (v, r) => <Space><span className="candidate-thumb">{r.id.slice(-2)}</span>{v}</Space> },
                { title: '价格', dataIndex: 'price', key: 'price' },
                { title: '置信度', dataIndex: 'confidence', key: 'confidence' },
                { title: '去重', dataIndex: 'dedupe', key: 'dedupe', render: (v) => v === '重复' ? <Tag color="default">重复</Tag> : <Tag color="green">新商品</Tag> },
                { title: '判定', dataIndex: 'decision', key: 'decision', render: (v) => <Tag color={v === '可入库' ? 'green' : 'orange'}>{v}</Tag> },
              ]}
            />
            <Space style={{ marginTop: 12 }}>
              <Button type="primary" disabled={!selected.length} onClick={() => { message.success(`已确认入库 ${selected.length} 条候选（原型）`); navigate('/product-candidates'); }}>确认入库 {selected.length} 条</Button>
              <Button onClick={() => setSelected([])}>放弃结果</Button>
            </Space>
          </Card>
        </Col>
        <Col xs={24} lg={9}>
          <Card className="soft-card" title="任务进度">
            <Steps direction="vertical" size="small" current={3} items={[
              { title: '抓取', description: '已抓取 50/50' },
              { title: 'AI 解析', description: '解析成功 47 · 低置信 3' },
              { title: '去重', description: '重复跳过 3' },
              { title: '预览确认', description: '待人工确认入库' },
            ]} />
            <Progress percent={100} size="small" style={{ marginTop: 8 }} />
          </Card>
          <Card className="soft-card" title="最近任务" style={{ marginTop: 12 }}>
            <List size="small" dataSource={[
              ['Meta · protein powder', '待确认入库'],
              ['卖家精灵 · kitchen organizer', '已完成'],
              ['单链接 · example-a', '已完成'],
              ['竞品列表 · best-sellers', '运行中'],
            ]} renderItem={(x) => <List.Item><Space><span>{x[0]}</span><StatusTag value={x[1]} /></Space></List.Item>} />
          </Card>
          <Card className="soft-card" title="配额与提示" style={{ marginTop: 12 }}>
            <div className="muted">Meta MCP 可用 · 卖家精灵按次计费 · 原始响应保存在对象存储可重放；空结果不会误判为“无广告”。</div>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

const CANDIDATE_ROWS = [
  { id: 'C-1005', name: 'Example E', source: 'Meta', price: '$29.99', confidence: 94, status: '待处理', category: '家居', dedupe: '新商品' },
  { id: 'C-1008', name: 'Example H', source: 'Meta', price: '$9.99', confidence: 92, status: '待处理', category: '家居', dedupe: '新商品' },
  { id: 'C-1001', name: 'Example A', source: 'Meta', price: '$19.99', confidence: 91, status: '待处理', category: '家居', dedupe: '新商品' },
  { id: 'C-1003', name: 'Example C', source: '单链接', price: '$12.50', confidence: 88, status: '待处理', category: '厨房', dedupe: '新商品' },
  { id: 'C-1002', name: 'Example B', source: '卖家精灵', price: '$24.00', confidence: 62, status: '待确认', category: '厨房', dedupe: '新商品' },
  { id: 'C-1009', name: 'Example D', source: 'Meta', price: '$18.00', confidence: 95, status: '重复', category: '家居', dedupe: '重复' },
];

export function SelectionCandidatesPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('全部');
  const [selectedId, setSelectedId] = useState('C-1005');
  const [selectedKeys, setSelectedKeys] = useState<string[]>([]);
  const tabs = ['全部', '待处理', '待确认', '已转尽调', '重复'];
  const rows = useMemo(() => CANDIDATE_ROWS.filter((r) => activeTab === '全部' ? true : activeTab === '待处理' ? r.status === '待处理' : activeTab === '待确认' ? r.status === '待确认' : activeTab === '重复' ? r.status === '重复' : false), [activeTab]);
  const current = CANDIDATE_ROWS.find((r) => r.id === selectedId) || CANDIDATE_ROWS[0];
  return (
    <div>
      <PageHeader page={page} />
      <Row gutter={12}>
        <Col xs={24} lg={18}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              {tabs.map((t) => <Button key={t} type={activeTab === t ? 'primary' : 'default'} size="small" onClick={() => setActiveTab(t)}>{t} {t === '全部' ? CANDIDATE_ROWS.length : ''}</Button>)}
            </Space>
            <Space wrap style={{ marginBottom: 10 }}>
              <Input placeholder="搜索标题 / ID / 类目" style={{ width: 200 }} />
              <Select defaultValue="来源：全部" style={{ width: 130 }} options={['来源：全部', 'Meta', '卖家精灵', '单链接'].map((x) => ({ value: x, label: x }))} />
              <Select defaultValue="置信度：全部" style={{ width: 140 }} options={['置信度：全部', '≥90%', '80–89%', '<80%'].map((x) => ({ value: x, label: x }))} />
            </Space>
            <Table
              size="small"
              rowKey="id"
              dataSource={rows}
              pagination={{ pageSize: 8 }}
              rowSelection={{ selectedRowKeys: selectedKeys, onChange: (k) => setSelectedKeys(k as string[]) }}
              onRow={(r) => ({ onClick: () => setSelectedId(r.id) })}
              columns={[
                { title: '商品', key: 'name', render: (_: any, r: any) => <Space><span className="candidate-thumb">{r.id.slice(-2)}</span><span><b>{r.name}</b><div className="muted">{r.id} · {r.category}</div></span></Space> },
                { title: '来源', dataIndex: 'source', key: 'source' },
                { title: '价格', dataIndex: 'price', key: 'price' },
                { title: '置信度', dataIndex: 'confidence', key: 'confidence', render: (v) => <Tag color={v >= 85 ? 'green' : v >= 70 ? 'orange' : 'red'}>{v}%</Tag> },
                { title: '状态', dataIndex: 'status', key: 'status', render: (v) => <StatusTag value={v} /> },
                { title: '操作', key: 'op', render: (_: any, r: any) => <Space><Button type="link" size="small" onClick={(e) => { e.stopPropagation(); navigate('/product-candidate-detail'); }}>查看详情</Button><Button type="link" size="small" onClick={(e) => { e.stopPropagation(); navigate('/product-due-diligence'); }}>转尽调</Button></Space> },
              ]}
            />
            <Space style={{ marginTop: 10 }}>
              <Button type="primary" disabled={!selectedKeys.length} onClick={() => message.success(`已批量转尽调 ${selectedKeys.length} 条（原型）`)}>批量转尽调</Button>
              <Button disabled={!selectedKeys.length} onClick={() => message.info('已批量标记重复（原型）')}>批量标记重复</Button>
            </Space>
          </Card>
        </Col>
        <Col xs={24} lg={6}>
          <Card className="soft-card" title="候选详情" extra={<StatusTag value={current.status} />}>
            <div className="candidate-thumb" style={{ width: 48, height: 48, fontSize: 13, marginBottom: 8 }}>图</div>
            <div style={{ fontWeight: 700, fontSize: 14 }}>{current.name}</div>
            <div className="muted">{current.id} · {current.source} · {current.category}</div>
            <Divider />
            <Descriptions size="small" column={1} items={[
              { key: 'price', label: '价格', children: current.price },
              { key: 'conf', label: '字段置信度', children: <Tag color={current.confidence >= 85 ? 'green' : 'orange'}>{current.confidence}%</Tag> },
              { key: 'dedupe', label: '去重', children: current.dedupe },
              { key: 'next', label: '下一步', children: current.status === '待确认' ? '人工复核后再转尽调' : '转尽调 / 查看原页面' },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button type="primary" size="small" onClick={() => navigate('/product-due-diligence')}>转尽调</Button>
              <Button size="small" onClick={() => message.info('查看原页面/快照（原型）')}>查看原页面</Button>
              <Button size="small" onClick={() => message.info('已标记重复（原型）')}>标记重复</Button>
            </Space>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

export function CandidateDetailPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  return (
    <div>
      <PageHeader page={page} extra={<Button onClick={() => navigate('/product-candidates')}>返回商品候选库</Button>} />
      <Row gutter={12}>
        <Col xs={24} lg={16}>
          <Card className="soft-card" title="候选商品信息">
            <Descriptions column={2} size="small" items={[
              { key: 'id', label: '候选 ID', children: 'C-1001' },
              { key: 'source', label: '来源', children: 'Meta 广告库' },
              { key: 'title', label: '标题', children: 'Example Product A' },
              { key: 'price', label: '价格', children: '$19.99' },
              { key: 'category', label: '类目', children: '家居' },
              { key: 'dedupe', label: '去重', children: <Tag color="green">新商品</Tag> },
              { key: 'status', label: '状态', children: <StatusTag value="待处理" /> },
              { key: 'time', label: '抓取时间', children: '2026-11-18 10:20' },
            ]} />
            <Divider />
            <div className="section-title">AI 解析字段与置信度</div>
            <Table size="small" rowKey="k" pagination={false} dataSource={[
              { k: '标题', v: 'Example Product A', c: '0.95' }, { k: '价格', v: '$19.99', c: '0.93' }, { k: '图片', v: '已抓取 4 张', c: '0.91' }, { k: '类目', v: '家居', c: '0.88' },
            ]} columns={[{ title: '字段', dataIndex: 'k' }, { title: '值', dataIndex: 'v' }, { title: '置信度', dataIndex: 'c', render: (v) => <Tag color={Number(v) > 0.8 ? 'green' : 'orange'}>{v}</Tag> }]} />
          </Card>
        </Col>
        <Col xs={24} lg={8}>
          <Card className="soft-card ai-card" title="下一步">
            <div className="muted">复核来源与字段置信度；可转尽调、转人工复核、标记重复。</div>
            <Space wrap style={{ marginTop: 12 }}>
              <Button type="primary" onClick={() => navigate('/product-due-diligence')}>转尽调</Button>
              <Button onClick={() => message.info('已转人工复核（原型）')}>转人工复核</Button>
              <Button onClick={() => message.info('已标记重复（原型）')}>标记重复</Button>
            </Space>
          </Card>
          <Card className="soft-card" title="时间线" style={{ marginTop: 12 }}>
            <Timeline items={[{ children: '抓取完成 · Meta 广告库' }, { children: 'AI 解析完成 · 置信度 91%' }, { children: '去重通过 · 新商品' }]} />
          </Card>
        </Col>
      </Row>
    </div>
  );
}

export function DdPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [cost, setCost] = useState(6.8);
  const [logistics, setLogistics] = useState(2.1);
  const [price, setPrice] = useState(19.99);
  const [targetRoas, setTargetRoas] = useState(3.2);
  const [feePct, setFeePct] = useState(3);
  const [refundPct, setRefundPct] = useState(2);
  const [conclusion, setConclusion] = useState('');
  const fee = price * feePct / 100;
  const refund = price * refundPct / 100;
  const adCost = price / targetRoas;
  const gross = price - cost - logistics;
  const net = price - cost - logistics - fee - refund - adCost;
  const margin = price ? (net / price) * 100 : 0;
  const breakevenRoas = net > 0 ? price / Math.max(net, 0.01) : 0;
  return (
    <div>
      <PageHeader page={page} extra={<Button onClick={() => navigate('/product-candidates')}>退回候选</Button>} />
      <Row gutter={12}>
        <Col xs={24} lg={16}>
          <Card className="soft-card" title="成本与定价">
            <Row gutter={10}>
              <Col span={8}><div className="muted">产品成本（$）</div><InputNumber value={cost} onChange={(v) => setCost(Number(v || 0))} style={{ width: '100%' }} /></Col>
              <Col span={8}><div className="muted">物流成本（$）</div><InputNumber value={logistics} onChange={(v) => setLogistics(Number(v || 0))} style={{ width: '100%' }} /></Col>
              <Col span={8}><div className="muted">建议售价（$）</div><InputNumber value={price} onChange={(v) => setPrice(Number(v || 0))} style={{ width: '100%' }} /></Col>
              <Col span={8}><div className="muted">目标 ROAS</div><InputNumber value={targetRoas} onChange={(v) => setTargetRoas(Number(v || 0))} step={0.1} style={{ width: '100%' }} /></Col>
              <Col span={8}><div className="muted">平台/支付费率（%）</div><InputNumber value={feePct} onChange={(v) => setFeePct(Number(v || 0))} style={{ width: '100%' }} /></Col>
              <Col span={8}><div className="muted">退款率预估（%）</div><InputNumber value={refundPct} onChange={(v) => setRefundPct(Number(v || 0))} style={{ width: '100%' }} /></Col>
            </Row>
          </Card>
          <Card className="soft-card" title="利润测算" style={{ marginTop: 12 }}>
            <Row gutter={10}>
              {[['预估毛利', `$${gross.toFixed(2)}`], ['单件净利', `$${net.toFixed(2)}`], ['净利率', `${margin.toFixed(1)}%`], ['保本 ROAS', breakevenRoas.toFixed(2)], ['广告费/单', `$${adCost.toFixed(2)}`]].map(([k, v]) => (
                <Col key={k} span={4}><Card size="small" className="kpi-card"><div className="muted">{k}</div><div style={{ fontSize: 18, fontWeight: 700, marginTop: 4 }}>{v}</div></Card></Col>
              ))}
            </Row>
            <div className="muted" style={{ marginTop: 10 }}>口径：售价 − 成本 − 物流 − 平台费 − 退款 − 广告费（售价 ÷ 目标 ROAS）；AI 建议与运营结论并存。</div>
          </Card>
          <Card className="soft-card" title="风险检查" style={{ marginTop: 12 }}>
            <Space wrap>
              <Tag color="orange">侵权/商标：待确认</Tag><Tag color="green">合规认证：通过</Tag><Tag color="green">物流适配：通过</Tag><Tag color="green">类目退货率：通过</Tag><Tag color="orange">竞争强度：关注</Tag>
            </Space>
            <Alert style={{ marginTop: 10 }} type="warning" showIcon message="AI 侵权初筛仅作风险初筛，不构成法律意见。" />
          </Card>
        </Col>
        <Col xs={24} lg={8}>
          <Card className="soft-card ai-card" title="AI 分析建议" extra={<Tag color="blue">Product Agent</Tag>}>
            <b>结论：可上架（需人工确认商标）</b>
            <div className="muted" style={{ marginTop: 6 }}>建议售价 $21.99 · 风险低 · 潜力分 86/100 · 置信度 0.82</div>
            <div className="muted" style={{ marginTop: 6 }}>依据：同类均价 / 历史 ROAS / 毛利测算</div>
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" onClick={() => { setPrice(21.99); message.success('已采纳建议售价 $21.99'); }}>采纳建议售价</Button>
              <Button size="small" onClick={() => message.info('查看原始依据（原型）')}>查看原始依据</Button>
            </Space>
          </Card>
          <Card className="soft-card" title="运营分析建议（必填）" style={{ marginTop: 12 }}>
            <div className="muted">竞品价格 $19.99；侵权确认：待确认商标；请选择运营结论。</div>
            <Radio.Group style={{ marginTop: 10, display: 'flex', flexDirection: 'column', gap: 6 }} value={conclusion} onChange={(e) => setConclusion(e.target.value)}>
              <Radio value="可上架">可上架</Radio>
              <Radio value="待补充">待补充</Radio>
              <Radio value="不建议">不建议</Radio>
            </Radio.Group>
            <Input.TextArea rows={2} placeholder="结论备注…" style={{ marginTop: 8 }} />
          </Card>
          <Space wrap style={{ marginTop: 12 }}>
            <Button onClick={() => message.success('尽调记录已保存为草稿（原型）')}>保存尽调记录</Button>
            <Button type="primary" disabled={conclusion !== '可上架'} onClick={() => message.success('已根据建议保存到商品库（原型）')}>根据建议保存到商品库</Button>
          </Space>
        </Col>
      </Row>
    </div>
  );
}

const DD_RECORDS = [
  { id: 'DD-2001', candidate: 'Example A', score: 86, gross: '$11.09', price: '$21.99', conclusion: '—', status: '草稿', updated: '11-18 10:20' },
  { id: 'DD-2002', candidate: 'Example E', score: 92, gross: '$17.79', price: '$31.99', conclusion: '可上架', status: '待确认', updated: '11-18 10:10' },
  { id: 'DD-2003', candidate: 'Example G', score: 62, gross: '$8.90', price: '$24.99', conclusion: '不建议', status: '已退回候选', updated: '11-17 16:40' },
  { id: 'DD-2004', candidate: 'Example C', score: 84, gross: '$6.10', price: '$13.99', conclusion: '可上架', status: '已入商品库', updated: '11-17 15:20' },
];

export function DdRecordsPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('全部');
  const [selectedId, setSelectedId] = useState('DD-2001');
  const [keyword, setKeyword] = useState('');
  const tabs = ['全部', '草稿', '待确认', '已入商品库', '已退回候选'];
  const rows = DD_RECORDS.filter((r) => (
    (activeTab === '全部' || r.status === activeTab)
    && (!keyword || `${r.id} ${r.candidate}`.toLowerCase().includes(keyword.toLowerCase()))
  ));
  const current = DD_RECORDS.find((r) => r.id === selectedId) || DD_RECORDS[0];
  const nextAction = current.status === '草稿' ? '继续尽调'
    : current.status === '待确认' ? '待确认入库'
      : current.status === '已入商品库' ? '查看商品' : '已退回候选';

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={
          <Space wrap>
            <Button onClick={() => message.info('已导出尽调历史（原型）')}>导出历史</Button>
            <Button type="primary" onClick={() => navigate('/product-candidates')}>从候选库开始尽调</Button>
          </Space>
        }
      />
      <Alert type="info" showIcon style={{ marginBottom: 10 }} message="流程：候选库（只存商品信息）→ 尽调历史记录（AI 建议 + 运营建议 + 测算）→ 商品库（按建议生成）" />
      <Row gutter={12} style={{ marginBottom: 10 }}>
        {[['历史记录总数', DD_RECORDS.length], ['进行中', DD_RECORDS.filter((r) => r.status === '草稿' || r.status === '待确认').length], ['已入商品库', DD_RECORDS.filter((r) => r.status === '已入商品库').length], ['已退回候选', DD_RECORDS.filter((r) => r.status === '已退回候选').length]].map(([k, v]) => (
          <Col key={k} xs={12} md={6}><Card size="small" className="kpi-card"><div className="muted">{k}</div><div style={{ fontSize: 18, fontWeight: 700 }}>{v}</div></Card></Col>
        ))}
      </Row>
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              {tabs.map((t) => (
                <Button key={t} size="small" type={activeTab === t ? 'primary' : 'default'} onClick={() => setActiveTab(t)}>
                  {t} {t === '全部' ? DD_RECORDS.length : DD_RECORDS.filter((r) => r.status === t).length}
                </Button>
              ))}
            </Space>
            <Space wrap style={{ marginBottom: 10 }}>
              <Input.Search placeholder="搜索记录编号 / 候选商品" allowClear style={{ width: 220 }} value={keyword} onChange={(e) => setKeyword(e.target.value)} />
              <Button icon={<ReloadOutlined />} onClick={() => message.success('已刷新（原型）')}>刷新</Button>
            </Space>
            <Table
              size="small"
              rowKey="id"
              dataSource={rows}
              pagination={{ pageSize: 8, showSizeChanger: false }}
              onRow={(r) => ({ onClick: () => setSelectedId(r.id) })}
              rowClassName={(r) => (r.id === current.id ? 'ant-table-row-selected' : '')}
              columns={[
                { title: '记录编号', dataIndex: 'id', render: (v, r) => <Button type="link" size="small" style={{ padding: 0 }} onClick={(e) => { e.stopPropagation(); setSelectedId(r.id); navigate('/product-dd-detail'); }}>{v}</Button> },
                { title: '候选商品', dataIndex: 'candidate' },
                { title: '潜力分', dataIndex: 'score', render: (v) => <Tag color={v >= 80 ? 'green' : v >= 70 ? 'blue' : 'orange'}>{v}</Tag> },
                { title: '预估毛利', dataIndex: 'gross' },
                { title: '建议售价', dataIndex: 'price' },
                { title: '运营结论', dataIndex: 'conclusion' },
                { title: '状态', dataIndex: 'status', render: (v) => <StatusTag value={v} /> },
                {
                  title: '操作', key: 'op', render: (_, r) => (
                    <Button type="link" size="small" onClick={(e) => { e.stopPropagation(); setSelectedId(r.id); navigate('/product-dd-detail'); }}>查看详情</Button>
                  ),
                },
              ]}
            />
            <div className="muted" style={{ marginTop: 8 }}>保存尽调记录 → 草稿；运营结论「可上架」保存 → 待确认；按建议保存商品库 → 已入商品库；不建议/退回 → 已退回候选。</div>
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="尽调记录" extra={<StatusTag value={current.status} />}>
            <Descriptions size="small" column={1} items={[
              { key: 'id', label: '记录', children: current.id },
              { key: 'candidate', label: '候选', children: current.candidate },
              { key: 'score', label: '潜力分', children: current.score },
              { key: 'gross', label: '预估毛利', children: current.gross },
              { key: 'price', label: '建议售价', children: current.price },
              { key: 'conclusion', label: '运营结论', children: current.conclusion },
              { key: 'next', label: '下一步', children: nextAction },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button type="primary" size="small" onClick={() => navigate('/product-dd-detail')}>查看详情</Button>
              <Button size="small" onClick={() => navigate('/product-due-diligence')}>{current.status === '草稿' ? '继续尽调' : '编辑尽调'}</Button>
              {current.status === '已入商品库' ? <Button size="small" onClick={() => navigate('/product-products')}>去商品库</Button> : null}
            </Space>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

export function DdDetailPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  return (
    <div>
      <PageHeader page={page} extra={<Button onClick={() => navigate('/product-dd-records')}>返回尽调历史记录</Button>} />
      <Row gutter={12}>
        <Col xs={24} lg={16}>
          <Card className="soft-card" title="尽调记录 DD-2001 · 关联候选 C-1001">
            <Descriptions column={2} size="small" items={[
              { key: 'cost', label: '产品成本', children: '$6.80' }, { key: 'logistics', label: '物流成本', children: '$2.10' },
              { key: 'price', label: '当前售价', children: '$19.99' }, { key: 'roas', label: '目标 ROAS', children: '3.2' },
              { key: 'gross', label: '预估毛利', children: '$11.09' }, { key: 'net', label: '单件净利', children: '$3.84' },
              { key: 'margin', label: '净利率', children: '19.2%' }, { key: 'breakeven', label: '保本 ROAS', children: '1.98' },
            ]} />
            <Divider />
            <div className="section-title">风险检查</div>
            <Space wrap><Tag color="orange">侵权/商标：待确认</Tag><Tag color="green">合规认证：通过</Tag><Tag color="green">物流适配：通过</Tag></Space>
          </Card>
        </Col>
        <Col xs={24} lg={8}>
          <Card className="soft-card ai-card" title="AI 分析建议">
            <b>结论：可上架（需人工确认商标）</b>
            <div className="muted" style={{ marginTop: 6 }}>建议售价 $21.99 · 风险低 · 潜力分 86 · 置信度 0.82 · 模型/Prompt 版本已留痕</div>
          </Card>
          <Card className="soft-card" title="运营分析建议" style={{ marginTop: 12 }}>
            <div className="muted">竞品价格 $19.99；侵权确认：待确认商标；运营结论：可上架。</div>
          </Card>
          <Card className="soft-card" title="时间线" style={{ marginTop: 12 }}>
            <Timeline items={[{ children: '尽调创建' }, { children: 'AI 建议生成' }, { children: '运营结论：可上架' }, { children: '保存到商品库' }]} />
          </Card>
        </Col>
      </Row>
    </div>
  );
}

const PRODUCT_ROWS = [
  { spu: 'SPU-1001', name: 'Example A', source: '尽调导入', cost: '$6.80', price: '$21.99', sites: 2, status: '正常', sku: 'SKU-001' },
  { spu: 'SPU-1002', name: 'Example B', source: '尽调导入', cost: '$9.20', price: '$31.99', sites: 1, status: '待完善', sku: 'SKU-014' },
  { spu: 'SPU-1003', name: 'Example C', source: '手动上传', cost: '$4.50', price: '$13.99', sites: 3, status: '正常', sku: 'SKU-009' },
];

export function ProductLibraryPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [selected, setSelected] = useState(PRODUCT_ROWS[0]);
  return (
    <div>
      <PageHeader page={page} extra={<Button type="primary" icon={<PlusOutlined />} onClick={() => navigate('/product-manual-upload')}>手动上传商品</Button>} />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              <Input.Search placeholder="搜索 SPU / SKU / 商品名" style={{ width: 230 }} />
              <Select defaultValue="入库方式：全部" style={{ width: 150 }} options={['入库方式：全部', '尽调导入', '手动上传'].map((x) => ({ value: x, label: x }))} />
              <Select defaultValue="状态：全部" style={{ width: 130 }} options={['状态：全部', '正常', '待完善'].map((x) => ({ value: x, label: x }))} />
            </Space>
            <Table
              size="small"
              rowKey="spu"
              dataSource={PRODUCT_ROWS}
              pagination={false}
              onRow={(r) => ({ onClick: () => setSelected(r) })}
              columns={[
                { title: 'SPU / SKU', key: 'spu', render: (_: any, r: any) => <Space><span className="candidate-thumb">图</span><span><b>{r.name}</b><div className="muted">{r.spu} · {r.sku}</div></span></Space> },
                { title: '来源', dataIndex: 'source', key: 'source', render: (v) => <Tag color={v === '手动上传' ? 'purple' : 'blue'}>{v}</Tag> },
                { title: '成本', dataIndex: 'cost', key: 'cost' },
                { title: '建议售价', dataIndex: 'price', key: 'price' },
                { title: '站点数', dataIndex: 'sites', key: 'sites' },
                { title: '状态', dataIndex: 'status', key: 'status', render: (v) => <StatusTag value={v} /> },
                { title: '操作', key: 'op', render: (_: any, r: any) => <Space><Button type="link" size="small" onClick={() => navigate('/product-detail')}>详情</Button><Button type="link" size="small" onClick={() => navigate('/product-content')}>详情页</Button><Button type="link" size="small" onClick={() => navigate('/product-listing')}>上架</Button></Space> },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="当前商品快览">
            <div className="candidate-thumb" style={{ width: 48, height: 48, marginBottom: 8 }}>图</div>
            <b>{selected.name}</b>
            <div className="muted">{selected.spu} · {selected.source}</div>
            <Divider />
            <Descriptions size="small" column={1} items={[
              { key: 'cost', label: '成本', children: selected.cost }, { key: 'price', label: '建议售价', children: selected.price }, { key: 'sites', label: '上架站点', children: selected.sites }, { key: 'status', label: '状态', children: <StatusTag value={selected.status} /> },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" type="primary" onClick={() => navigate('/product-content')}>生成详情页</Button>
              <Button size="small" onClick={() => navigate('/product-listing')}>上架</Button>
            </Space>
          </Card>
          <Card className="soft-card" title="素材库与关联" style={{ marginTop: 12 }}>
            <div className="muted">已入库素材 3 个 · 关联尽调 DD-2001 · 可进入素材生成继续创作。</div>
            <Button size="small" style={{ marginTop: 8 }} onClick={() => navigate('/product-media-gen')}>去素材生成</Button>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

export function ManualUploadPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [cost, setCost] = useState(6.8);
  const [price, setPrice] = useState(19.99);
  const gross = price - cost;
  return (
    <div>
      <PageHeader page={page} extra={<Button onClick={() => navigate('/product-products')}>返回商品库</Button>} />
      <Row gutter={12}>
        <Col xs={24} lg={16}>
          <Card className="soft-card" title="自主研发商品信息">
            <Row gutter={10}>
              <Col span={12}><div className="muted">商品名称</div><Input defaultValue="自主研发新品 A" /></Col>
              <Col span={6}><div className="muted">类目</div><Input defaultValue="家居" /></Col>
              <Col span={6}><div className="muted">品牌 / 供应商</div><Input defaultValue="自有品牌" /></Col>
              <Col span={12}><div className="muted">自定义 SKU</div><Input defaultValue="SKU-OWN-001" /></Col>
              <Col span={6}><div className="muted">成本（$）</div><InputNumber value={cost} onChange={(v) => setCost(Number(v || 0))} style={{ width: '100%' }} /></Col>
              <Col span={6}><div className="muted">建议售价（$）</div><InputNumber value={price} onChange={(v) => setPrice(Number(v || 0))} style={{ width: '100%' }} /></Col>
              <Col span={24}><div className="muted" style={{ marginTop: 8 }}>核心卖点 / 备注</div><Input.TextArea rows={2} defaultValue="轻便、耐用、适合家庭场景" /></Col>
              <Col span={24}><div className="muted" style={{ marginTop: 8 }}>图片与规格资料</div><Upload beforeUpload={() => false} listType="picture" defaultFileList={[{ uid: '1', name: '主图.png', status: 'done' }, { uid: '2', name: '细节图.png', status: 'done' }]}><Button icon={<UploadOutlined />}>上传主图 / 细节图 / 规格资料</Button></Upload></Col>
            </Row>
            <Space style={{ marginTop: 14 }}>
              <Button type="primary" onClick={() => { message.success('已上传到商品库（自主研发免尽调，保留上传留痕）'); navigate('/product-products'); }}>确认上传到商品库</Button>
              <Button onClick={() => navigate('/product-products')}>取消</Button>
            </Space>
          </Card>
        </Col>
        <Col xs={24} lg={8}>
          <Card className="soft-card ai-card" title="实时预估与留痕">
            <Row gutter={8}>
              <Col span={12}><Card size="small" className="kpi-card"><div className="muted">预估毛利</div><div style={{ fontSize: 20, fontWeight: 700 }}>${gross.toFixed(2)}</div></Card></Col>
              <Col span={12}><Card size="small" className="kpi-card"><div className="muted">毛利率</div><div style={{ fontSize: 20, fontWeight: 700 }}>{price ? ((gross / price) * 100).toFixed(1) : 0}%</div></Card></Col>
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
  return (
    <div>
      <PageHeader page={page} extra={<Button onClick={() => navigate('/product-products')}>返回商品库</Button>} />
      <Row gutter={12}>
        <Col xs={24} lg={16}>
          <Card className="soft-card" title="商品信息">
            <Descriptions column={2} size="small" items={[
              { key: 'spu', label: 'SPU', children: 'SPU-1001' }, { key: 'sku', label: 'SKU', children: 'SKU-001' },
              { key: 'name', label: '名称', children: 'Example A' }, { key: 'source', label: '来源', children: <Tag color="blue">尽调导入</Tag> },
              { key: 'cost', label: '成本', children: '$6.80' }, { key: 'price', label: '建议售价', children: '$21.99' },
              { key: 'gross', label: '单件毛利', children: '$11.09' }, { key: 'sites', label: '上架站点', children: 'S01, S02' },
            ]} />
            <Divider />
            <div className="section-title">内容与上架</div>
            <Space wrap>
              <Button type="primary" onClick={() => navigate('/product-content')}>生成详情页</Button>
              <Button onClick={() => navigate('/product-media-gen')}>素材生成</Button>
              <Button onClick={() => navigate('/product-listing')}>上架</Button>
            </Space>
          </Card>
        </Col>
        <Col xs={24} lg={8}>
          <Card className="soft-card" title="来源与留痕">
            <Descriptions column={1} size="small" items={[
              { key: 'src', label: '来源方式', children: '尽调保存（DD-2001）' }, { key: 'time', label: '入库时间', children: '2026-11-18 10:30' }, { key: 'op', label: '操作人', children: '张三' }, { key: 'note', label: '备注', children: '—' },
            ]} />
            <Button size="small" style={{ marginTop: 10 }} onClick={() => message.info('查看关联尽调（原型）')}>查看关联尽调</Button>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

export function MediaGenPage({ page }: { page: PageDef }) {
  const [style, setStyle] = useState('真实场景');
  const [bg, setBg] = useState('场景背景');
  const [count, setCount] = useState(4);
  const [refs, setRefs] = useState(['主图', '细节图']);
  const [progress, setProgress] = useState(0);
  const [generating, setGenerating] = useState(false);
  const [selectedShots, setSelectedShots] = useState<number[]>([]);
  const toggleRef = (r: string) => setRefs((prev) => prev.includes(r) ? prev.filter((x) => x !== r) : [...prev, r]);
  const generate = () => {
    if (!refs.length) { message.warning('请先选择至少 1 张参考图片'); return; }
    setGenerating(true); setProgress(10);
    setTimeout(() => setProgress(42), 400);
    setTimeout(() => setProgress(78), 900);
    setTimeout(() => { setProgress(100); setGenerating(false); message.success('生成完成，已通过基础合规检查；请人工挑选入库'); }, 1400);
  };
  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={
          <Space wrap>
            <Button onClick={() => message.success('参数草稿已保存（原型）')}>保存草稿</Button>
            <Button type="primary" loading={generating} onClick={generate}>开始生成</Button>
          </Space>
        }
      />
      <Alert type="info" showIcon message="仅生成候选草稿，不自动上线；人工挑选入库后用于详情页/广告。" style={{ marginBottom: 10 }} />
      <Row gutter={12}>
        <Col xs={24} lg={15}>
          <Card className="soft-card" title="商品信息">
            <Row gutter={10}>
              <Col span={12}><div className="muted">关联商品（必填）</div><Select defaultValue="SPU-1001 · Example A" style={{ width: '100%' }} options={['SPU-1001 · Example A', 'SPU-1002 · Example B'].map((x) => ({ value: x, label: x }))} /></Col>
              <Col span={6}><div className="muted">目标站点</div><Select defaultValue="S01" style={{ width: '100%' }} options={['S01', 'S02'].map((x) => ({ value: x, label: x }))} /></Col>
              <Col span={6}><div className="muted">素材类型</div><Select defaultValue="静态图片" style={{ width: '100%' }} options={['静态图片', '短视频（P1）'].map((x) => ({ value: x, label: x }))} /></Col>
              <Col span={12}><div className="muted">核心卖点</div><Input defaultValue="轻便 · 耐用 · 高性价比" /></Col>
              <Col span={12}><div className="muted">商品细节 / 规格</div><Input defaultValue="白色哑光外壳" /></Col>
            </Row>
            <div className="muted" style={{ marginTop: 6 }}>参数说明 / 常用填写：关联商品自动带出标题、卖点、主图与合规词；卖点选 2–3 个短句。</div>
          </Card>
          <Card className="soft-card" title="参考图片" style={{ marginTop: 12 }} extra={<Tag color="blue">已选 {refs.length} 张</Tag>}>
            <Space wrap>
              {['主图', '细节图', '场景图', '竞品参考'].map((r) => <Button key={r} type={refs.includes(r) ? 'primary' : 'default'} onClick={() => toggleRef(r)}>{r}{refs.includes(r) ? ' ✓' : ''}</Button>)}
              <Button icon={<PlusOutlined />} onClick={() => message.info('本地上传（原型）')}>上传</Button>
            </Space>
            <Row gutter={10} style={{ marginTop: 10 }}>
              <Col span={8}><div className="muted">参考用途</div><Select defaultValue="主体保真" style={{ width: '100%' }} options={['主体保真', '外观+构图', '风格迁移'].map((x) => ({ value: x, label: x }))} /></Col>
              <Col span={8}><div className="muted">参考强度</div><Input defaultValue="65%" /></Col>
              <Col span={8}><div className="muted">避免元素</div><Input defaultValue="文字乱码, 商品变形, 水印" /></Col>
            </Row>
          </Card>
          <Card className="soft-card" title="素材风格 / 背景设置 / 输出与生成" style={{ marginTop: 12 }}>
            <div className="muted">预设风格</div>
            <Space wrap style={{ marginBottom: 10 }}>{['真实场景', '极简棚拍', '高端质感', 'UGC 手机感', '信息图', '节日促销'].map((s) => <Button key={s} type={style === s ? 'primary' : 'default'} size="small" onClick={() => setStyle(s)}>{s}</Button>)}</Space>
            <div className="muted">背景类型</div>
            <Space wrap style={{ marginBottom: 10 }}>{['纯色', '场景背景', '渐变', '透明底', '保留原背景'].map((b) => <Button key={b} type={bg === b ? 'primary' : 'default'} size="small" onClick={() => setBg(b)}>{b}</Button>)}</Space>
            {bg === '场景背景' ? <Input defaultValue="明亮现代厨房台面，浅木纹，绿植点缀，柔和自然光" style={{ marginBottom: 10 }} /> : null}
            <Row gutter={10}>
              <Col span={8}><div className="muted">画幅比例</div><Select defaultValue="1:1" style={{ width: '100%' }} options={['1:1', '4:5', '9:16', '16:9'].map((x) => ({ value: x, label: x }))} /></Col>
              <Col span={8}><div className="muted">清晰度</div><Select defaultValue="1536（推荐）" style={{ width: '100%' }} options={['1024', '1536（推荐）', '2048'].map((x) => ({ value: x, label: x }))} /></Col>
              <Col span={8}><div className="muted">生成数量（1–8）</div><InputNumber value={count} min={1} max={8} onChange={(v) => setCount(Number(v || 4))} style={{ width: '100%' }} /></Col>
            </Row>
            <Space style={{ marginTop: 12 }}>
              <Button type="primary" loading={generating} onClick={generate}>开始生成</Button>
              <Button onClick={() => message.success('参数草稿已保存（原型）')}>保存参数草稿</Button>
            </Space>
          </Card>
        </Col>
        <Col xs={24} lg={9}>
          <Card className="soft-card" title="生成预览" extra={<StatusTag value={generating ? '生成中' : progress === 100 ? '待挑选' : '待提交'} />}>
            <Progress percent={progress} size="small" style={{ marginBottom: 10 }} />
            <div className="muted" style={{ marginBottom: 10 }}>队列 product.media · 工作流 product_scene_v2 · 预计 40–90s · {count} 张 · 1:1</div>
            <div className="media-grid">
              {Array.from({ length: Math.min(count, 4) }).map((_, i) => (
                <div key={i} className={`media-shot ${progress === 100 ? 'done' : ''}`} onClick={() => { if (progress === 100) setSelectedShots((s) => s.includes(i) ? s.filter((x) => x !== i) : [...s, i]); }}>
                  <div>
                    <div style={{ fontWeight: 700 }}>候选 {i + 1}</div>
                    <div className="muted">{progress === 100 ? '真实场景 · 1:1' : '等待生成…'}</div>
                    {progress === 100 ? <Button size="small" type={selectedShots.includes(i) ? 'primary' : 'default'} style={{ marginTop: 6 }} onClick={(e) => { e.stopPropagation(); setSelectedShots((s) => s.includes(i) ? s.filter((x) => x !== i) : [...s, i]); }}>{selectedShots.includes(i) ? '已选用入库' : '选用入库'}</Button> : null}
                  </div>
                </div>
              ))}
            </div>
            <div className="muted" style={{ marginTop: 10 }}>已选用 {selectedShots.length} 张；未选中候选不进入素材库。</div>
          </Card>
          <Card className="soft-card ai-card" title="AI 建议" style={{ marginTop: 12 }} extra={<Tag color="blue">Product Agent</Tag>}>
            <div>建议「真实场景 + 浅色台面」</div>
            <div className="muted" style={{ marginTop: 6 }}>依据：同品类素材复盘 · 置信度 0.78</div>
            <Space style={{ marginTop: 8 }}>
              <Button size="small" onClick={() => { setStyle('真实场景'); setBg('场景背景'); message.success('已采纳建议'); }}>采纳建议</Button>
              <Button size="small" onClick={() => message.info('已忽略（原型）')}>忽略</Button>
            </Space>
          </Card>
        </Col>
      </Row>
    </div>
  );
}
