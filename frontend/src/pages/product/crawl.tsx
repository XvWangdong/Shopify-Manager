import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Alert, Button, Card, Col, Divider, Input, InputNumber, List, Progress, Radio, Row, Select, Space, Steps, Table, Tag, message } from 'antd';
import { UploadOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import type { PageDef } from '../../types';
import { PageHeader } from '../../components';
import {
  cancelCrawlTask,
  confirmCrawlTask,
  createCrawlTask,
  createCrawlTemplate,
  deleteCrawlTemplate,
  discardCrawlTask,
  errorMessage,
  getCrawlPreview,
  getCrawlTask,
  listCrawlTasks,
  listCrawlTemplates,
  type CrawlPreviewItem,
  type CrawlTask,
  type CrawlTemplate,
} from '../../api/product';
import { ErrorAlert, ProductStatusTag, StoreSelect, formatTime, pageItems, sourceLabel, useAsync } from './common';

const SOURCE_OPTIONS = [
  { value: 'meta_ad_library', label: 'Meta 广告库' },
  { value: 'sellersprite', label: '卖家精灵' },
  { value: 'single_url', label: '单链接' },
  { value: 'competitor_list_page', label: '竞品列表页' },
];

const TERMINAL = new Set(['succeeded', 'failed', 'cancelled']);
const READY_STAGES = new Set(['preview_ready', 'awaiting_confirm', 'completed']);

export function SelectionCrawlPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [sourceType, setSourceType] = useState('meta_ad_library');
  const [keyword, setKeyword] = useState('protein powder');
  const [country, setCountry] = useState('US');
  const [activeDays, setActiveDays] = useState(14);
  const [category, setCategory] = useState('');
  const [urlsText, setUrlsText] = useState('https://example.com/product/1');
  const [maxItems, setMaxItems] = useState(50);
  const [dedupeScope, setDedupeScope] = useState('candidate_pool_and_batch');
  const [threshold, setThreshold] = useState(0.8);
  const [duplicatePolicy, setDuplicatePolicy] = useState('skip');
  const [targetStoreId, setTargetStoreId] = useState<string | undefined>();
  const [templateName, setTemplateName] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [task, setTask] = useState<CrawlTask | null>(null);
  const [taskError, setTaskError] = useState<unknown>(null);
  const [preview, setPreview] = useState<CrawlPreviewItem[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const previewTaskRef = useRef<string | null>(null);

  const tasksState = useAsync(() => listCrawlTasks({ page_size: 10 }), []);
  const templatesState = useAsync(() => listCrawlTemplates({ page_size: 20 }), []);

  const query = useMemo(() => {
    if (sourceType === 'single_url' || sourceType === 'competitor_list_page') {
      return { urls: urlsText.split(/\s+/).map((x) => x.trim()).filter(Boolean) };
    }
    if (sourceType === 'meta_ad_library') {
      return {
        keyword: keyword.trim(),
        country,
        language: 'en',
        active_days_min: activeDays,
        creative_type: 'all',
        sort: 'hot',
      };
    }
    return {
      keyword: keyword.trim() || undefined,
      category: category.trim() || undefined,
      monthly_sales_min: 300,
      bsr_max: 5000,
    };
  }, [sourceType, keyword, country, activeDays, category, urlsText]);

  const currentTaskId = task ? task.task_id || task.id : null;
  const taskFinished = !!task && (TERMINAL.has(String(task.status)) || READY_STAGES.has(String(task.stage)));

  useEffect(() => {
    const id = currentTaskId;
    if (!id) return undefined;
    if (taskFinished) {
      if (previewTaskRef.current === id) return undefined;
      previewTaskRef.current = id;
      getCrawlPreview(id, { page_size: 50 })
        .then((data) => {
          const items = pageItems(data);
          setPreview(items);
          setSelectedIds(items.filter((item) => item.decision !== 'skip').map((item) => item.id));
        })
        .catch((err) => setTaskError(err));
      return undefined;
    }
    const timer = window.setTimeout(() => {
      getCrawlTask(id)
        .then((next) => setTask(next))
        .catch((err) => setTaskError(err));
    }, 1000);
    return () => window.clearTimeout(timer);
  }, [currentTaskId, taskFinished]);

  const buildPayload = (extra: Record<string, any> = {}) => ({
    source_type: sourceType,
    query,
    max_items: maxItems,
    dedupe_scope: dedupeScope,
    low_confidence_threshold: threshold,
    duplicate_policy: duplicatePolicy,
    target_store_id: targetStoreId || null,
    ...extra,
  });

  const startCrawl = async () => {
    setSubmitting(true);
    setTaskError(null);
    setPreview([]);
    setSelectedIds([]);
    previewTaskRef.current = null;
    try {
      const created = await createCrawlTask(buildPayload());
      const id = created.task_id || created.id;
      setTask(created);
      tasksState.reload();
      message.success('抓取任务已创建，正在生成预览');
      if (id) {
        getCrawlTask(id).then(setTask).catch(() => undefined);
      }
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const saveTemplate = async () => {
    const name = templateName.trim() || `${sourceLabel(sourceType)} 模板`;
    try {
      await createCrawlTemplate({
        name,
        source_type: sourceType,
        query,
        max_items: maxItems,
        dedupe_scope: dedupeScope,
        low_confidence_threshold: threshold,
        duplicate_policy: duplicatePolicy,
        target_store_id: targetStoreId || null,
      });
      message.success('模板已保存');
      setTemplateName('');
      templatesState.reload();
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const confirmSelected = async () => {
    if (!currentTaskId) return;
    if (!selectedIds.length) {
      message.warning('请至少选择一条预览结果');
      return;
    }
    try {
      const result = await confirmCrawlTask(currentTaskId, { preview_item_ids: selectedIds });
      message.success(`已确认入库：导入 ${result.imported_count || 0}，待确认 ${result.needs_review_count || 0}，跳过重复 ${result.skipped_duplicate_count || 0}`);
      tasksState.reload();
      navigate('/product-candidates');
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const discard = async () => {
    if (!currentTaskId) return;
    try {
      const updated = await discardCrawlTask(currentTaskId);
      setTask(updated);
      setPreview([]);
      setSelectedIds([]);
      message.success('已放弃本次预览结果');
      tasksState.reload();
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const cancelRunning = async () => {
    if (!currentTaskId) return;
    try {
      const updated = await cancelCrawlTask(currentTaskId);
      setTask(updated);
      message.success('任务已取消');
      tasksState.reload();
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const loadTask = async (item: CrawlTask) => {
    previewTaskRef.current = null;
    setTaskError(null);
    setPreview([]);
    setSelectedIds([]);
    setTask(item);
    try {
      const full = await getCrawlTask(item.task_id || item.id);
      setTask(full);
    } catch (err) {
      setTaskError(err);
    }
  };

  const deleteTemplate = async (id: string) => {
    try {
      await deleteCrawlTemplate(id);
      message.success('模板已删除');
      templatesState.reload();
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const tasks = pageItems(tasksState.data);
  const templates = pageItems(templatesState.data);
  const steps = (task?.steps || []).map((step: any) => ({
    title: step.label || step.stage,
    description: step.status === 'done' ? '已完成' : step.status === 'running' ? '进行中' : step.status === 'failed' ? '失败' : '等待中',
  }));
  const stats = task?.stats || {};

  return (
    <div>
      <PageHeader page={page} />
      <Row gutter={12}>
        <Col xs={24} lg={15}>
          <Card
            className="soft-card"
            title={`${sourceLabel(sourceType)} · 采集条件`}
            extra={task ? <ProductStatusTag status={task.status} /> : <Tag>未开始</Tag>}
          >
            <Alert type="info" showIcon message="先预览再入库；抓取结果只写入候选库，不直达公司商品。" style={{ marginBottom: 10 }} />
            <Space wrap style={{ marginBottom: 12 }}>
              <Radio.Group
                value={sourceType}
                onChange={(e) => setSourceType(e.target.value)}
                options={SOURCE_OPTIONS}
                optionType="button"
              />
            </Space>
            {sourceType === 'meta_ad_library' ? (
              <Row gutter={10}>
                <Col span={12}><div className="muted">关键词</div><Input value={keyword} onChange={(e) => setKeyword(e.target.value)} placeholder="protein powder" /></Col>
                <Col span={6}>
                  <div className="muted">国家</div>
                  <Select value={country} onChange={setCountry} style={{ width: '100%' }} options={['US', 'UK', 'CA', 'AU'].map((x) => ({ value: x, label: x }))} />
                </Col>
                <Col span={6}>
                  <div className="muted">在投天数</div>
                  <Select value={activeDays} onChange={setActiveDays} style={{ width: '100%' }} options={[7, 14, 30].map((x) => ({ value: x, label: `≥${x} 天` }))} />
                </Col>
              </Row>
            ) : sourceType === 'sellersprite' ? (
              <Row gutter={10}>
                <Col span={12}><div className="muted">关键词</div><Input value={keyword} onChange={(e) => setKeyword(e.target.value)} placeholder="kitchen organizer" /></Col>
                <Col span={12}><div className="muted">类目（与关键词至少填一个）</div><Input value={category} onChange={(e) => setCategory(e.target.value)} placeholder="Home & Kitchen" /></Col>
              </Row>
            ) : (
              <Row gutter={10}>
                <Col span={24}>
                  <div className="muted">{sourceType === 'single_url' ? '商品链接（每行一个，可批量）' : '竞品列表页 URL（每行一个，可批量）'}</div>
                  <Input.TextArea rows={3} value={urlsText} onChange={(e) => setUrlsText(e.target.value)} />
                </Col>
              </Row>
            )}
            <Divider />
            <Row gutter={10}>
              <Col span={6}><div className="muted">抓取数量上限</div><InputNumber value={maxItems} min={1} max={2000} onChange={(v) => setMaxItems(Number(v || 50))} style={{ width: '100%' }} /></Col>
              <Col span={7}>
                <div className="muted">去重范围</div>
                <Select value={dedupeScope} onChange={setDedupeScope} style={{ width: '100%' }} options={[
                  { value: 'candidate_pool_and_batch', label: '候选库 + 本次' },
                  { value: 'batch_only', label: '仅本次' },
                ]} />
              </Col>
              <Col span={5}><div className="muted">低置信度阈值</div><InputNumber value={threshold} min={0} max={1} step={0.05} onChange={(v) => setThreshold(Number(v ?? 0.8))} style={{ width: '100%' }} /></Col>
              <Col span={6}><div className="muted">重复处理</div><Select value={duplicatePolicy} onChange={setDuplicatePolicy} style={{ width: '100%' }} options={[{ value: 'skip', label: '跳过' }]} /></Col>
              <Col span={8}><div className="muted">目标站点（可选）</div><StoreSelect value={targetStoreId} onChange={setTargetStoreId} placeholder="不限站点" /></Col>
              <Col span={16}><div className="muted">模板名称（保存模板用）</div><Input value={templateName} onChange={(e) => setTemplateName(e.target.value)} placeholder="例如：Meta · protein powder" /></Col>
            </Row>
            <Space wrap style={{ marginTop: 14 }}>
              <Button type="primary" loading={submitting} onClick={startCrawl}>开始抓取并预览</Button>
              <Button onClick={saveTemplate}>保存模板</Button>
              <Button icon={<UploadOutlined />} onClick={() => message.info('批量导入链接可先在上方粘贴多行 URL')}>批量导入链接</Button>
              {task && !taskFinished ? <Button danger onClick={cancelRunning}>取消任务</Button> : null}
            </Space>
            {taskError ? <div style={{ marginTop: 10 }}><ErrorAlert error={taskError} /></div> : null}
          </Card>

          <Card
            className="soft-card"
            title={`最近一次任务 · 预览结果（已选 ${selectedIds.length}）`}
            style={{ marginTop: 12 }}
            extra={currentTaskId ? <span className="muted">{task?.code || currentTaskId}</span> : null}
          >
            {!task ? (
              <div className="muted">尚未创建抓取任务。填写条件后点击「开始抓取并预览」。</div>
            ) : (
              <>
                <Space wrap style={{ marginBottom: 10 }}>
                  <Tag>阶段：{task.stage || '—'}</Tag>
                  <Tag>进度：{task.progress ?? 0}%</Tag>
                  {task.error_message ? <Tag color="red">{task.error_message}</Tag> : null}
                </Space>
                <Table
                  size="small"
                  rowKey="id"
                  loading={!taskFinished}
                  pagination={{ pageSize: 8 }}
                  dataSource={preview}
                  rowSelection={{ selectedRowKeys: selectedIds, onChange: (keys) => setSelectedIds(keys as string[]) }}
                  locale={{ emptyText: taskFinished ? '没有预览结果' : '抓取处理中，请稍候…' }}
                  columns={[
                    { title: '商品', dataIndex: 'title', key: 'title', render: (v, r: any) => <Space><span className="candidate-thumb">{String(r.source_type || '').slice(0, 2)}</span><span>{v || '—'}</span></Space> },
                    { title: '价格', key: 'price', render: (_: any, r: any) => <span>{r.price_amount ? `${r.currency || 'USD'} ${r.price_amount}` : '—'}</span> },
                    { title: '置信度', key: 'confidence', render: (_: any, r: any) => <Tag color={Number(r.confidence) >= 0.8 ? 'green' : 'orange'}>{Math.round(Number(r.confidence || 0) * 100)}%</Tag> },
                    { title: '去重', key: 'dedupe', render: (_: any, r: any) => <Tag color={r.dedupe_status === 'duplicate' ? 'default' : 'green'}>{r.dedupe_status === 'duplicate' ? '重复' : '新商品'}</Tag> },
                    { title: '判定', key: 'decision', render: (_: any, r: any) => <Tag color={r.decision === 'import' ? 'green' : r.decision === 'skip' ? 'default' : 'orange'}>{r.decision === 'import' ? '可入库' : r.decision === 'skip' ? '跳过' : '待确认'}</Tag> },
                  ]}
                />
                <Space style={{ marginTop: 12 }}>
                  <Button type="primary" disabled={!selectedIds.length || !taskFinished} onClick={confirmSelected}>确认入库 {selectedIds.length} 条</Button>
                  <Button disabled={!taskFinished} onClick={discard}>放弃结果</Button>
                </Space>
              </>
            )}
          </Card>
        </Col>
        <Col xs={24} lg={9}>
          <Card className="soft-card" title="任务进度">
            {task ? (
              <>
                <Steps direction="vertical" size="small" current={steps.findIndex((s: any) => s.description !== '已完成')} items={steps.length ? steps : [{ title: '抓取' }]} />
                <Progress percent={Number(task.progress || 0)} size="small" style={{ marginTop: 8 }} />
                <div className="muted" style={{ marginTop: 8 }}>
                  已抓取 {stats.fetched ?? 0} · 解析成功 {stats.parsed ?? 0} · 去重跳过 {stats.skipped_duplicate ?? stats.duplicates ?? 0}
                </div>
              </>
            ) : (
              <div className="muted">创建任务后显示阶段进度。</div>
            )}
          </Card>
          <Card className="soft-card" title="最近任务" style={{ marginTop: 12 }} loading={tasksState.loading}>
            <ErrorAlert error={tasksState.error} onRetry={tasksState.reload} />
            <List
              size="small"
              dataSource={tasks}
              locale={{ emptyText: '暂无任务' }}
              renderItem={(item: CrawlTask) => (
                <List.Item style={{ cursor: 'pointer' }} onClick={() => loadTask(item)}>
                  <Space>
                    <span>{sourceLabel(item.source_type)} · {item.code || item.id}</span>
                    <ProductStatusTag status={item.status} />
                    <span className="muted">{formatTime(item.created_at)}</span>
                  </Space>
                </List.Item>
              )}
            />
          </Card>
          <Card className="soft-card" title="模板" style={{ marginTop: 12 }} loading={templatesState.loading}>
            <ErrorAlert error={templatesState.error} onRetry={templatesState.reload} />
            <List
              size="small"
              dataSource={templates}
              locale={{ emptyText: '暂无模板' }}
              renderItem={(item: CrawlTemplate) => (
                <List.Item
                  actions={[<Button key="del" type="link" size="small" danger onClick={() => deleteTemplate(item.id)}>删除</Button>]}
                >
                  <Space>
                    <span>{item.name}</span>
                    <Tag>{sourceLabel(item.source_type)}</Tag>
                  </Space>
                </List.Item>
              )}
            />
          </Card>
        </Col>
      </Row>
    </div>
  );
}
