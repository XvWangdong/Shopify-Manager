import React, { useState } from 'react';
import {
  Alert, Button, Card, Checkbox, Col, Descriptions, Divider, Input, List, Row, Select, Space, Steps, Table, Tag, message,
} from 'antd';
import { useNavigate } from 'react-router-dom';
import type { PageDef } from '../types';
import { PageHeader, StatusTag } from '../components';

export function AdsPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [confirmed, setConfirmed] = useState(false);
  const [status, setStatus] = useState('草稿');
  const [targeting, setTargeting] = useState('US · 25–44 · 家居兴趣');
  const [budget, setBudget] = useState('$50 / 天');
  const [headline, setHeadline] = useState('Example A · 轻便耐用家用好物');
  const [body, setBody] = useState('真实场景展示，轻便耐用，高性价比。');
  const submit = () => {
    if (!confirmed) { message.warning('请先勾选人工合规确认'); return; }
    setStatus('待审批');
    message.success('已提交审批（原型）：审批通过后仅允许暂停态发布，开启需运营在平台后台手动完成');
  };
  return (
    <div>
      <PageHeader page={page} extra={<Tag color="orange">发布方式：平台域 · 暂停态</Tag>} />
      <Alert type="warning" showIcon style={{ marginBottom: 10 }} message="发布规则：广告一律以暂停态发布；审批通过后由平台域发布但保持暂停，开启必须由运营在平台后台手动完成；系统与 Agent 不可自动开启。" />
      <Card className="soft-card" style={{ marginBottom: 12 }}>
        <Steps size="small" current={2} items={[{ title: '商品与设置' }, { title: 'AI 文案 / 素材' }, { title: '合规与人工确认' }, { title: '提交审批' }, { title: '暂停态发布 / 后台开启' }]} />
      </Card>
      <Row gutter={12}>
        <Col xs={24} lg={15}>
          <Card className="soft-card" title="1 · 广告设置">
            <Row gutter={10}>
              <Col span={12}><div className="muted">引用商品</div><Select defaultValue="SPU-1001 · Example A" style={{ width: '100%' }} options={['SPU-1001 · Example A', 'SPU-1002 · Example B'].map((x) => ({ value: x, label: x }))} /></Col>
              <Col span={6}><div className="muted">平台</div><Select defaultValue="Meta" style={{ width: '100%' }} options={['Meta', 'TikTok', 'Google'].map((x) => ({ value: x, label: x }))} /></Col>
              <Col span={6}><div className="muted">广告账户</div><Select defaultValue="S01 · Meta" style={{ width: '100%' }} options={['S01 · Meta', 'S01 · TikTok'].map((x) => ({ value: x, label: x }))} /></Col>
              <Col span={8}><div className="muted">投放目标</div><Select defaultValue="转化" style={{ width: '100%' }} options={['转化', '流量', '互动'].map((x) => ({ value: x, label: x }))} /></Col>
              <Col span={8}><div className="muted">预算</div><Input value={budget} onChange={(e) => setBudget(e.target.value)} /></Col>
              <Col span={8}><div className="muted">受众</div><Input value={targeting} onChange={(e) => setTargeting(e.target.value)} /></Col>
              <Col span={12}><div className="muted">广告系列 / 广告组 / 广告维度</div><Input defaultValue="Meta·家居收纳 A 系列 / US 25–44 / A-1 信息流单图" /></Col>
              <Col span={12}><div className="muted">落地页</div><Input defaultValue="https://s01.example.com/products/example-a" /></Col>
              <Col span={12}><div className="muted">投放地域</div><Input defaultValue="US, CA, UK" /></Col>
              <Col span={12}><div className="muted">投放时段（小时）</div><Input defaultValue="11:00, 20:00" /></Col>
            </Row>
          </Card>
          <Card className="soft-card" title="2 · AI 文案与素材草稿" style={{ marginTop: 12 }} extra={<Space><Button size="small" onClick={() => message.success('已重新生成文案（原型）')}>重新生成文案</Button><Button size="small" onClick={() => navigate('/product-media-gen')}>去素材生成</Button><Button size="small" onClick={() => message.info('已引用复盘建议（原型）')}>引用复盘建议</Button></Space>}>
            <div className="muted">标题</div>
            <Input value={headline} onChange={(e) => setHeadline(e.target.value)} />
            <div className="muted" style={{ marginTop: 8 }}>正文</div>
            <Input.TextArea rows={3} value={body} onChange={(e) => setBody(e.target.value)} />
            <div className="muted" style={{ marginTop: 8 }}>CTA / 素材引用</div>
            <Input defaultValue="立即选购 · 素材：场景图 A / 细节图 B" />
          </Card>
          <Card className="soft-card" title="3 · 合规检查与人工确认" style={{ marginTop: 12 }}>
            <Space wrap>
              <Tag color="green">政策：通过</Tag><Tag color="green">禁用词：通过</Tag><Tag color="orange">素材版权：待人工确认</Tag><Tag color="green">落地页：通过</Tag><Tag color="orange">商标侵权：待确认</Tag>
            </Space>
            <Divider />
            <Checkbox checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)}>人工合规确认（未勾选不可提交审批）</Checkbox>
            <div style={{ marginTop: 12 }}>
              <Space>
                <Button onClick={() => message.success('草稿已保存（原型）')}>保存草稿</Button>
                <Button type="primary" disabled={!confirmed || status === '待审批'} onClick={submit}>提交审批</Button>
                <Button onClick={() => message.info('查看审批中心（原型）')}>查看审批中心</Button>
              </Space>
            </div>
          </Card>
        </Col>
        <Col xs={24} lg={9}>
          <Card className="soft-card" title="广告预览" extra={<Tag color="orange">发布后暂停</Tag>}>
            <div style={{ border: '1px solid var(--border)', borderRadius: 8, overflow: 'hidden' }}>
              <div style={{ height: 130, background: 'linear-gradient(135deg,#94a3b8,#475569)', display: 'flex', alignItems: 'flex-end', padding: 10, color: '#fff', fontWeight: 700 }}>Example A · 场景图</div>
              <div style={{ padding: 10 }}>
                <b>{headline}</b>
                <div className="muted" style={{ marginTop: 4 }}>{body}</div>
                <Button size="small" type="primary" style={{ marginTop: 8 }}>立即选购</Button>
              </div>
            </div>
            <Button block style={{ marginTop: 10 }} onClick={() => message.info('复制平台后台链接（原型）')}>复制平台后台链接</Button>
            <Alert type="info" showIcon style={{ marginTop: 10 }} message="系统不可自动开启广告；开启广告必须由运营在平台后台手动完成。" />
          </Card>
          <Card className="soft-card" title="审批与发布" style={{ marginTop: 12 }}>
            <Descriptions column={1} size="small" items={[
              { key: 'status', label: '发布状态', children: <StatusTag value={status} /> }, { key: 'approval', label: '审批', children: status === '待审批' ? '待审批' : '未提交' }, { key: 'mode', label: '发布方式', children: '平台域 · 暂停态' }, { key: 'rule', label: '开启方式', children: '运营在平台后台手动开启' },
            ]} />
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" onClick={() => navigate('/marketing-review')}>去复盘参考库</Button>
              <Button size="small" onClick={() => navigate('/platform-approvals')}>查看审批中心</Button>
            </Space>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

