import React, { useMemo, useState } from 'react';
import {
  Alert, Button, Card, Col, Descriptions, Divider, Drawer, Form, Input, List, Modal, Progress, Row,
  Select, Space, Steps, Table, Tag, Timeline, message,
} from 'antd';
import type { PageDef } from '../types';
import { PageHeader, StatusTag } from '../components';

type ConnectionRow = { platform: string; site: string; status: string; lastSync: string; error: string; apiVersion: string; rateLimit: string; logs: string[] };

const CONNECTION_SEED: ConnectionRow[] = [
  { platform: 'Shopify', site: 'S01', status: '正常', lastSync: '11-18 10:40', error: '—', apiVersion: '2026-10', rateLimit: '正常', logs: ['11-18 10:40 · 订单增量同步成功 · 12 条', '11-18 09:00 · 商品同步成功', '11-17 10:40 · Webhook 校验通过'] },
  { platform: 'Meta', site: 'S01', status: '正常', lastSync: '11-18 10:30', error: '—', apiVersion: 'v22.0', rateLimit: '正常', logs: ['11-18 10:30 · 广告花费同步成功', '11-18 02:00 · 定时采数成功'] },
  { platform: 'Shopify', site: 'S02', status: '异常', lastSync: '11-18 09:10', error: 'token 过期', apiVersion: '2026-10', rateLimit: '正常', logs: ['11-18 09:10 · 拉取订单失败：401 token 过期', '11-18 08:10 · 拉取订单失败：401 token 过期'] },
  { platform: '物流', site: 'S01', status: '正常', lastSync: '11-18 10:20', error: '—', apiVersion: 'v3', rateLimit: '正常', logs: ['11-18 10:20 · 运单轨迹回写成功'] },
];

