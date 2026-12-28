import React from 'react';
import { Card, Col, Descriptions, Row, Space, Tag, Timeline, Button, message } from 'antd';
import type { PageDef } from '../types';
import { InboxPage, PageHeader, StatusTag } from '../components';

export function ServiceInboxPage({ page }: { page: PageDef }) {
  return <InboxPage page={page} />;
}

export function Customer360Page({ page }: { page: PageDef }) {
  return (
    <div>
      <PageHeader page={page} />
      <Row gutter={12}>
        <Col xs={24} lg={8}>
          <Card className="soft-card" title="客户档案">
            <div className="candidate-thumb" style={{ width: 48, height: 48, marginBottom: 8 }}>C</div>
            <b>C-102 · 王女士</b>
            <div className="muted">邮箱：wang@example.com · 站点 S01</div>
            <Descriptions style={{ marginTop: 10 }} size="small" column={1} items={[
              { key: '1', label: '身份', children: '访客 / 客户已合并' }, { key: '2', label: '订单数', children: '3' }, { key: '3', label: '累计消费', children: '$128.40' }, { key: '4', label: '黑名单', children: <Tag color="green">否</Tag> },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" onClick={() => message.info('合并身份（原型）')}>合并身份</Button>
              <Button size="small" onClick={() => message.info('加入黑名单（原型）')}>加入黑名单</Button>
              <Button size="small" onClick={() => message.info('导出（原型）')}>导出</Button>
            </Space>
          </Card>
        </Col>
        <Col xs={24} lg={16}>
          <Card className="soft-card" title="订单 / 会话 / 工单">
            <Descriptions size="small" column={2} items={[
              { key: 'o', label: '最近订单', children: 'SO-8821 · $59.98 · 待发货' }, { key: 't', label: '最近工单', children: 'TK-501 · 物流咨询 · 处理中' },
              { key: 'c', label: '最近会话', children: '售前咨询 · 2 分钟前' }, { key: 's', label: 'SLA', children: <StatusTag value="正常" /> },
            ]} />
            <Timeline style={{ marginTop: 14 }} items={[
              { children: '11-18 10:20 · 访客发起会话（售前）' }, { children: '11-18 10:24 · 客服回复 · AI 草稿已人工确认' }, { children: '11-18 10:30 · 关联订单 SO-8821 · 物流已发货' }, { children: '11-18 10:40 · 自动转入客户 360' },
            ]} />
          </Card>
        </Col>
      </Row>
    </div>
  );
}