const HISTORY_ROWS = [
  { region: 'US', hour: '11:00', campaign: 'Meta·家居收纳A', adset: 'US·25–44·兴趣', ad: 'A-1 信息流单图', creative: '场景图 A', product: 'Example A', spend: 420, impressions: 12000, clicks: 520, ctr: '4.3%', conv: 22, roas: 2.60 },
  { region: 'US', hour: '20:00', campaign: 'Meta·家居收纳A', adset: 'US·25–44·兴趣', ad: 'A-2 轮播广告', creative: '细节图 B', product: 'Example A', spend: 380, impressions: 11000, clicks: 470, ctr: '4.3%', conv: 20, roas: 2.40 },
  { region: 'US', hour: '19:00', campaign: 'Meta·厨房收纳B', adset: 'US·30–50·兴趣', ad: 'B-1 信息流单图', creative: '场景图 A', product: 'Example B', spend: 520, impressions: 13500, clicks: 420, ctr: '3.1%', conv: 16, roas: 1.80 },
  { region: 'CA', hour: '03:00', campaign: 'Meta·厨房收纳B', adset: 'CA·30–50·相似', ad: 'B-3 视频 15s', creative: '细节图 B', product: 'Example B', spend: 110, impressions: 3000, clicks: 70, ctr: '2.3%', conv: 2, roas: 0.90 },
];