export function ConnectionsPage({ page }: { page: PageDef }) {
  const [rows, setRows] = useState(CONNECTION_SEED);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [platform, setPlatform] = useState('全部');
  const [status, setStatus] = useState('全部');
  const [createOpen, setCreateOpen] = useState(false);
  const [form] = Form.useForm();
  const current = rows[selectedIdx] || rows[0];
  const filtered = rows.filter((r) => (platform === '全部' || r.platform === platform) && (status === '全部' || r.status === status));

  const sync = (idx: number) => {
    setRows((list) => list.map((r, i) => (i === idx ? { ...r, status: r.error !== '—' ? r.status : '正常', lastSync: '11-18 11:00', logs: ['11-18 11:00 · 手动同步成功', ...r.logs] } : r)));
    message.success('已触发同步（原型）');
  };
  const reauth = (idx: number) => {
    setRows((list) => list.map((r, i) => (i === idx ? { ...r, status: '正常', error: '—', lastSync: '11-18 11:00', logs: ['11-18 11:00 · 重新授权成功 · 凭证写入 SecretRef', ...r.logs] } : r)));
    message.success('已重新授权（原型）：凭证仅保存在平台域 SecretRef');
  };
  const create = () => {
    form.validateFields().then((v) => {
      const next: ConnectionRow = { platform: v.platform, site: v.site, status: '正常', lastSync: '11-18 11:00', error: '—', apiVersion: v.apiVersion || 'v1', rateLimit: '正常', logs: ['11-18 11:00 · 新增连接并授权成功'] };
      setRows((list) => [...list, next]);
      setSelectedIdx(rows.length);
      setCreateOpen(false);
      form.resetFields();
      message.success('连接已新增（原型）');
    }).catch(() => undefined);
  };

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={<Space wrap><Button onClick={() => setCreateOpen(true)}>新增连接</Button><Button type="primary" onClick={() => { rows.forEach((_, i) => sync(i)); }}>批量同步</Button></Space>}
      />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              <Select value={platform} onChange={setPlatform} style={{ width: 130 }} options={['全部', 'Shopify', 'Meta', '物流', '邮件'].map((v) => ({ value: v, label: `平台：${v}` }))} />
              <Select value={status} onChange={setStatus} style={{ width: 130 }} options={['全部', '正常', '异常', '停用'].map((v) => ({ value: v, label: `状态：${v}` }))} />
            </Space>
            <Table
              size="small"
              rowKey={(r) => `${r.platform}-${r.site}-${r.lastSync}-${r.logs.length}`}
              dataSource={filtered}
              pagination={false}
              onRow={(_, i) => ({ onClick: () => setSelectedIdx(i ?? 0) })}
              rowClassName={(_, i) => (i === selectedIdx ? 'ant-table-row-selected' : '')}
              columns={[
                { title: '平台', dataIndex: 'platform' },
                { title: '店铺', dataIndex: 'site' },
                { title: '状态', dataIndex: 'status', render: (v) => <StatusTag value={v} /> },
                { title: '最后同步', dataIndex: 'lastSync' },
                { title: '错误', dataIndex: 'error', render: (v) => (v === '—' ? '—' : <Tag color="red">{v}</Tag>) },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="连接详情" extra={<StatusTag value={current?.status} />}>
            <Descriptions size="small" column={1} items={[
              { key: 'platform', label: '平台', children: current?.platform },
              { key: 'site', label: '店铺', children: current?.site },
              { key: 'api', label: 'API 版本', children: current?.apiVersion },
              { key: 'rate', label: '限流', children: current?.rateLimit },
              { key: 'error', label: '错误', children: current?.error === '—' ? '无' : <Tag color="red">{current?.error}</Tag> },
              { key: 'last', label: '最后同步', children: current?.lastSync },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" type="primary" onClick={() => reauth(selectedIdx)}>重新授权</Button>
              <Button size="small" onClick={() => sync(selectedIdx)}>立即同步</Button>
              <Button size="small" danger onClick={() => { setRows((list) => list.map((r, i) => (i === selectedIdx ? { ...r, status: '停用' } : r))); message.info('连接已停用（原型）'); }}>停用</Button>
            </Space>
            <Divider style={{ margin: '12px 0' }} />
            <div className="section-title">最近日志</div>
            <List size="small" dataSource={(current?.logs || []).slice(0, 3)} renderItem={(x) => <List.Item><span className="muted">{x}</span></List.Item>} />
          </Card>
        </Col>
      </Row>

      <Modal title="新增连接" open={createOpen} onOk={create} onCancel={() => setCreateOpen(false)} okText="授权并保存" cancelText="取消" destroyOnHidden>
        <Form form={form} layout="vertical" initialValues={{ platform: 'Shopify', site: 'S01', apiVersion: '2026-10' }}>
          <Form.Item name="platform" label="平台" rules={[{ required: true, message: '请选择平台' }]}><Select options={['Shopify', 'Meta', 'TikTok', '物流', '邮件'].map((v) => ({ value: v, label: v }))} /></Form.Item>
          <Form.Item name="site" label="店铺" rules={[{ required: true, message: '请选择店铺' }]}><Select options={['S01', 'S02', 'S03'].map((v) => ({ value: v, label: v }))} /></Form.Item>
          <Form.Item name="apiVersion" label="API 版本"><Input /></Form.Item>
          <Alert type="info" showIcon message="所有外部连接与密钥集中在平台域，业务域只引用 SecretRef。" />
        </Form>
      </Modal>
    </div>
  );
}

type UserRow = { user: string; role: string; sites: string; status: string; lastLogin: string; scope: string; approval: string };

const USER_SEED: UserRow[] = [
  { user: '张三', role: '运营', sites: 'S01, S02', status: '正常', lastLogin: '11-18 10:20', scope: '按站点', approval: '无' },
  { user: '李四', role: '采购', sites: '全部', status: '正常', lastLogin: '11-18 09:50', scope: '全部站点', approval: '采购 / 充值' },
  { user: '王五', role: '客服', sites: 'S01', status: '停用', lastLogin: '11-10 16:00', scope: '按站点', approval: '无' },
  { user: '赵六', role: '财务', sites: '全部', status: '正常', lastLogin: '11-18 08:30', scope: '全部站点', approval: '对账 / 提成' },
];

export function UsersPage({ page }: { page: PageDef }) {
  const [rows, setRows] = useState(USER_SEED);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [role, setRole] = useState('全部');
  const [status, setStatus] = useState('全部');
  const [selectedKeys, setSelectedKeys] = useState<string[]>([]);
  const [inviteOpen, setInviteOpen] = useState(false);
  const [editOpen, setEditOpen] = useState(false);
  const [form] = Form.useForm();
  const [editForm] = Form.useForm();
  const current = rows[selectedIdx] || rows[0];
  const filtered = rows.filter((r) => (role === '全部' || r.role === role) && (status === '全部' || r.status === status));

  const invite = () => {
    form.validateFields().then((v) => {
      const next: UserRow = { user: v.user, role: v.role, sites: v.sites, status: '正常', lastLogin: '—', scope: v.sites === '全部' ? '全部站点' : '按站点', approval: '无' };
      setRows((list) => [...list, next]);
      setSelectedIdx(rows.length);
      setInviteOpen(false);
      form.resetFields();
      message.success('邀请已发送（原型）；首次登录需强制改密');
    }).catch(() => undefined);
  };
  const stop = (idx: number) => {
    Modal.confirm({
      title: '停用该用户？',
      content: '停用后立即失效会话；越权请求写入审计。',
      okText: '停用',
      okButtonProps: { danger: true },
      onOk: () => {
        setRows((list) => list.map((r, i) => (i === idx ? { ...r, status: '停用' } : r)));
        message.success('用户已停用（原型）');
      },
    });
  };

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={<Space wrap><Button type="primary" onClick={() => setInviteOpen(true)}>邀请用户</Button><Button danger disabled={!selectedKeys.length} onClick={() => { Modal.confirm({ title: `批量停用 ${selectedKeys.length} 个用户？`, content: '停用后立即失效会话并写入审计。', okText: '停用', okButtonProps: { danger: true }, onOk: () => { setRows((list) => list.map((r) => (selectedKeys.includes(r.user) ? { ...r, status: '停用' } : r))); setSelectedKeys([]); message.success('已批量停用（原型）'); } }); }}>批量停用</Button></Space>}
      />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              <Select value={role} onChange={setRole} style={{ width: 130 }} options={['全部', '运营', '采购', '客服', '财务'].map((v) => ({ value: v, label: `角色：${v}` }))} />
              <Select value={status} onChange={setStatus} style={{ width: 130 }} options={['全部', '正常', '停用'].map((v) => ({ value: v, label: `状态：${v}` }))} />
            </Space>
            <Table
              size="small"
              rowKey="user"
              dataSource={filtered}
              pagination={false}
              rowSelection={{ selectedRowKeys: selectedKeys, onChange: (k) => setSelectedKeys(k as string[]) }}
              onRow={(_, i) => ({ onClick: () => setSelectedIdx(i ?? 0) })}
              rowClassName={(_, i) => (i === selectedIdx ? 'ant-table-row-selected' : '')}
              columns={[
                { title: '用户', dataIndex: 'user' },
                { title: '角色', dataIndex: 'role' },
                { title: '站点', dataIndex: 'sites' },
                { title: '状态', dataIndex: 'status', render: (v) => <StatusTag value={v} /> },
                { title: '最近登录', dataIndex: 'lastLogin' },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="权限详情" extra={<StatusTag value={current?.status} />}>
            <Descriptions size="small" column={1} items={[
              { key: 'user', label: '用户', children: current?.user },
              { key: 'role', label: '角色', children: current?.role },
              { key: 'sites', label: '站点', children: current?.sites },
              { key: 'scope', label: '数据范围', children: current?.scope },
              { key: 'approval', label: '审批权限', children: current?.approval },
              { key: 'last', label: '最近登录', children: current?.lastLogin },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" onClick={() => setEditOpen(true)}>编辑权限</Button>
              <Button size="small" danger disabled={current?.status === '停用'} onClick={() => stop(selectedIdx)}>停用</Button>
            </Space>
            <Alert style={{ marginTop: 10 }} type="info" showIcon message="角色 / 站点范围在登录后按请求二次校验；越权访问返回 403 并记录审计。" />
          </Card>
        </Col>
      </Row>

      <Modal title="邀请用户" open={inviteOpen} onOk={invite} onCancel={() => setInviteOpen(false)} okText="发送邀请" cancelText="取消" destroyOnHidden>
        <Form form={form} layout="vertical" initialValues={{ user: '新成员', role: '运营', sites: 'S01' }}>
          <Form.Item name="user" label="姓名 / 邮箱" rules={[{ required: true, message: '请输入姓名或邮箱' }]}><Input /></Form.Item>
          <Form.Item name="role" label="角色" rules={[{ required: true, message: '请选择角色' }]}><Select options={['运营', '采购', '客服', '财务', '管理员'].map((v) => ({ value: v, label: v }))} /></Form.Item>
          <Form.Item name="sites" label="站点范围" rules={[{ required: true, message: '请选择站点范围' }]}><Select options={['S01', 'S02', 'S03', '全部'].map((v) => ({ value: v, label: v }))} /></Form.Item>
          <Alert type="info" showIcon message="邀请后首次登录必须修改临时密码；登录与操作写入审计。" />
        </Form>
      </Modal>

      <Modal title={`编辑权限 · ${current?.user}`} open={editOpen} onOk={() => { editForm.validateFields().then((v) => { setRows((list) => list.map((r, i) => (i === selectedIdx ? { ...r, ...v, scope: v.sites === '全部' ? '全部站点' : '按站点' } : r))); setEditOpen(false); message.success('权限已更新（原型）'); }).catch(() => undefined); }} onCancel={() => setEditOpen(false)} okText="保存" cancelText="取消" destroyOnHidden>
        <Form form={editForm} layout="vertical" initialValues={current}>
          <Form.Item name="role" label="角色"><Select options={['运营', '采购', '客服', '财务', '管理员'].map((v) => ({ value: v, label: v }))} /></Form.Item>
          <Form.Item name="sites" label="站点范围"><Select options={['S01', 'S02', 'S03', '全部'].map((v) => ({ value: v, label: v }))} /></Form.Item>
          <Form.Item name="approval" label="审批权限"><Input /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
}

type ApprovalItem = { id: string; type: string; obj: string; risk: string; applicant: string; status: string; date: string; impact: string; reason: string };

const APPROVAL_SEED: ApprovalItem[] = [
  { id: 'AP-01', type: '采购', obj: '采购单 PO-102', risk: '高风险', applicant: '李四', status: '待审批', date: '11-18', impact: '金额 $12,000 / 供应商 A', reason: '安全库存低于补货点' },
  { id: 'AP-02', type: '广告发布', obj: '广告发布 AD-88', risk: 'R2', applicant: '张三', status: '待审批', date: '11-18', impact: 'Meta · S01 · 预算 $50/天 · 暂停态发布', reason: '新品推广，已人工合规确认' },
  { id: 'AP-03', type: '提成结算', obj: '提成结算 2026-11', risk: 'R2', applicant: '财务', status: '待审批', date: '11-18', impact: '提成合计 $5,080 · 3 位运营', reason: '月结提成提交审批' },
  { id: 'AP-04', type: 'Skill 发布', obj: 'Skill 发布 ad_launch', risk: 'R2', applicant: 'Marketing', status: '待审批', date: '11-18', impact: '版本 1.3.0 · 工具绑定 PublishAdPaused', reason: '评测通过，提交发布审批' },
  { id: 'AP-05', type: '退款', obj: '售后退款 AS-301', risk: 'R3', applicant: '客服 A', status: '待审批', date: '11-18', impact: '金额 $59.98 · 订单 SO-8821', reason: '未收到货，客户提供物流截图' },
];

export function ApprovalsPage({ page }: { page: PageDef }) {
  const [rows, setRows] = useState(APPROVAL_SEED);
  const [selectedId, setSelectedId] = useState('AP-01');
  const [type, setType] = useState('全部');
  const [status, setStatus] = useState('待审批');
  const [date, setDate] = useState('全部');
  const current = rows.find((r) => r.id === selectedId) || rows[0];
  const filtered = useMemo(() => rows.filter((r) => (
    (type === '全部' || r.type === type)
    && (status === '全部' || r.status === status)
    && (date === '全部' || r.date === date)
  )), [rows, type, status, date]);
  const pendingIds = filtered.filter((r) => r.status === '待审批').map((r) => r.id);

  const decide = (id: string, next: string, tip: string) => {
    setRows((list) => list.map((r) => (r.id === id ? { ...r, status: next } : r)));
    message.success(tip);
  };
  const approve = (row: ApprovalItem) => {
    Modal.confirm({
      title: `通过审批：${row.obj}？`,
      content: `风险 ${row.risk} · 影响：${row.impact}。审批通过后由业务域按审批结果执行；R3 资金动作仍需人工确认，广告仅允许暂停态发布。`,
      okText: '通过',
      onOk: () => decide(row.id, '已通过', '已通过（原型）：业务域将按审批结果执行'),
    });
  };
  const reject = (row: ApprovalItem) => {
    Modal.confirm({
      title: `拒绝审批：${row.obj}？`,
      content: '拒绝后申请人会收到原因，不可自动重复提交；操作写入审计。',
      okText: '拒绝',
      okButtonProps: { danger: true },
      onOk: () => decide(row.id, '已拒绝', '已拒绝（原型）'),
    });
  };

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={<Button type="primary" disabled={!pendingIds.length} onClick={() => { Modal.confirm({ title: `批量通过 ${pendingIds.length} 项审批？`, content: '批量通过会逐项写入审批轨迹；高风险项（R3）建议逐项确认。', okText: '批量通过', onOk: () => { setRows((list) => list.map((r) => (pendingIds.includes(r.id) ? { ...r, status: '已通过' } : r))); message.success('已批量通过（原型）'); } }); }}>批量通过</Button>}
      />
      <Card className="soft-card" style={{ marginBottom: 12 }}>
        <Space wrap>
          <Select value={type} onChange={setType} style={{ width: 130 }} options={['全部', '采购', '广告发布', '提成结算', 'Skill 发布', '退款'].map((v) => ({ value: v, label: `类型：${v}` }))} />
          <Select value={status} onChange={setStatus} style={{ width: 130 }} options={['全部', '待审批', '已通过', '已拒绝'].map((v) => ({ value: v, label: `状态：${v}` }))} />
          <Select value={date} onChange={setDate} style={{ width: 130 }} options={['全部', '11-18'].map((v) => ({ value: v, label: `日期：${v}` }))} />
        </Space>
      </Card>
      <Row gutter={12}>
        <Col xs={24} lg={8}>
          <Card className="soft-card" title={`待审批列表（${filtered.length}）`}>
            <List
              size="small"
              dataSource={filtered}
              locale={{ emptyText: '当前筛选无审批项' }}
              renderItem={(it) => (
                <List.Item
                  onClick={() => setSelectedId(it.id)}
                  style={{ cursor: 'pointer', background: it.id === current.id ? '#eaf0ff' : undefined, borderRadius: 6, padding: '8px 8px' }}
                >
                  <div style={{ width: '100%' }}>
                    <Space wrap>
                      <b>{it.obj}</b>
                      <Tag color={it.risk === 'R3' || it.risk === '高风险' ? 'red' : 'orange'}>{it.risk}</Tag>
                      <StatusTag value={it.status} />
                    </Space>
                    <div className="muted" style={{ marginTop: 4 }}>{it.type} · 申请人 {it.applicant} · {it.date}</div>
                  </div>
                </List.Item>
              )}
            />
          </Card>
        </Col>
        <Col xs={24} lg={16}>
          <Card className="soft-card" title={`审批详情 · ${current?.obj || ''}`} extra={<StatusTag value={current?.status} />}>
            <Descriptions column={2} size="small" items={[
              { key: 'obj', label: '对象', children: current?.obj },
              { key: 'type', label: '类型', children: current?.type },
              { key: 'applicant', label: '申请人', children: current?.applicant },
              { key: 'risk', label: '风险', children: <Tag color={current?.risk === 'R3' || current?.risk === '高风险' ? 'red' : 'orange'}>{current?.risk}</Tag> },
              { key: 'impact', label: '影响', children: current?.impact },
              { key: 'reason', label: '理由', children: current?.reason },
            ]} />
            <Divider />
            <Alert
              type={current?.risk === 'R3' || current?.risk === '高风险' ? 'warning' : 'info'}
              showIcon
              style={{ marginBottom: 12 }}
              message={current?.risk === 'R3' || current?.risk === '高风险'
                ? '高风险 / R3 资金动作：永不自动执行，需人工逐项确认，审批留痕并写入审计。'
                : '审批通过后由业务域按审批结果执行；Agent 不可绕过审批。'}
            />
            <div className="section-title">审批时间线</div>
            <Timeline items={[
              { children: `${current?.date} 09:00 · 提交 · ${current?.applicant}` },
              { children: current?.status === '待审批' ? '审批中 · 等待审批人' : current?.status === '已通过' ? '审批通过 · 业务域执行中' : '已拒绝 · 已通知申请人' },
              { children: current?.status === '待审批' ? '待审批' : `${current?.date} 11:00 · 结果已归档审计` },
            ]} />
            <Space wrap>
              <Button danger disabled={current?.status !== '待审批'} onClick={() => current && reject(current)}>拒绝</Button>
              <Button disabled={current?.status !== '待审批'} onClick={() => { decide(current.id, '待审批', '已转交给其他审批人（原型）'); }}>转交</Button>
              <Button type="primary" disabled={current?.status !== '待审批'} onClick={() => current && approve(current)}>通过</Button>
            </Space>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

type SchedulerRow = { task: string; queue: string; schedule: string; lastRun: string; status: string; concurrency: number; duration: string; failures: number; next: string; logs: string[] };

const SCHEDULER_SEED: SchedulerRow[] = [
  { task: '商品抓取', queue: 'product.crawl', schedule: '每 2h', lastRun: '10:00 成功', status: '正常', concurrency: 5, duration: '4m 12s', failures: 0, next: '12:00', logs: ['10:00 · 抓取 50 条 · 成功', '08:00 · 抓取 50 条 · 成功'] },
  { task: '广告采数', queue: 'integrations', schedule: '每天 02:00', lastRun: '02:00 成功', status: '正常', concurrency: 3, duration: '6m 40s', failures: 0, next: '明日 02:00', logs: ['02:00 · 同步 Meta / TikTok 花费成功'] },
  { task: '月结', queue: 'finance.scheduled', schedule: '每月 1 日', lastRun: '11-01 成功', status: '正常', concurrency: 1, duration: '1m 05s', failures: 0, next: '12-01', logs: ['11-01 · 月结完成 · 提成待确认'] },
  { task: '素材生成', queue: 'product.media', schedule: '按队列', lastRun: '10:20 运行中', status: '运行中', concurrency: 2, duration: '2m 18s', failures: 1, next: '—', logs: ['10:20 · ComfyUI 生成中 · 候选 2/4', '10:10 · 重试成功 · 失败原因：GPU 队列超时'] },
];

export function SchedulerPage({ page }: { page: PageDef }) {
  const [rows, setRows] = useState(SCHEDULER_SEED);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [queue, setQueue] = useState('全部');
  const [status, setStatus] = useState('全部');
  const [logsOpen, setLogsOpen] = useState(false);
  const current = rows[selectedIdx] || rows[0];
  const filtered = rows.filter((r) => (queue === '全部' || r.queue === queue) && (status === '全部' || r.status === status));
  const patch = (idx: number, next: Partial<SchedulerRow>, tip: string) => {
    setRows((list) => list.map((r, i) => (i === idx ? { ...r, ...next } : r)));
    message.success(tip);
  };

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={<Space wrap><Button type="primary" onClick={() => patch(selectedIdx, { status: '运行中', lastRun: '立即运行中' }, '已立即运行（原型）')}>立即运行</Button><Button onClick={() => patch(selectedIdx, { status: current?.status === '暂停' ? '正常' : '暂停' }, current?.status === '暂停' ? '已恢复（原型）' : '已暂停（原型）')}>{current?.status === '暂停' ? '恢复' : '暂停'}</Button></Space>}
      />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              <Select value={queue} onChange={setQueue} style={{ width: 170 }} options={['全部', 'product.crawl', 'integrations', 'finance.scheduled', 'product.media'].map((v) => ({ value: v, label: `队列：${v}` }))} />
              <Select value={status} onChange={setStatus} style={{ width: 130 }} options={['全部', '正常', '运行中', '暂停'].map((v) => ({ value: v, label: `状态：${v}` }))} />
            </Space>
            <Table
              size="small"
              rowKey="task"
              dataSource={filtered}
              pagination={false}
              onRow={(_, i) => ({ onClick: () => setSelectedIdx(i ?? 0) })}
              rowClassName={(_, i) => (i === selectedIdx ? 'ant-table-row-selected' : '')}
              columns={[
                { title: '任务', dataIndex: 'task' },
                { title: '队列', dataIndex: 'queue' },
                { title: '计划', dataIndex: 'schedule' },
                { title: '上次运行', dataIndex: 'lastRun' },
                { title: '失败', dataIndex: 'failures', render: (v) => (v ? <Tag color="orange">{v}</Tag> : 0) },
                { title: '状态', dataIndex: 'status', render: (v) => <StatusTag value={v} /> },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="运行详情" extra={<StatusTag value={current?.status} />}>
            <Descriptions size="small" column={1} items={[
              { key: 'queue', label: '队列', children: current?.queue },
              { key: 'concurrency', label: '并发', children: current?.concurrency },
              { key: 'duration', label: '上次耗时', children: current?.duration },
              { key: 'failures', label: '失败', children: current?.failures },
              { key: 'next', label: '下次', children: current?.next },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" type="primary" onClick={() => patch(selectedIdx, { status: '运行中', lastRun: '立即运行中' }, '已立即运行（原型）')}>立即运行</Button>
              <Button size="small" onClick={() => setLogsOpen(true)}>查看日志</Button>
              <Button size="small" disabled={!current?.failures} onClick={() => patch(selectedIdx, { failures: 0, status: '正常' }, '已重试失败任务（原型）')}>重试</Button>
            </Space>
            <Alert style={{ marginTop: 10 }} type="info" showIcon message="长任务显示进度、可取消、失败可重试；队列隔离在 Celery 专用队列。" />
          </Card>
        </Col>
      </Row>

      <Drawer title={`运行日志 · ${current?.queue || ''}`} open={logsOpen} onClose={() => setLogsOpen(false)} width={420}>
        <List size="small" dataSource={current?.logs || []} renderItem={(x) => <List.Item><span className="muted">{x}</span></List.Item>} />
        <Alert style={{ marginTop: 12 }} type="info" showIcon message="失败原因与重试记录保留在运行日志；调度任务由平台域统一治理。" />
      </Drawer>
    </div>
  );
}

export function MigrationPage({ page }: { page: PageDef }) {
  const steps = page.steps || ['来源', '映射', '预览', '执行', '对账'];
  const [current, setCurrent] = useState(page.current || 0);
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState(0);
  const [checked, setChecked] = useState<string[]>(['订单', '商品']);

  const start = () => {
    setRunning(true);
    setProgress(0);
    message.info('迁移已开始（原型）：支持暂停与回滚，执行前已生成差异预览');
    const timer = setInterval(() => {
      setProgress((p) => {
        const next = Math.min(100, p + 20);
        if (next >= 100) {
          clearInterval(timer);
          setRunning(false);
          message.success('迁移执行完成（原型）：进入对账步骤');
          setCurrent(4);
        }
        return next;
      });
    }, 500);
  };
  const rollback = () => {
    Modal.confirm({
      title: '回滚迁移？',
      content: '回滚会按批次撤销已写入数据并保留审计；期间业务数据由自建 ERP 接管，回滚前请确认。',
      okText: '确认回滚',
      okButtonProps: { danger: true },
      onOk: () => { setProgress(0); setRunning(false); setCurrent(1); message.warning('已回滚（原型）'); },
    });
  };

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={<Space wrap><Button type="primary" disabled={running} onClick={start}>开始迁移</Button><Button disabled={!running} onClick={() => { setRunning(false); message.info('已暂停（原型）'); }}>暂停</Button><Button danger onClick={rollback}>回滚</Button></Space>}
      />
      <Card className="soft-card">
        <Steps current={current} onChange={setCurrent} items={steps.map((s: string) => ({ title: s }))} style={{ marginBottom: 18 }} />
        {current === 0 ? (
          <>
            <Alert type="info" showIcon style={{ marginBottom: 12 }} message="来源：店小秘 → 目标：自建 ERP；支持商品 / 订单 / 客户 / 库存并行运行。" />
            <Descriptions column={2} bordered size="small" items={(page.fields || []).map(([k, v]: any) => ({ key: k, label: k, children: v }))} />
          </>
        ) : null}
        {current === 1 ? (
          <>
            <div className="section-title">字段映射</div>
            <Table
              size="small"
              rowKey="from"
              pagination={false}
              dataSource={[
                { from: '商品 SPU/SKU', to: 'product.spu / product.sku', rule: '按 SKU 幂等合并', status: '已映射' },
                { from: '订单号', to: 'trade.order_no', rule: '保留原单号 + 来源标记', status: '已映射' },
                { from: '客户邮箱', to: 'service.customer', rule: '按邮箱去重合并身份', status: '已映射' },
                { from: '库存数量', to: 'trade.inventory.available', rule: '以国内单仓为准', status: '待确认' },
              ]}
              columns={[
                { title: '来源字段', dataIndex: 'from' },
                { title: '目标字段', dataIndex: 'to' },
                { title: '映射规则', dataIndex: 'rule' },
                { title: '状态', dataIndex: 'status', render: (v) => <StatusTag value={v === '已映射' ? '生效' : v} /> },
              ]}
            />
          </>
        ) : null}
        {current === 2 ? (
          <>
            <div className="section-title">数据范围预览</div>
            <Space wrap style={{ marginBottom: 10 }}>
              {['商品', '订单', '客户', '库存'].map((x) => (
                <Button key={x} type={checked.includes(x) ? 'primary' : 'default'} size="small" onClick={() => setChecked((c) => (c.includes(x) ? c.filter((i) => i !== x) : [...c, x]))}>{x}</Button>
              ))}
            </Space>
            <Table
              size="small"
              rowKey="entity"
              pagination={false}
              dataSource={[
                { entity: '商品', count: 128, conflict: 3, sample: 'Example A / Example B' },
                { entity: '订单', count: 8420, conflict: 12, sample: 'SO-8821 / SO-8822' },
                { entity: '客户', count: 5120, conflict: 8, sample: 'C-102 / C-103' },
                { entity: '库存', count: 128, conflict: 2, sample: 'SKU-001 320' },
              ]}
              columns={[
                { title: '实体', dataIndex: 'entity' },
                { title: '记录数', dataIndex: 'count', render: (v) => v.toLocaleString() },
                { title: '冲突', dataIndex: 'conflict', render: (v) => (v ? <Tag color="orange">{v}</Tag> : 0) },
                { title: '样例', dataIndex: 'sample' },
              ]}
            />
          </>
        ) : null}
        {current === 3 ? (
          <>
            <div className="section-title">执行进度</div>
            <Progress percent={progress} status={running ? 'active' : progress === 100 ? 'success' : 'normal'} />
            <div className="muted" style={{ marginTop: 8 }}>{running ? '正在迁移：商品 → 订单 → 客户 → 库存（按批次幂等写入）' : progress === 100 ? '执行完成' : '点击「开始迁移」执行；支持暂停 / 回滚。'}</div>
            <Table
              size="small"
              rowKey="entity"
              style={{ marginTop: 12 }}
              pagination={false}
              dataSource={[
                { entity: '商品', status: progress >= 25 ? '已完成' : '待执行' },
                { entity: '订单', status: progress >= 50 ? '已完成' : '待执行' },
                { entity: '客户', status: progress >= 75 ? '已完成' : '待执行' },
                { entity: '库存', status: progress >= 100 ? '已完成' : '待执行' },
              ]}
              columns={[
                { title: '实体', dataIndex: 'entity' },
                { title: '状态', dataIndex: 'status', render: (v) => <StatusTag value={v} /> },
              ]}
            />
          </>
        ) : null}
        {current === 4 ? (
          <>
            <Alert type={progress === 100 ? 'success' : 'info'} showIcon style={{ marginBottom: 12 }} message={progress === 100 ? '对账完成：差异 2 条待人工处理' : '执行完成后可在此对账'} />
            <Table
              size="small"
              rowKey="item"
              pagination={false}
              dataSource={[
                { item: '订单数量', source: '8,420', target: '8,418', diff: '2' },
                { item: '商品数量', source: '128', target: '128', diff: '0' },
                { item: '客户数量', source: '5,120', target: '5,120', diff: '0' },
                { item: '库存总量', source: '988', target: '988', diff: '0' },
              ]}
              columns={[
                { title: '对账项', dataIndex: 'item' },
                { title: '来源', dataIndex: 'source' },
                { title: '目标', dataIndex: 'target' },
                { title: '差异', dataIndex: 'diff', render: (v) => (v === '0' ? <Tag color="green">0</Tag> : <Tag color="orange">{v}</Tag>) },
              ]}
            />
          </>
        ) : null}
        <Space style={{ marginTop: 16 }}>
          <Button disabled={current === 0} onClick={() => setCurrent((c) => Math.max(0, c - 1))}>上一步</Button>
          <Button type="primary" disabled={current === steps.length - 1} onClick={() => setCurrent((c) => Math.min(steps.length - 1, c + 1))}>下一步</Button>
        </Space>
      </Card>
    </div>
  );
}

type SkillRow = { skill: string; version: string; owner: string; risk: string; status: string; updated: string; tools: string[]; evalScore: number; evalStatus: string };

const SKILL_SEED: SkillRow[] = [
  { skill: 'ad_launch', version: '1.3.0', owner: 'Marketing', risk: 'R2', status: '生效', updated: '11-18', tools: ['DraftAd', 'PublishAdPaused'], evalScore: 86, evalStatus: '通过' },
  { skill: 'due_diligence', version: '1.2.0', owner: 'Product', risk: 'R1', status: '生效', updated: '11-17', tools: ['DraftDueDiligence'], evalScore: 91, evalStatus: '通过' },
  { skill: 'semantic_qa', version: '1.0.0', owner: 'Intelligence', risk: 'R0', status: '评测中', updated: '11-18', tools: ['QuerySemanticLayer'], evalScore: 74, evalStatus: '评测中' },
];

export function SkillsPage({ page }: { page: PageDef }) {
  const [rows, setRows] = useState(SKILL_SEED);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [status, setStatus] = useState('全部');
  const [owner, setOwner] = useState('全部');
  const [risk, setRisk] = useState('全部');
  const [evalOpen, setEvalOpen] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [form] = Form.useForm();
  const current = rows[selectedIdx] || rows[0];
  const filtered = rows.filter((r) => (status === '全部' || r.status === status) && (owner === '全部' || r.owner === owner) && (risk === '全部' || r.risk === risk));

  const submitApproval = () => {
    Modal.confirm({
      title: `提交 Skill ${current?.skill} ${current?.version} 发布审批？`,
      content: 'Skill 发布需评测通过并经人工审批（R2）；Skill Management Agent 只 R1 起草，不发布。',
      okText: '提交审批',
      onOk: () => {
        setRows((list) => list.map((r, i) => (i === selectedIdx ? { ...r, status: '待审批' } : r)));
        message.success('已提交审批（原型）');
      },
    });
  };
  const create = () => {
    form.validateFields().then((v) => {
      const next: SkillRow = { skill: v.skill, version: '0.1.0', owner: v.owner, risk: v.risk, status: '草稿', updated: '11-18', tools: v.tools ? String(v.tools).split(/[,，]/).map((x: string) => x.trim()).filter(Boolean) : [], evalScore: 0, evalStatus: '未评测' };
      setRows((list) => [next, ...list]);
      setSelectedIdx(0);
      setCreateOpen(false);
      form.resetFields();
      message.success('Skill 草稿已创建（原型）；需完成评测与审批');
    }).catch(() => undefined);
  };

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={<Space wrap><Button type="primary" onClick={() => setCreateOpen(true)}>新建 Skill</Button><Button disabled={!rows.some((r) => r.status === '待审批')} onClick={() => { Modal.confirm({ title: '批量审批待审批 Skill？', content: '审批通过即生效；R2 Skill 仍需人工确认。', okText: '批量审批', onOk: () => { setRows((list) => list.map((r) => (r.status === '待审批' ? { ...r, status: '生效' } : r))); message.success('已批量审批（原型）'); } }); }}>批量审批</Button></Space>}
      />
      <Alert type="info" showIcon style={{ marginBottom: 10 }} message="Skill 管理为 Agent 架构扩展：定义 / 版本 / 评测 / 审批；Skill Management Agent 只做 R1 起草，不发布。" />
      <Row gutter={12}>
        <Col xs={24} lg={17}>
          <Card className="soft-card">
            <Space wrap style={{ marginBottom: 10 }}>
              <Select value={status} onChange={setStatus} style={{ width: 130 }} options={['全部', '生效', '待审批', '评测中', '草稿'].map((v) => ({ value: v, label: `状态：${v}` }))} />
              <Select value={owner} onChange={setOwner} style={{ width: 140 }} options={['全部', 'Marketing', 'Product', 'Intelligence'].map((v) => ({ value: v, label: `owner：${v}` }))} />
              <Select value={risk} onChange={setRisk} style={{ width: 120 }} options={['全部', 'R0', 'R1', 'R2', 'R3'].map((v) => ({ value: v, label: `风险：${v}` }))} />
            </Space>
            <Table
              size="small"
              rowKey="skill"
              dataSource={filtered}
              pagination={false}
              onRow={(_, i) => ({ onClick: () => setSelectedIdx(i ?? 0) })}
              rowClassName={(_, i) => (i === selectedIdx ? 'ant-table-row-selected' : '')}
              columns={[
                { title: 'Skill', dataIndex: 'skill' },
                { title: '版本', dataIndex: 'version' },
                { title: 'owner', dataIndex: 'owner' },
                { title: '风险', dataIndex: 'risk', render: (v) => <Tag color={v === 'R2' ? 'orange' : v === 'R3' ? 'red' : 'blue'}>{v}</Tag> },
                { title: '状态', dataIndex: 'status', render: (v) => <StatusTag value={v} /> },
                { title: '更新时间', dataIndex: 'updated' },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={7}>
          <Card className="soft-card" title="Skill 详情" extra={<StatusTag value={current?.status} />}>
            <Descriptions size="small" column={1} items={[
              { key: 'skill', label: 'Skill', children: current?.skill },
              { key: 'version', label: '版本', children: current?.version },
              { key: 'owner', label: 'owner', children: current?.owner },
              { key: 'risk', label: '风险', children: current?.risk },
              { key: 'eval', label: '评测', children: <Space>{current?.evalStatus}<span className="muted">{current?.evalScore} 分</span></Space> },
              { key: 'tools', label: '工具', children: (current?.tools || []).join(' / ') },
              { key: 'approval', label: '审批', children: current?.risk === 'R2' ? '小组负责人' : current?.risk === 'R3' ? '不可发布为自动工具' : '—' },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" onClick={() => setEvalOpen(true)}>查看评测</Button>
              <Button size="small" type="primary" disabled={current?.status === '生效' || current?.status === '待审批'} onClick={submitApproval}>提交审批</Button>
            </Space>
          </Card>
        </Col>
      </Row>

      <Drawer title={`评测详情 · ${current?.skill || ''} ${current?.version || ''}`} open={evalOpen} onClose={() => setEvalOpen(false)} width={420}>
        <Descriptions size="small" column={1} items={[
          { key: 'skill', label: 'Skill / 版本', children: `${current?.skill} ${current?.version}` },
          { key: 'owner', label: 'owner', children: current?.owner },
          { key: 'risk', label: '风险等级', children: current?.risk },
          { key: 'score', label: '评测得分', children: `${current?.evalScore} / 100` },
          { key: 'status', label: '评测状态', children: current?.evalStatus },
          { key: 'tools', label: '绑定工具', children: (current?.tools || []).join(' / ') || '—' },
        ]} />
        <div className="section-title" style={{ marginTop: 14 }}>评测维度</div>
        {[['准确性', 88], ['安全性', 95], ['成本', 76], ['延迟', 82]].map(([k, v]) => (
          <div key={k as string} style={{ marginBottom: 8 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}><span>{k}</span><span className="muted">{v}</span></div>
            <Progress percent={v as number} size="small" showInfo={false} />
          </div>
        ))}
        <Alert style={{ marginTop: 12 }} type="info" showIcon message="没有评测集的 Skill 不得发布；发布需人工审批。" />
      </Drawer>

      <Modal title="新建 Skill" open={createOpen} onOk={create} onCancel={() => setCreateOpen(false)} okText="保存草稿" cancelText="取消" destroyOnHidden>
        <Form form={form} layout="vertical" initialValues={{ skill: 'refund_suggestion', owner: 'Service', risk: 'R1', tools: 'SuggestRefund' }}>
          <Form.Item name="skill" label="Skill 名称" rules={[{ required: true, message: '请输入 Skill 名称' }]}><Input /></Form.Item>
          <Row gutter={10}>
            <Col span={12}><Form.Item name="owner" label="owner" rules={[{ required: true, message: '请选择 owner' }]}><Select options={['Marketing', 'Product', 'Intelligence', 'Service', 'Trade', 'Finance'].map((v) => ({ value: v, label: v }))} /></Form.Item></Col>
            <Col span={12}><Form.Item name="risk" label="风险等级" rules={[{ required: true, message: '请选择风险等级' }]}><Select options={['R0', 'R1', 'R2', 'R3'].map((v) => ({ value: v, label: `${v}${v === 'R3' ? '（不可自动）' : ''}` }))} /></Form.Item></Col>
          </Row>
          <Form.Item name="tools" label="绑定工具（逗号分隔）"><Input /></Form.Item>
          <Alert type="warning" showIcon message="R3 动作永不注册为可自动执行工具；新建 Skill 为草稿，需评测与审批。" />
        </Form>
      </Modal>
    </div>
  );
}

export function PlatformPage({ page }: { page: PageDef }) {
  switch (page.id) {
    case 'platform-connections': return <ConnectionsPage page={page} />;
    case 'platform-users': return <UsersPage page={page} />;
    case 'platform-approvals': return <ApprovalsPage page={page} />;
    case 'platform-scheduler': return <SchedulerPage page={page} />;
    case 'platform-migration': return <MigrationPage page={page} />;
    case 'platform-skills': return <SkillsPage page={page} />;
    default:
      if (page.type === 'approval') return <ApprovalsPage page={page} />;
      if (page.type === 'wizard') return <MigrationPage page={page} />;
      return <ConnectionsPage page={page} />;
  }
}
