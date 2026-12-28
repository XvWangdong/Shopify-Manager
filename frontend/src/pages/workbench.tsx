import React, { useState } from 'react';
import {
  Alert, Button, Card, Col, Descriptions, List, Progress, Row, Space, Statistic, Table, Tag, message,
} from 'antd';
import { useNavigate } from 'react-router-dom';
import type { PageDef } from '../types';
import { PageHeader, StatusTag } from '../components';

const TREND = [
  { day: '11-12', gmv: 96, orders: 1420 },
  { day: '11-13', gmv: 104, orders: 1510 },
  { day: '11-14', gmv: 112, orders: 1608 },
  { day: '11-15', gmv: 108, orders: 1552 },
  { day: '11-16', gmv: 121, orders: 1740 },
  { day: '11-17', gmv: 119, orders: 1706 },
  { day: '11-18', gmv: 128, orders: 1842 },
];

const TODO_LINK: Record<string, string> = {
  '商品 / 商品候选库': '/product-candidates',
  '营销 / 广告': '/marketing-ads',
  '客服 / 会话': '/service-inbox',
  '商品 / 商品抓取动作': '/product-discovery',
};

export function WorkbenchPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [doneTodo, setDoneTodo] = useState<string[]>([]);
  const maxGmv = Math.max(...TREND.map((t) => t.gmv));
  const todo = (page.todo || []).filter((t: any[]) => !doneTodo.includes(t[1]));

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={
          <Space wrap>
            <Button type="primary" onClick={() => navigate('/product-discovery')}>抓取商品</Button>
            <Button onClick={() => navigate('/marketing-ads')}>生成广告</Button>
          </Space>
        }
      />
      <Row gutter={12} style={{ marginBottom: 12 }}>
        {(page.kpis || []).map(([title, value, delta]: any) => (
          <Col key={title} xs={12} md={8} xl={Math.max(4, Math.floor(24 / Math.max(1, (page.kpis || []).length)))}>
            <Card className="soft-card kpi-card">
              <Statistic title={title} value={value} suffix={<span className="delta">{delta}</span>} />
            </Card>
          </Col>
        ))}
      </Row>

      <Row gutter={12}>
        <Col xs={24} lg={16}>
          <Card className="soft-card" title="站点表现" extra={<Button type="link" size="small" onClick={() => navigate('/data-dashboard')}>经营看板</Button>}>
            <Table
              size="small"
              rowKey={(r: any) => JSON.stringify(r)}
              dataSource={page.rows || []}
              pagination={false}
              columns={(page.columns || []).map((c: string, idx: number) => ({
                title: c,
                dataIndex: idx,
                key: String(idx),
                render: (v: any) => (['正常', '关注', '异常'].includes(v) ? <StatusTag value={v} /> : v),
              }))}
            />
          </Card>
          <Card className="soft-card" title="近 7 天 GMV 趋势" style={{ marginTop: 12 }}>
            <div style={{ display: 'flex', alignItems: 'flex-end', gap: 14, height: 150, padding: '6px 4px 0' }}>
              {TREND.map((t) => (
                <div key={t.day} style={{ flex: 1, textAlign: 'center' }}>
                  <div className="muted" style={{ marginBottom: 4 }}>${t.gmv}k</div>
                  <div
                    title={`${t.day} GMV $${t.gmv}k · 订单 ${t.orders}`}
                    style={{
                      height: `${Math.round((t.gmv / maxGmv) * 100)}px`,
                      borderRadius: '6px 6px 0 0',
                      background: t.day === '11-18' ? 'linear-gradient(180deg,#60a5fa,#2f6bff)' : '#dbe7ff',
                      transition: 'height .2s ease',
                    }}
                  />
                  <div className="muted" style={{ marginTop: 6 }}>{t.day}</div>
                </div>
              ))}
            </div>
          </Card>
        </Col>

        <Col xs={24} lg={8}>
          <Card className="soft-card" title={`待办与提醒${todo.length ? `（${todo.length}）` : ''}`}>
            <List
              size="small"
              dataSource={todo}
              locale={{ emptyText: '今日待办已全部处理' }}
              renderItem={(item: any) => (
                <List.Item
                  actions={[
                    <Button
                      key="go"
                      type="link"
                      size="small"
                      onClick={() => navigate(TODO_LINK[item[2]] || '/workbench')}
                    >
                      处理
                    </Button>,
                    <Button
                      key="done"
                      type="link"
                      size="small"
                      onClick={() => { setDoneTodo((d) => [...d, item[1]]); message.success('已标记处理（原型）'); }}
                    >
                      完成
                    </Button>,
                  ]}
                >
                  <div style={{ width: '100%' }}>
                    <Space><StatusTag value={item[0]} /><b>{item[1]}</b></Space>
                    <div className="muted" style={{ marginTop: 4 }}>{item[2]}</div>
                  </div>
                </List.Item>
              )}
            />
          </Card>

          <Card className="soft-card ai-card" title="Agent 今日建议" style={{ marginTop: 12 }} extra={<Tag color="blue">主 Agent</Tag>}>
            <Alert
              type="warning"
              showIcon
              style={{ marginBottom: 10 }}
              message="S03 库存预警 1 个 SKU，建议提交采购审批（需人工确认）。"
            />
            <Descriptions size="small" column={1} items={[
              { key: 'a', label: '待确认', children: '3 个候选商品字段置信度低于 80%' },
              { key: 'b', label: '待审批', children: '2 个广告暂停态发布' },
              { key: 'c', label: '超 SLA', children: '5 个客服会话超时' },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" onClick={() => navigate('/platform-approvals')}>去审批中心</Button>
              <Button size="small" onClick={() => navigate('/product-candidates')}>复核候选</Button>
              <Button size="small" onClick={() => message.info('已忽略本次建议（原型）')}>忽略</Button>
            </Space>
            <Progress percent={68} size="small" style={{ marginTop: 12 }} format={(p) => `今日任务完成 ${p}%`} />
          </Card>

          <Card className="soft-card" title="快捷入口" style={{ marginTop: 12 }}>
            <Space wrap>
              <Button size="small" onClick={() => navigate('/trade-orders')}>订单</Button>
              <Button size="small" onClick={() => navigate('/trade-inventory')}>库存</Button>
              <Button size="small" onClick={() => navigate('/finance-profit')}>利润</Button>
              <Button size="small" onClick={() => navigate('/data-semantic')}>语义问答</Button>
              <Button size="small" onClick={() => navigate('/agent-copilot')}>Agent 副驾驶</Button>
            </Space>
          </Card>
        </Col>
      </Row>
    </div>
  );
}