export function ReviewPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [selected, setSelected] = useState<any>(HISTORY_ROWS[0]);
  const spend = HISTORY_ROWS.reduce((s, r) => s + r.spend, 0);
  const conv = HISTORY_ROWS.reduce((s, r) => s + r.conv, 0);
  const avgRoas = (spend / Math.max(conv, 1)).toFixed(2);
  return (
    <div>
      <PageHeader page={page} extra={<Space wrap><Button onClick={() => message.success('已同步历史数据（原型）')}>同步历史数据</Button><Button onClick={() => message.info('已导出当前筛选（原型）')}>导出当前筛选</Button><Button type="primary" onClick={() => { message.success('已复制筛选结果到广告发布草稿（原型）'); navigate('/marketing-ads'); }}>复制筛选结果到广告发布</Button></Space>} />
      <Alert type="info" showIcon style={{ marginBottom: 10 }} message="按地域 / 小时 / 广告系列 / 广告组 / 广告维度 / 广告素材 / 商品维度看历史表现；筛选后复制到广告发布草稿。" />
      <Row gutter={10} style={{ marginBottom: 12 }}>
        {[['筛选花费', `$${spend}`], ['展示', '39,500'], ['点击率', '3.7%'], ['转化', String(conv)], ['加权 ROAS', avgRoas]].map(([k, v]) => <Col key={k} xs={12} md={4}><Card size="small" className="kpi-card"><div className="muted">{k}</div><div style={{ fontSize: 18, fontWeight: 700 }}>{v}</div></Card></Col>)}
      </Row>
      <Row gutter={12}>
        <Col xs={24} lg={16}>
          <Card className="soft-card" title="广告历史表现（一张表）">
            <Space wrap style={{ marginBottom: 10 }}>
              <Input.Search placeholder="搜索系列 / 广告组 / 广告 / 素材 / 商品" style={{ width: 230 }} />
              <Select defaultValue="平台：全部" style={{ width: 120 }} options={['平台：全部', 'Meta', 'TikTok', 'Google'].map((x) => ({ value: x, label: x }))} />
              <Select defaultValue="地域：全部" style={{ width: 120 }} options={['地域：全部', 'US', 'CA', 'UK', 'AU'].map((x) => ({ value: x, label: x }))} />
              <Select defaultValue="小时：全部" style={{ width: 120 }} options={['小时：全部', '00–06', '11:00', '19:00', '20:00'].map((x) => ({ value: x, label: x }))} />
            </Space>
            <Table
              size="small" rowKey={(r) => `${r.region}-${r.hour}-${r.ad}`} dataSource={HISTORY_ROWS} pagination={false}
              onRow={(r) => ({ onClick: () => setSelected(r) })}
              columns={[
                { title: '地域', dataIndex: 'region' }, { title: '小时', dataIndex: 'hour' }, { title: '广告系列', dataIndex: 'campaign' }, { title: '广告组', dataIndex: 'adset' }, { title: '广告维度', dataIndex: 'ad' }, { title: '素材', dataIndex: 'creative' }, { title: '商品', dataIndex: 'product' },
                { title: '花费', dataIndex: 'spend', render: (v) => `$${v}` }, { title: '曝光', dataIndex: 'impressions', render: (v) => v.toLocaleString() }, { title: '点击/CTR', render: (_, r) => `${r.clicks} / ${r.ctr}` }, { title: '转化', dataIndex: 'conv' }, { title: 'ROAS', dataIndex: 'roas', render: (v) => <Tag color={v >= 2 ? 'green' : v >= 1.5 ? 'blue' : 'orange'}>{v}</Tag> },
                { title: '操作', key: 'op', render: (_, r) => <Button type="link" size="small" onClick={(e) => { e.stopPropagation(); setSelected(r); message.success('已复制到发布草稿（原型）'); }}>复制到发布</Button> },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={8}>
          <Card className="soft-card ai-card" title="AI 历史表现建议" extra={<Tag color="blue">Marketing Agent</Tag>}>
            <div>加权 ROAS {avgRoas}；最佳地域 US，风险地域 CA；高峰小时 11:00 / 19:00，低效小时 03:00。</div>
            <div className="muted" style={{ marginTop: 6 }}>仅建议，不自动修改投放；人工确认后发布。样本期近 7 天，平台回传 + 站内归因。</div>
            <Space wrap style={{ marginTop: 10 }}>
              <Button size="small" onClick={() => navigate('/marketing-ads')}>复制到广告发布</Button>
              <Button size="small" onClick={() => message.info('已加入参考库（原型）')}>加入参考库</Button>
            </Space>
          </Card>
          <Card className="soft-card" title="当前选中记录" style={{ marginTop: 12 }}>
            <Descriptions size="small" column={1} items={[
              { key: 'region', label: '地域 / 小时', children: `${selected.region} / ${selected.hour}` }, { key: 'campaign', label: '广告系列', children: selected.campaign }, { key: 'ad', label: '广告', children: selected.ad }, { key: 'roas', label: 'ROAS', children: selected.roas },
            ]} />
          </Card>
        </Col>
      </Row>
    </div>
  );
}

const EMAILS = [
  { id: 'EM-001', name: '黑五预热', site: 'S01', sender: 'mail.s01.com', status: '已发送', delivered: '98.2%', complaints: '0.1%' },
  { id: 'EM-002', name: '新品通知', site: 'S02', sender: 'mail.s02.com', status: '待审批', delivered: '—', complaints: '—' },
  { id: 'EM-003', name: '复购提醒', site: 'S01', sender: 'mail.s01.com', status: '草稿', delivered: '—', complaints: '—' },
];

export function EmailPage({ page }: { page: PageDef }) {
  const [selected, setSelected] = useState<any>(EMAILS[1]);
  return (
    <div>
      <PageHeader page={page} />
      <Alert type="info" showIcon style={{ marginBottom: 10 }} message="发送门禁：按店铺维护发件身份 + SPF/DKIM/DMARC；退订/抑制名单/频控；审批通过后才由平台域发信。" />
      <Row gutter={12}>
        <Col xs={24} lg={14}>
          <Card className="soft-card" title="邮件活动列表">
            <Space wrap style={{ marginBottom: 10 }}>
              <Select defaultValue="状态：全部" style={{ width: 120 }} options={['状态：全部', '已发送', '待审批', '草稿'].map((x) => ({ value: x, label: x }))} />
              <Select defaultValue="店铺：全部" style={{ width: 120 }} options={['店铺：全部', 'S01', 'S02'].map((x) => ({ value: x, label: x }))} />
              <Button size="small" onClick={() => message.info('退订 / 抑制名单（原型）')}>退订 / 抑制名单</Button>
            </Space>
            <Table size="small" rowKey="id" dataSource={EMAILS} pagination={false} onRow={(r) => ({ onClick: () => setSelected(r) })} columns={[
              { title: '活动', dataIndex: 'name', render: (v, r) => <span><b>{v}</b><div className="muted">{r.id} · {r.site} · {r.sender}</div></span> },
              { title: '状态', dataIndex: 'status', render: (v) => <StatusTag value={v} /> },
              { title: '送达率', dataIndex: 'delivered' }, { title: '投诉', dataIndex: 'complaints' },
              { title: '操作', key: 'op', render: (_, r) => <Button type="link" size="small" onClick={() => setSelected(r)}>查看</Button> },
            ]} />
          </Card>
        </Col>
        <Col xs={24} lg={10}>
          <Card className="soft-card" title="发送前检查" extra={<StatusTag value={selected.status} />}>
            <Space direction="vertical">
              <div><Tag color="green">✓</Tag> 发件域名认证（SPF / DKIM / DMARC）</div>
              <div><Tag color="green">✓</Tag> 退订 / 抑制名单</div>
              <div><Tag color="green">✓</Tag> 发送频控 / 窗口</div>
              <div><Tag color="green">✓</Tag> 模板 / 主题</div>
              <div><Tag color={selected.status === '待审批' ? 'orange' : 'green'}>•</Tag> 审批</div>
            </Space>
            <Space wrap style={{ marginTop: 12 }}>
              <Button type="primary" onClick={() => message.success('已提交审批（原型）；通过后由平台域发信')}>提交审批</Button>
              <Button onClick={() => message.info('查看审批单（原型）')}>查看审批单</Button>
              <Button onClick={() => message.info('发送预览（原型）')}>发送预览</Button>
            </Space>
          </Card>
          <Card className="soft-card" title="邮件预览" style={{ marginTop: 12 }}>
            <div style={{ border: '1px solid var(--border)', borderRadius: 8, overflow: 'hidden' }}>
              <div style={{ height: 70, background: 'linear-gradient(135deg,#c084fc,#7c3aed)', color: '#fff', display: 'flex', alignItems: 'flex-end', padding: 10, fontWeight: 700 }}>{selected.name}</div>
              <div style={{ padding: 10 }}><b>主题：{selected.name} · 限时优惠</b><div className="muted" style={{ marginTop: 4 }}>发件人：{selected.site} · {selected.sender}</div><div className="muted">模板变量与退订链接由平台域渲染。</div></div>
            </div>
          </Card>
        </Col>
      </Row>
    </div>
  );
}
