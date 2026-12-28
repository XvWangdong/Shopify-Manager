import React, { useState } from 'react';
import {
  Alert, Button, Card, Col, Descriptions, Divider, Input, List, Row, Select, Space, Steps, Tag, Timeline, message,
} from 'antd';
import { useNavigate } from 'react-router-dom';
import type { PageDef } from '../types';
import { PageHeader, StatusTag } from '../components';

const AGENTS = [
  { value: 'auto', label: '自动：主 Agent（跨域）' },
  { value: 'main', label: '主 Agent（跨域）' },
  { value: 'product', label: 'Product Agent' },
  { value: 'marketing', label: 'Marketing Agent' },
  { value: 'trade', label: 'Trade Agent' },
  { value: 'service', label: 'Service Agent' },
  { value: 'finance', label: 'Finance Agent' },
  { value: 'intelligence', label: 'Intelligence Agent' },
];

const AGENT_LABEL: Record<string, string> = Object.fromEntries(AGENTS.map((a) => [a.value, a.label]));

type ChatItem = { from: 'user' | 'bot'; text: string };

const INITIAL_MESSAGES: ChatItem[] = [
  { from: 'user', text: '把这个商品做尽调并上架到 S01' },
  { from: 'bot', text: '已路由到 Product Agent（direct）。\n1. 尽调：建议售价 $21.99，风险低，置信度 0.82\n2. 详情页：已生成草稿，需确认\n3. 上架：需要审批' },
];

