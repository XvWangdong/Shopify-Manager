import React, { useEffect, useMemo, useState } from 'react';
import {
  Alert, Button, Card, Checkbox, Col, Descriptions, Drawer, Input, Layout, List, Menu,
  Progress, Radio, Row, Select, Space, Statistic, Steps, Table, Tag, Timeline, message,
} from 'antd';
import { RobotOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { DOMAIN_AGENT, DOMAIN_ORDER, MODULE_META, PAGES, PAGE_BY_PATH } from './data';
import type { PageDef } from './types';

const { Header, Sider, Content } = Layout;

const GREEN = new Set(['正常', '已通过', '已完成', '已发送', '可上架', '已入商品库', '生效', '已审批', '已分摊', '已入库']);
const BLUE = new Set(['待处理', '待审批', '运行中', '待发货', '处理中', '待确认', '待挑选']);
const ORANGE = new Set(['待确认', '关注', '暂停', '待完善', '待处理', '待确认入库', '待补充', '草稿']);
const RED = new Set(['异常', '已拒绝', '失败', '缺货', '不建议', '已退回候选', '超 SLA']);
const GRAY = new Set(['重复', '灰', '未保存', '停用', '已取消', '未提交']);

export function StatusTag({ value }: { value: string }) {
  const color = GREEN.has(value) ? 'green' : RED.has(value) ? 'red' : ORANGE.has(value) ? 'orange' : GRAY.has(value) ? 'default' : BLUE.has(value) ? 'blue' : 'default';
  return <Tag color={color}>{value}</Tag>;
}

export function PageHeader({ page, extra }: { page: PageDef; extra?: React.ReactNode }) {
  return (
    <div className="page-head">
      <div>
        <h2>
          {page.name}
          {page.prd ? <Tag style={{ marginLeft: 8, fontWeight: 400 }}>{page.prd}</Tag> : null}
        </h2>
        <div className="desc">{page.desc}</div>
      </div>
      <Space wrap className="head-actions">
        {(page.actions || []).map((a: string) => (
          <Button key={a} onClick={() => message.info(`${a}：原型交互入口`)}>{a}</Button>
        ))}
        {extra}
      </Space>
    </div>
  );
}

function isStatusCell(v: any) {
  return typeof v === 'string' && (GREEN.has(v) || BLUE.has(v) || ORANGE.has(v) || RED.has(v) || GRAY.has(v) || v === '—');
}

function cellRender(v: any, col: string) {
  if (typeof v === 'string' && isStatusCell(v) && v !== '—') return <StatusTag value={v} />;
  return v;
}

export function GenericListPage({ page }: { page: PageDef }) {
  const [selected, setSelected] = useState<any>(page.rows?.[0] || null);
  const [search, setSearch] = useState('');
  const rows = useMemo(() => {
    if (!search) return page.rows || [];
    return (page.rows || []).filter((r: any[]) => r.join(' ').toLowerCase().includes(search.toLowerCase()));
  }, [page, search]);
  const columns = (page.columns || []).map((c: string, idx: number) => ({
    title: c,
    dataIndex: idx,
    key: String(idx),
    render: (v: any) => cellRender(v, c),
  }));
  columns.push({
    title: '操作',
    key: 'op',
    width: 100,
    render: (_: any, r: any) => <Button type="link" size="small" onClick={() => setSelected(r)}>查看</Button>,
  } as any);
  return (
    <div>
      <PageHeader page={page} />
      <Card className="soft-card" style={{ marginBottom: 12 }}>
        <Space wrap>
          <Input.Search placeholder="搜索 / 筛选…" style={{ width: 220 }} value={search} onChange={(e) => setSearch(e.target.value)} allowClear />
          {(page.filters || []).map((f: string) => (
            <Select key={f} defaultValue="全部" style={{ width: 130 }} options={['全部', f].map((x) => ({ value: x, label: `${f}：${x}` }))} />
          ))}
          <Button icon={<ReloadOutlined />} onClick={() => message.success('已刷新（原型）')}>刷新</Button>
        </Space>
      </Card>
      <Row gutter={12}>
        <Col xs={24} lg={page.side ? 17 : 24}>
          <Card className="soft-card">
            <Table
              size="small"
              rowKey={(r: any) => JSON.stringify(r)}
              columns={columns}
              dataSource={rows}
              pagination={{ pageSize: 8, showSizeChanger: false }}
              onRow={(r: any) => ({ onClick: () => setSelected(r) })}
              rowClassName={(r: any) => (selected === r ? 'ant-table-row-selected' : '')}
            />
          </Card>
        </Col>
        {page.side ? (
          <Col xs={24} lg={7}>
            <Card
              className="soft-card"
              title={page.side.title}
              extra={<Tag color="blue">详情</Tag>}
            >
              <Descriptions size="small" column={1} items={(page.side.items || []).map(([k, v]: any) => ({ key: k, label: k, children: cellRender(v, k) }))} />
              <Space wrap style={{ marginTop: 12 }}>
                {(page.side.actions || []).map((a: string) => (
                  <Button key={a} size="small" type={a.includes('审批') ? 'primary' : 'default'} onClick={() => message.success(`${a}：已触发（原型）`)}>{a}</Button>
                ))}
              </Space>
            </Card>
          </Col>
        ) : null}
      </Row>
    </div>
  );
}

export function DashboardPage({ page }: { page: PageDef }) {
  const columns = (page.columns || []).map((c: string, idx: number) => ({
    title: c, dataIndex: idx, key: String(idx), render: (v: any) => cellRender(v, c),
  }));
  return (
    <div>
      <PageHeader page={page} />
      <Row gutter={12} style={{ marginBottom: 12 }}>
        {(page.kpis || []).map(([title, value, delta]: any) => (
          <Col key={title} xs={12} md={8} xl={Math.max(4, Math.floor(24 / Math.max(1, (page.kpis || []).length)))}>
            <Card className="soft-card kpi-card">
              <Statistic title={title} value={value} suffix={<span className="delta">{delta}</span>} />
            </Card>
          </Col>
        ))}
      </Row>
      {page.todo ? (
        <Row gutter={12}>
          <Col xs={24} lg={16}>
            <Card className="soft-card" title="站点表现">
              <Table size="small" rowKey={(r: any) => JSON.stringify(r)} columns={columns} dataSource={page.rows || []} pagination={false} />
            </Card>
          </Col>
          <Col xs={24} lg={8}>
            <Card className="soft-card" title="待办与提醒">
              <List
                size="small"
                dataSource={page.todo || []}
                renderItem={(item: any) => (
                  <List.Item>
                    <div style={{ width: '100%' }}>
                      <Space><StatusTag value={item[0]} /><b>{item[1]}</b></Space>
                      <div className="muted" style={{ marginTop: 4 }}>{item[2]}</div>
                    </div>
                  </List.Item>
                )}
              />
            </Card>
          </Col>
        </Row>
      ) : (
        <Card className="soft-card" title={page.filters ? '明细' : '数据'}>
          <Table size="small" rowKey={(r: any) => JSON.stringify(r)} columns={columns} dataSource={page.rows || []} pagination={{ pageSize: 8 }} />
        </Card>
      )}
    </div>
  );
}

export function EditorPage({ page }: { page: PageDef }) {
  return (
    <div>
      <PageHeader page={page} />
      <Row gutter={12}>
        <Col xs={24} lg={16}>
          {(page.sections || []).map((s: any) => (
            <Card key={s.title} className="soft-card" title={s.title} style={{ marginBottom: 12 }}>
              {s.fields.map(([k, v]: any) => (
                <div key={k} style={{ marginBottom: 10 }}>
                  <div className="muted" style={{ marginBottom: 4 }}>{k}</div>
                  {String(v).length > 40 ? <Input.TextArea defaultValue={v} autoSize={{ minRows: 2 }} /> : <Input defaultValue={v} />}
                </div>
              ))}
            </Card>
          ))}
        </Col>
        <Col xs={24} lg={8}>
          <Card className="soft-card ai-card" title={page.aside?.title || '检查与建议'}>
            <Descriptions size="small" column={1} items={(page.aside?.items || []).map(([k, v]: any) => ({ key: k, label: k, children: cellRender(v, k) }))} />
            <Space wrap style={{ marginTop: 12 }}>
              {(page.aside?.actions || []).map((a: string) => <Button key={a} size="small" type={a.includes('确认') ? 'primary' : 'default'} onClick={() => message.success(`${a}：已触发（原型）`)}>{a}</Button>)}
            </Space>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

export function DetailPage({ page }: { page: PageDef }) {
  return (
    <div>
      <PageHeader page={page} />
      <Row gutter={12}>
        <Col xs={24} lg={16}>
          <Card className="soft-card" title="基本信息">
            <Descriptions column={2} size="small" items={(page.items || [['来源', '尽调导入'], ['状态', '正常']]).map(([k, v]: any) => ({ key: k, label: k, children: cellRender(v, k) }))} />
            {page.sections ? page.sections.map((s: any) => (
              <div key={s.title} style={{ marginTop: 14 }}>
                <div className="section-title">{s.title}</div>
                <Descriptions column={2} size="small" items={s.fields.map(([k, v]: any) => ({ key: k, label: k, children: v }))} />
              </div>
            )) : null}
          </Card>
        </Col>
        <Col xs={24} lg={8}>
          <Card className="soft-card ai-card" title={page.side?.title || '关联信息'}>
            <Descriptions size="small" column={1} items={(page.side?.items || [['创建时间', '11-18'], ['最近更新', '今天']]).map(([k, v]: any) => ({ key: k, label: k, children: v }))} />
            <Space wrap style={{ marginTop: 12 }}>
              {(page.side?.actions || page.actions || []).map((a: string) => <Button key={a} size="small" onClick={() => message.success(`${a}：已触发（原型）`)}>{a}</Button>)}
            </Space>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

export function InboxPage({ page }: { page: PageDef }) {
  const conversations = [
    { id: '1', name: '访客 A', type: '售前', time: '2m', text: '多久发货？' },
    { id: '2', name: '访客 B', type: '售后', time: '8m', text: '商品有质量问题' },
    { id: '3', name: '访客 C', type: '售前', time: '12m', text: '支持退换吗？' },
  ];
  const [active, setActive] = useState(conversations[0]);
  const [draft, setDraft] = useState('通常 3–5 个工作日发货，发货后会同步物流单号。');
  const [messages, setMessages] = useState([
    { from: 'user', text: '多久发货？' },
    { from: 'bot', text: '通常 3–5 个工作日发货，发货后会同步物流单号。' },
  ]);
  const send = () => {
    if (!draft.trim()) return;
    setMessages((m) => [...m, { from: 'user', text: draft }, { from: 'bot', text: '已使用 AI 草稿并由客服确认发送（原型）。' }]);
    setDraft('');
  };
  return (
    <div>
      <PageHeader page={page} />
      <Row gutter={12}>
        <Col xs={24} lg={5}>
          <Card className="soft-card" title="会话列表" styles={{ body: { padding: 8 } }}>
            <List
              size="small"
              dataSource={conversations}
              renderItem={(c) => (
                <List.Item onClick={() => setActive(c)} style={{ cursor: 'pointer', background: active.id === c.id ? '#eaf0ff' : undefined, borderRadius: 6, padding: '8px 8px' }}>
                  <div>
                    <Space><b>{c.name}</b><Tag>{c.type}</Tag><span className="muted">{c.time}</span></Space>
                    <div className="muted">{c.text}</div>
                  </div>
                </List.Item>
              )}
            />
          </Card>
        </Col>
        <Col xs={24} lg={13}>
          <Card className="soft-card" title={`聊天 · ${active.name}`}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, minHeight: 260 }}>
              {messages.map((m, i) => (
                <div key={i} className={`agent-msg ${m.from === 'user' ? 'user' : ''}`} style={{ alignSelf: m.from === 'user' ? 'flex-end' : 'flex-start', maxWidth: '80%' }}>{m.text}</div>
              ))}
            </div>
            <Space.Compact style={{ width: '100%', marginTop: 12 }}>
              <Input value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="输入回复或使用 AI 草稿…" />
              <Button type="primary" onClick={send}>发送</Button>
            </Space.Compact>
          </Card>
        </Col>
        <Col xs={24} lg={6}>
          <Card className="soft-card" title="客户 / 订单上下文">
            <Descriptions size="small" column={1} items={[
              { key: '1', label: '客户', children: 'C-102' },
              { key: '2', label: '订单', children: 'SO-8821' },
              { key: '3', label: '物流', children: '已发货 · SF123...' },
              { key: '4', label: '黑名单', children: <Tag color="green">否</Tag> },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" onClick={() => message.info('转工单：原型交互')}>转工单</Button>
              <Button size="small" danger onClick={() => message.info('退款建议需人工审批')}>退款建议</Button>
            </Space>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

export function ApprovalPage({ page }: { page: PageDef }) {
  const [selected, setSelected] = useState<any>(page.items?.[0]);
  return (
    <div>
      <PageHeader page={page} />
      <Row gutter={12}>
        <Col xs={24} lg={6}>
          <Card className="soft-card" title="待审批列表">
            <List
              size="small"
              dataSource={page.items || []}
              renderItem={(it: any) => (
                <List.Item onClick={() => setSelected(it)} style={{ cursor: 'pointer', background: selected === it ? '#eaf0ff' : undefined, borderRadius: 6 }}>
                  <div>
                    <b>{it[0]}</b>
                    <div className="muted">{it[1]} · {it[2]}</div>
                  </div>
                </List.Item>
              )}
            />
          </Card>
        </Col>
        <Col xs={24} lg={18}>
          <Card className="soft-card" title={`审批详情 · ${selected?.[0] || ''}`}>
            <Descriptions column={1} size="small" items={(page.detail || []).map(([k, v]: any) => ({ key: k, label: k, children: cellRender(v, k) }))} />
            <Timeline style={{ marginTop: 14 }} items={(page.timeline || []).map((t: string, i: number) => ({ children: t, color: i === (page.timeline || []).length - 1 ? 'blue' : 'green' }))} />
            <Space>
              <Button danger onClick={() => message.error('已拒绝（原型）')}>拒绝</Button>
              <Button onClick={() => message.info('已转交（原型）')}>转交</Button>
              <Button type="primary" onClick={() => message.success('已通过，业务域将按审批结果执行（原型）')}>通过</Button>
            </Space>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

export function WizardPage({ page }: { page: PageDef }) {
  const [current, setCurrent] = useState(page.current || 0);
  return (
    <div>
      <PageHeader page={page} />
      <Card className="soft-card">
        <Steps current={current} items={(page.steps || []).map((s: string) => ({ title: s }))} style={{ marginBottom: 18 }} />
        <Descriptions column={2} items={(page.fields || []).map(([k, v]: any) => ({ key: k, label: k, children: v }))} />
        <Space style={{ marginTop: 16 }}>
          <Button disabled={current === 0} onClick={() => setCurrent((c) => Math.max(0, c - 1))}>上一步</Button>
          <Button type="primary" disabled={current === (page.steps || []).length - 1} onClick={() => setCurrent((c) => Math.min((page.steps || []).length - 1, c + 1))}>下一步</Button>
        </Space>
      </Card>
    </div>
  );
}

export function MatrixPage({ page }: { page: PageDef }) {
  const cols = [
    { title: '商品', dataIndex: 'product', key: 'product' },
    ...(page.storeColumns || []).map((s: string, i: number) => ({
      title: s, key: s, render: (_: any, r: any) => {
        const v = r.states[i];
        return <StatusTag value={v === 'ok' ? '已上架' : v === 'bad' ? '失败' : '未上架'} />;
      },
    })),
    { title: '操作', key: 'op', render: (_: any, r: any) => <Button size="small" type="link" onClick={() => message.info(`${r.product}：发布/重试（原型）`)}>发布 / 重试</Button> },
  ];
  const data = (page.matrixRows || []).map((r: any) => ({ product: r[0], states: r[1] }));
  return (
    <div>
      <PageHeader page={page} />
      <Card className="soft-card">
        <Alert type="info" showIcon message="上架统一经平台域连接出口；重复上架识别已有 Listing，失败可重试。" style={{ marginBottom: 12 }} />
        <Table size="small" rowKey="product" columns={cols} dataSource={data} pagination={false} />
      </Card>
    </div>
  );
}

export function ChatPage({ page }: { page: PageDef }) {
  const [input, setInput] = useState('');
  const [items, setItems] = useState<any[]>([{ q: page.question, a: page.answer, evidence: page.evidence, metrics: page.metrics }]);
  const ask = () => {
    if (!input.trim()) return;
    setItems((prev) => [...prev, { q: input, a: '已通过语义层/域工具生成建议（原型）；结论只读，需人工确认后执行。', evidence: '语义层 v1.2 · 样本量已标注 · 只读建议', metrics: [] }]);
    setInput('');
  };
  return (
    <div>
      <PageHeader page={page} />
      <Card className="soft-card">
        {items.map((it, idx) => (
          <div key={idx} style={{ marginBottom: 16 }}>
            <div className="agent-msg user" style={{ marginBottom: 8 }}>问：{it.q}</div>
            {it.metrics?.length ? (
              <Row gutter={8} style={{ marginBottom: 8 }}>
                {it.metrics.map(([k, v, d]: any) => (
                  <Col key={k} xs={8}><Card size="small" className="kpi-card"><Statistic title={k} value={v} suffix={<span className="delta">{d}</span>} /></Card></Col>
                ))}
              </Row>
            ) : null}
            <Card size="small" className="ai-card">
              <div className="ai-card-title"><Tag color="blue">AI 建议</Tag><span className="muted">结论 + 依据 + 置信度</span></div>
              <div style={{ margin: '8px 0', lineHeight: 1.7 }}>{it.a}</div>
              <div className="muted">依据：{it.evidence}</div>
              <Space wrap style={{ marginTop: 8 }}>
                <Button size="small" onClick={() => message.info('下钻（原型）')}>下钻明细</Button>
                <Button size="small" onClick={() => message.info('已保存为报告（原型）')}>保存为报告</Button>
                <Button size="small" type="primary" onClick={() => message.info('已发起 Agent 追问（原型）')}>问 Agent</Button>
              </Space>
            </Card>
          </div>
        ))}
        <Space.Compact style={{ width: '100%', marginTop: 8 }}>
          <Input value={input} onChange={(e) => setInput(e.target.value)} placeholder="输入业务问题，如：S01 最近 7 天 ROAS 为什么下降？" onPressEnter={ask} />
          <Button type="primary" onClick={ask}>提问</Button>
        </Space.Compact>
      </Card>
    </div>
  );
}

function buildMenuItems() {
  const domains = DOMAIN_ORDER.filter((d) => PAGES.some((p) => p.domain === d));
  return domains.map((domain) => {
    const pages = PAGES.filter((p) => p.domain === domain);
    const groups: string[] = [];
    pages.forEach((p) => { if (p.group && !groups.includes(p.group)) groups.push(p.group); });
    const children: any[] = [];
    groups.forEach((g) => {
      const gp = pages.filter((p) => p.group === g);
      children.push({
        key: `${domain}::${g}`,
        label: MODULE_META[`${domain}::${g}`]?.label || g,
        children: gp.map((p) => ({ key: p.path || `/${p.id}`, label: p.name })),
      });
    });
    pages.filter((p) => !p.group).forEach((p) => children.push({ key: p.path || `/${p.id}`, label: p.name }));
    return { key: domain, label: domain, children };
  });
}

export function AppShell() {
  const location = useLocation();
  const navigate = useNavigate();
  const page = PAGE_BY_PATH[location.pathname] || PAGES[0];
  const [agentOpen, setAgentOpen] = useState(false);
  const [agentMode, setAgentMode] = useState('auto');
  const [openTabs, setOpenTabs] = useState<string[]>([page.id]);
  const [messages, setMessages] = useState<Array<{ from: string; text: string }>>([
    { from: 'user', text: '把这个商品做尽调并上架到 S01' },
    { from: 'bot', text: `已路由到 ${DOMAIN_AGENT[page.domain] || '主 Agent'}（direct）。尽调：建议售价 $21.99，风险低，置信度 0.82；详情页：草稿已生成；上架：需要审批。` },
  ]);
  const [input, setInput] = useState('');
  const menuItems = useMemo(() => buildMenuItems(), []);

  useEffect(() => {
    setOpenTabs((tabs) => (tabs.includes(page.id) ? tabs : [...tabs, page.id]));
    setMessages((prev) => {
      if (prev.length > 0 && prev[prev.length - 1].text.startsWith('已路由到')) return prev;
      return prev;
    });
  }, [page.id]);

  const sendAgent = () => {
    if (!input.trim()) return;
    const q = input.trim();
    setInput('');
    setMessages((m) => [...m, { from: 'user', text: q }, { from: 'bot', text: `已路由到 ${DOMAIN_AGENT[page.domain] || '主 Agent'}（${agentMode === 'main' ? 'auto' : 'direct'}）。这是原型 Agent 回复：只给建议/草稿，需人工确认后执行。` }]);
  };

  return (
    <Layout className="app-shell">
      <Sider width={228} className="app-sider">
        <div className="sider-brand">
          <div className="brand-mark">E</div>
          <div><b>Shopify 管理后台</b><span>独立站 ERP · {PAGES.length} 个页面</span></div>
        </div>
        <Menu
          className="sider-menu"
          theme="dark"
          mode="inline"
          selectedKeys={[location.pathname]}
          defaultOpenKeys={['工作', '商品', '商品::选品', '营销', '平台']}
          items={menuItems}
          onClick={({ key }) => navigate(String(key))}
        />
        <div className="sider-foot">
          <div style={{ marginBottom: 6 }}><a href="#/spec" onClick={(e) => { e.preventDefault(); window.open('/spec/ui-draft/page-designs.md', '_blank'); }}>页面设计说明</a></div>
          <div>© 2026 Internal ERP</div>
        </div>
      </Sider>
      <Layout>
        <Header className="app-header">
          <div className="crumb">{page.domain}{page.group ? ` / ${page.group}` : ''} / <b>{page.name}</b></div>
          <div className="header-actions">
            <Select defaultValue="全部站点" style={{ width: 110 }} options={['全部站点', 'S01', 'S02', 'S03'].map((v) => ({ value: v, label: v }))} />
            <Button type="primary" icon={<RobotOutlined />} onClick={() => setAgentOpen(true)}>Agent 助手</Button>
            <div style={{ width: 30, height: 30, borderRadius: '50%', background: '#eaf0ff', color: '#1d4ed8', display: 'grid', placeItems: 'center', fontWeight: 700 }}>张</div>
          </div>
        </Header>
        <div className="tabs-bar">
          {openTabs.map((id) => {
            const p = PAGES.find((x) => x.id === id);
            if (!p) return null;
            return (
              <button key={id} className={`tab-btn ${page.id === id ? 'active' : ''}`} onClick={() => navigate(p.path || `/${p.id}`)}>
                {p.name}
                {openTabs.length > 1 ? <span className="x" onClick={(e) => { e.stopPropagation(); setOpenTabs((t) => t.filter((x) => x !== id)); }}>×</span> : null}
              </button>
            );
          })}
        </div>
        <Content className="page-content">
          <Outlet />
        </Content>
      </Layout>
      <Drawer
        title="Agent 副驾驶"
        placement="right"
        width={420}
        open={agentOpen}
        onClose={() => setAgentOpen(false)}
        className="agent-drawer"
        extra={
          <Select
            size="small"
            value={agentMode}
            style={{ width: 150 }}
            onChange={setAgentMode}
            options={[
              { value: 'auto', label: `自动：${DOMAIN_AGENT[page.domain] || '主 Agent'}` },
              { value: 'main', label: '主 Agent（跨域）' },
            ]}
          />
        }
      >
        <div className="agent-ctx">
          <Tag color="blue">来源：{page.name}</Tag>
          <Tag>站点：S01</Tag>
          <Tag>路由：{agentMode === 'main' ? '主 Agent' : DOMAIN_AGENT[page.domain] || '主 Agent'}</Tag>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8, overflow: 'auto', flex: 1 }}>
          {messages.map((m, i) => (
            <div key={i} className={`agent-msg ${m.from === 'user' ? 'user' : ''}`} style={{ alignSelf: m.from === 'user' ? 'flex-end' : 'flex-start', maxWidth: '90%' }}>{m.text}</div>
          ))}
          <Card size="small" className="soft-card">
            <Space wrap>
              <Button size="small" onClick={() => message.info('查看依据（原型）')}>查看依据</Button>
              <Button size="small" onClick={() => message.info('确认详情页（原型）')}>确认详情页</Button>
              <Button size="small" type="primary" onClick={() => message.info('提交上架审批（原型）')}>提交上架审批</Button>
            </Space>
          </Card>
        </div>
        <div className="agent-compose">
          <Input value={input} onChange={(e) => setInput(e.target.value)} onPressEnter={sendAgent} placeholder="输入消息…" />
          <Button type="primary" onClick={sendAgent}>发送</Button>
        </div>
      </Drawer>
    </Layout>
  );
}