export function AgentPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [agent, setAgent] = useState('auto');
  const [chips, setChips] = useState<string[]>(['商品 P123', '站点 S01', '来源：Agent 副驾驶']);
  const [messages, setMessages] = useState<ChatItem[]>(INITIAL_MESSAGES);
  const [input, setInput] = useState('');
  const [taskStatus, setTaskStatus] = useState<Record<string, string>>({
    '尽调完成': '已完成',
    '详情页草稿': '待确认',
    '上架审批': '待审批',
  });
  const [approvalStatus, setApprovalStatus] = useState('待提交');

  const routeLabel = agent === 'main' ? '主 Agent（跨域）' : agent === 'auto' ? 'Product Agent' : AGENT_LABEL[agent];

  const send = () => {
    const q = input.trim();
    if (!q) return;
    setInput('');
    setMessages((m) => [...m, { from: 'user', text: q }, {
      from: 'bot',
      text: `已路由到 ${routeLabel}（${agent === 'auto' ? 'auto / direct' : 'direct'}）。这是原型 Agent 回复：只提供建议 / 草稿，不自动上线、不自动开启广告、不自动退款；高风险动作需人工审批。`,
    }]);
  };

  const reset = () => {
    setMessages(INITIAL_MESSAGES);
    setTaskStatus({ '尽调完成': '已完成', '详情页草稿': '待确认', '上架审批': '待审批' });
    setApprovalStatus('待提交');
    setInput('');
    message.success('已开启新会话（原型）');
  };

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={
          <Space wrap>
            <Select value={agent} onChange={setAgent} style={{ width: 210 }} options={AGENTS} />
            <Button onClick={reset}>新会话</Button>
          </Space>
        }
      />
      <Alert type="info" showIcon style={{ marginBottom: 10 }} message="人机门禁：AI 只做建议与草稿；审批 / 开启 / 资金动作由人完成。切换 Agent 不丢上下文；高风险动作内嵌审批条，不跳页。" />

      <Row gutter={12}>
        <Col xs={24} lg={16}>
          <Card className="soft-card" title="会话" extra={<Tag color="blue">路由：{routeLabel}</Tag>}>
            <div className="agent-ctx" style={{ marginBottom: 10 }}>
              {chips.map((c) => (
                <Tag key={c} closable onClose={() => setChips((list) => list.filter((x) => x !== c))} color={c.includes('站点') ? 'green' : 'blue'}>{c}</Tag>
              ))}
              {!chips.length ? <span className="muted">未附带上下文芯片</span> : null}
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, minHeight: 260 }}>
              {messages.map((m, i) => (
                <div
                  key={i}
                  className={`agent-msg ${m.from === 'user' ? 'user' : ''}`}
                  style={{ alignSelf: m.from === 'user' ? 'flex-end' : 'flex-start', maxWidth: '86%', whiteSpace: 'pre-line' }}
                >
                  {m.text}
                </div>
              ))}
            </div>
            <Divider style={{ margin: '12px 0' }} />
            <Space.Compact style={{ width: '100%' }}>
              <Input value={input} onChange={(e) => setInput(e.target.value)} onPressEnter={send} placeholder="输入消息，如：把草稿提交上架审批…" />
              <Button type="primary" onClick={send}>发送</Button>
            </Space.Compact>
            <div className="muted" style={{ marginTop: 6 }}>上下文：商品 P123 · 站点 S01 · 来源 {page.name}；切换 Agent 保留会话状态。</div>
          </Card>
        </Col>

        <Col xs={24} lg={8}>
          <Card className="soft-card" title="任务卡" extra={<Tag color="orange">3/4 步骤</Tag>}>
            <Steps direction="vertical" size="small" current={2} items={[
              { title: '尽调', description: '已完成 · 建议售价 $21.99 · 置信度 0.82' },
              { title: '详情页', description: '草稿已生成 · 需人工确认' },
              { title: '上架', description: '需要审批 · 审批通过后暂停态发布' },
              { title: '发布', description: '等待审批结果' },
            ]} />
            <Space wrap style={{ marginTop: 8 }}>
              <Button size="small" onClick={() => message.info('查看依据（原型）：同类均价 / 历史 ROAS / 毛利 · 置信度 0.82')}>查看依据</Button>
              <Button size="small" onClick={() => { setTaskStatus((s) => ({ ...s, '详情页草稿': '待确认' })); message.info('详情页草稿已打开确认（原型）'); }}>确认详情页</Button>
              <Button size="small" disabled={taskStatus['上架审批'] !== '待审批'} onClick={() => { setApprovalStatus('待审批'); message.success('已提交上架审批（原型）'); }}>提交上架审批</Button>
            </Space>
          </Card>

          <Card className="soft-card" title="内嵌审批卡" style={{ marginTop: 12 }} extra={<StatusTag value={approvalStatus === '待提交' ? '未提交' : approvalStatus} />}>
            <Descriptions size="small" column={1} items={[
              { key: 'obj', label: '对象', children: '上架 Example A → S01' },
              { key: 'risk', label: '风险', children: <Tag color="orange">R2 受控外部写</Tag> },
              { key: 'effect', label: '影响', children: '仅在 S01 创建 Listing；不自动开启广告' },
              { key: 'approver', label: '审批人', children: '小组负责人' },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" onClick={() => { setApprovalStatus('待审批'); message.success('已提交审批（原型）'); }}>提交审批</Button>
              <Button size="small" onClick={() => { setApprovalStatus('已通过'); setTaskStatus((s) => ({ ...s, '上架审批': '已完成' })); message.success('审批通过（原型）'); }}>审批通过</Button>
              <Button size="small" danger onClick={() => { setApprovalStatus('已拒绝'); setTaskStatus((s) => ({ ...s, '上架审批': '已拒绝' })); message.warning('已拒绝（原型）'); }}>拒绝</Button>
            </Space>
            <div className="muted" style={{ marginTop: 8 }}>系统与 Agent 不可绕过审批；R3 资金动作永不自动执行。</div>
          </Card>

          <Card className="soft-card" title="上下文与快捷入口" style={{ marginTop: 12 }}>
            <List size="small" dataSource={[
              ['商品', 'P123 · Example A', '/product-detail'],
              ['尽调', 'DD-2001 · 草稿', '/product-due-diligence'],
              ['订单', 'SO-8821 · 待发货', '/trade-orders'],
            ]} renderItem={(x) => (
              <List.Item actions={[<Button key="go" type="link" size="small" onClick={() => navigate(x[2])}>打开</Button>]}>
                <span><b>{x[0]}</b> <span className="muted">{x[1]}</span></span>
              </List.Item>
            )} />
            <Space wrap style={{ marginTop: 6 }}>
              <Button size="small" onClick={() => navigate('/data-semantic')}>语义问答</Button>
              <Button size="small" onClick={() => navigate('/platform-approvals')}>审批中心</Button>
              <Button size="small" onClick={() => navigate('/platform-skills')}>Skill 管理</Button>
            </Space>
            <Timeline style={{ marginTop: 12 }} items={[
              { children: '10:20 · 会话创建 · 路由 Product Agent（direct）' },
              { children: '10:21 · 尽调建议生成 · 置信度 0.82' },
              { children: '10:22 · 详情页草稿生成 · 待确认' },
              { children: approvalStatus === '待提交' ? '10:23 · 等待提交上架审批' : `10:23 · 上架审批 ${approvalStatus}` },
            ]} />
          </Card>
        </Col>
      </Row>
    </div>
  );
}
