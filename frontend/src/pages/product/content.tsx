import React, { useEffect, useMemo, useState } from 'react';
import { Alert, Button, Card, Col, Descriptions, Divider, Input, List, Modal, Row, Select, Space, Table, Tag, message } from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { useNavigate, useSearchParams } from 'react-router-dom';
import type { PageDef } from '../../types';
import { PageHeader } from '../../components';
import {
  ApiError,
  checkContent,
  errorMessage,
  generateProductContent,
  getContent,
  getSiteSeo,
  listProductContents,
  patchContent,
  publishContent,
  upsertSiteSeo,
  type ContentDraft,
} from '../../api/product';
import {
  ErrorAlert,
  ProductStatusTag,
  ProductSelect,
  StoreSelect,
  formatTime,
  pageItems,
  statusLabel,
  useAsync,
} from './common';

const DEFAULT_SEO = {
  store_code: '',
  locale: 'en-US',
  site_name: '',
  primary_color: '#2f6bff',
  default_aspect_ratio: '1:1',
  title_template: '{product} | {site}',
  description_template: '{product} - {site}',
  keywords: [],
  compliance_words: [],
  timezone: 'UTC',
  status: 'active',
};

function splitList(text: string): string[] {
  return text.split(/[,，\n]/).map((x) => x.trim()).filter(Boolean);
}

export function ContentPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const spuId = params.get('spu') || params.get('id') || '';
  const [storeId, setStoreId] = useState<string | undefined>();
  const [instructions, setInstructions] = useState('');
  const [contentId, setContentId] = useState<string>(params.get('content') || '');
  const [draft, setDraft] = useState<ContentDraft | null>(null);
  const [busy, setBusy] = useState('');

  const seoState = useAsync(async () => {
    if (!storeId) return null;
    try {
      return await getSiteSeo(storeId);
    } catch (err) {
      if (err instanceof ApiError && err.code === 'PRODUCT_SITE_SEO_NOT_FOUND') return null;
      throw err;
    }
  }, [storeId]);
  const [seoForm, setSeoForm] = useState<Record<string, any>>(DEFAULT_SEO);
  const [seoKeywords, setSeoKeywords] = useState('');
  const [seoCompliance, setSeoCompliance] = useState('');

  useEffect(() => {
    if (!storeId) return;
    const seo = seoState.data;
    if (seo) {
      setSeoForm({ ...DEFAULT_SEO, ...seo });
      setSeoKeywords((seo.keywords || []).join(', '));
      setSeoCompliance((seo.compliance_words || []).join(', '));
    } else if (seoState.data === null && !seoState.loading) {
      setSeoForm({ ...DEFAULT_SEO });
      setSeoKeywords('');
      setSeoCompliance('');
    }
  }, [storeId, seoState.data, seoState.loading]);

  const listState = useAsync(
    () => (spuId ? listProductContents(spuId, { store_id: storeId, page_size: 50 }) : Promise.resolve(null)),
    [spuId, storeId],
  );
  const drafts: ContentDraft[] = pageItems(listState.data as any) as ContentDraft[];

  useEffect(() => {
    if (contentId) return;
    if (drafts.length) setContentId(drafts[0].id);
  }, [drafts, contentId]);

  const detailState = useAsync(() => (contentId ? getContent(contentId) : Promise.resolve(null)), [contentId]);
  useEffect(() => {
    if (detailState.data) setDraft(detailState.data as ContentDraft);
    else if (!contentId) setDraft(null);
  }, [detailState.data, contentId]);

  const blocks: any[] = useMemo(() => draft?.body?.blocks || [], [draft]);
  const seo = draft?.seo || {};
  const checks = draft?.checks;
  const checksPassed = checks?.seo?.status === 'passed' && checks?.compliance?.status === 'passed';

  const saveSeo = async () => {
    if (!storeId) return;
    setBusy('seo');
    try {
      const saved = await upsertSiteSeo(storeId, {
        ...seoForm,
        keywords: splitList(seoKeywords),
        compliance_words: splitList(seoCompliance),
      });
      message.success('站点 SEO 配置已保存');
      seoState.setData(saved);
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setBusy('');
    }
  };

  const generate = async () => {
    if (!spuId) {
      message.warning('请先选择商品');
      return;
    }
    if (!storeId) {
      message.warning('请先选择目标站点');
      return;
    }
    setBusy('generate');
    try {
      const created = await generateProductContent(spuId, {
        store_id: storeId,
        instructions: instructions.trim() || undefined,
      });
      message.success(`详情页草稿 rev${created.revision} 已生成`);
      setContentId(created.id);
      setDraft(created);
      listState.reload();
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setBusy('');
    }
  };

  const selectContent = (id: string) => {
    setContentId(id);
    setParams((prev) => {
      const next = new URLSearchParams(prev);
      next.set('content', id);
      return next;
    }, { replace: true });
  };

  const updateDraftField = (field: string, value: any) => {
    setDraft((prev) => (prev ? { ...prev, [field]: value } : prev));
  };

  const updateSeoField = (field: string, value: any) => {
    setDraft((prev) => (prev ? { ...prev, seo: { ...(prev.seo || {}), [field]: value } } : prev));
  };

  const updateBlockText = (index: number, text: string) => {
    setDraft((prev) => {
      if (!prev) return prev;
      const nextBlocks = blocks.map((b, i) => (i === index ? { ...b, text } : b));
      return { ...prev, body: { ...(prev.body || {}), blocks: nextBlocks } };
    });
  };

  const saveEdits = async () => {
    if (!draft) return;
    setBusy('save');
    try {
      const saved = await patchContent(draft.id, {
        title: draft.title || '',
        body: { ...(draft.body || {}), blocks },
        seo: draft.seo || {},
        version: draft.version,
      });
      message.success('详情页草稿已保存，需重新检查后才能发布');
      setDraft(saved);
      detailState.reload();
      listState.reload();
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setBusy('');
    }
  };

  const runCheck = async () => {
    if (!draft) return;
    setBusy('check');
    try {
      const result = await checkContent(draft.id);
      setDraft(result.content || { ...draft, checks: result.checks });
      message.success('SEO / 合规检查已完成');
      detailState.reload();
      listState.reload();
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setBusy('');
    }
  };

  const publish = async () => {
    if (!draft) return;
    Modal.confirm({
      title: '确认发布详情页',
      content: `发布后旧版本将归档，且 AI 不会自动发布。确认发布 rev${draft.revision}？`,
      okText: '确认发布',
      cancelText: '取消',
      onOk: async () => {
        setBusy('publish');
        try {
          const published = await publishContent(draft.id, { confirmed: true, version: draft.version });
          message.success('详情页已发布');
          setDraft(published);
          detailState.reload();
          listState.reload();
        } catch (err) {
          message.error(errorMessage(err));
        } finally {
          setBusy('');
        }
      },
    });
  };

  if (!spuId) {
    return (
      <div>
        <PageHeader page={page} extra={<Button onClick={() => navigate('/product-products')}>返回商品库</Button>} />
        <Card className="soft-card" title="选择商品">
          <Space wrap>
            <ProductSelect
              value={undefined}
              onChange={(value) => {
                if (!value) return;
                setParams((prev) => {
                  const next = new URLSearchParams(prev);
                  next.set('id', value);
                  next.delete('content');
                  return next;
                });
              }}
              style={{ width: 360 }}
            />
            <Button onClick={() => navigate('/product-products')}>去商品库</Button>
          </Space>
        </Card>
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={
          <Space wrap>
            <Button onClick={() => navigate('/product-products')}>返回商品库</Button>
            <Button type="primary" loading={busy === 'generate'} onClick={generate}>生成草稿</Button>
            <Button disabled={!draft || !checksPassed} loading={busy === 'publish'} onClick={publish}>确认发布</Button>
          </Space>
        }
      />
      <Alert type="info" showIcon style={{ marginBottom: 10 }} message="商品信息 + 站点 SEO → 详情页草稿（引用素材库）；AI 不自动发布，需人工编辑、检查并确认发布。" />
      <Row gutter={12} style={{ marginBottom: 12 }}>
        <Col xs={24} md={8}><div className="muted">商品（SPU）</div><ProductSelect value={spuId} onChange={(value) => value && setParams((prev) => { const n = new URLSearchParams(prev); n.set('id', value); n.delete('content'); return n; })} /></Col>
        <Col xs={24} md={8}><div className="muted">目标站点</div><StoreSelect value={storeId} onChange={setStoreId} /></Col>
        <Col xs={24} md={8}><div className="muted">生成补充指令（可选）</div><Input value={instructions} onChange={(e) => setInstructions(e.target.value)} placeholder="强调卖点 / 语气" /></Col>
      </Row>
      <Row gutter={12}>
        <Col xs={24} lg={16}>
          <Card className="soft-card" title="站点 SEO 配置" extra={seoState.data ? <Tag color="green">已配置</Tag> : <Tag color="orange">未配置</Tag>}>
            {!storeId ? <Alert type="warning" showIcon message="请先选择目标站点" /> : (
              <>
                <ErrorAlert error={seoState.error} onRetry={seoState.reload} />
                <Row gutter={10}>
                  <Col span={8}><div className="muted">站点名称</div><Input value={seoForm.site_name} onChange={(e) => setSeoForm({ ...seoForm, site_name: e.target.value })} /></Col>
                  <Col span={4}><div className="muted">站点编码</div><Input value={seoForm.store_code} onChange={(e) => setSeoForm({ ...seoForm, store_code: e.target.value })} /></Col>
                  <Col span={4}><div className="muted">语言</div><Input value={seoForm.locale} onChange={(e) => setSeoForm({ ...seoForm, locale: e.target.value })} /></Col>
                  <Col span={4}><div className="muted">时区</div><Input value={seoForm.timezone} onChange={(e) => setSeoForm({ ...seoForm, timezone: e.target.value })} /></Col>
                  <Col span={4}><div className="muted">状态</div><Select value={seoForm.status} onChange={(v) => setSeoForm({ ...seoForm, status: v })} style={{ width: '100%' }} options={[{ value: 'active', label: '启用' }, { value: 'disabled', label: '停用' }]} /></Col>
                  <Col span={12}><div className="muted">标题模板</div><Input value={seoForm.title_template} onChange={(e) => setSeoForm({ ...seoForm, title_template: e.target.value })} /></Col>
                  <Col span={12}><div className="muted">描述模板</div><Input value={seoForm.description_template} onChange={(e) => setSeoForm({ ...seoForm, description_template: e.target.value })} /></Col>
                  <Col span={12}><div className="muted">关键词（逗号分隔）</div><Input value={seoKeywords} onChange={(e) => setSeoKeywords(e.target.value)} /></Col>
                  <Col span={12}><div className="muted">合规禁用词（逗号分隔）</div><Input value={seoCompliance} onChange={(e) => setSeoCompliance(e.target.value)} /></Col>
                </Row>
                <Button type="primary" style={{ marginTop: 10 }} loading={busy === 'seo'} onClick={saveSeo}>保存站点 SEO</Button>
              </>
            )}
          </Card>

          <Card className="soft-card" title="详情页列表" style={{ marginTop: 12 }} loading={listState.loading} extra={<Button icon={<ReloadOutlined />} size="small" onClick={listState.reload}>刷新</Button>}>
            <ErrorAlert error={listState.error} onRetry={listState.reload} />
            <Table
              size="small"
              rowKey="id"
              dataSource={drafts}
              pagination={false}
              locale={{ emptyText: '暂无详情页草稿，点击「生成草稿」创建' }}
              rowClassName={(r) => (r.id === contentId ? 'ant-table-row-selected' : '')}
              onRow={(r) => ({ onClick: () => selectContent(r.id) })}
              columns={[
                { title: '版本', dataIndex: 'revision', render: (v) => `rev${v}` },
                { title: '标题', dataIndex: 'title', render: (v) => v || '—' },
                { title: '站点', key: 'store', render: (_: any, r: ContentDraft) => r.store_code || r.store_id || '—' },
                { title: '状态', dataIndex: 'status', render: (v) => <ProductStatusTag status={v} /> },
                { title: 'AI 生成', dataIndex: 'generated_by_ai', render: (v) => (v ? '是' : '否') },
                { title: '更新时间', dataIndex: 'updated_at', render: (v) => <span className="muted">{formatTime(v)}</span> },
              ]}
            />
          </Card>

          {draft ? (
            <Card
              className="soft-card"
              title={`详情页草稿 rev${draft.revision}`}
              style={{ marginTop: 12 }}
              loading={detailState.loading}
              extra={<ProductStatusTag status={draft.status} />}
            >
              <ErrorAlert error={detailState.error} onRetry={detailState.reload} />
              <div className="muted">标题</div>
              <Input value={draft.title || ''} onChange={(e) => updateDraftField('title', e.target.value)} disabled={draft.status === 'published'} />
              <Divider />
              <div className="section-title">SEO</div>
              <Row gutter={10}>
                <Col span={12}><div className="muted">SEO 标题</div><Input value={seo.title || ''} onChange={(e) => updateSeoField('title', e.target.value)} disabled={draft.status === 'published'} /></Col>
                <Col span={12}><div className="muted">Slug</div><Input value={seo.slug || ''} onChange={(e) => updateSeoField('slug', e.target.value)} disabled={draft.status === 'published'} /></Col>
                <Col span={24}><div className="muted">SEO 描述</div><Input.TextArea rows={2} value={seo.description || ''} onChange={(e) => updateSeoField('description', e.target.value)} disabled={draft.status === 'published'} /></Col>
              </Row>
              <Divider />
              <div className="section-title">内容区块（{blocks.length}）</div>
              {blocks.map((block: any, idx: number) => (
                <div key={idx} style={{ marginBottom: 8 }}>
                  <div className="muted">区块 {idx + 1} · {block.type || 'text'}{block.asset_id ? ` · 素材 ${block.asset_id}` : ''}</div>
                  <Input.TextArea rows={2} value={block.text || ''} onChange={(e) => updateBlockText(idx, e.target.value)} disabled={draft.status === 'published'} />
                </div>
              ))}
              {draft.status !== 'published' ? (
                <Space wrap style={{ marginTop: 10 }}>
                  <Button loading={busy === 'save'} onClick={saveEdits}>保存编辑</Button>
                  <Button loading={busy === 'check'} onClick={runCheck}>运行检查</Button>
                </Space>
              ) : null}
              {draft.referenced_assets?.length ? (
                <>
                  <Divider />
                  <div className="section-title">引用素材（{draft.referenced_assets.length}）</div>
                  <List
                    size="small"
                    dataSource={draft.referenced_assets}
                    renderItem={(a: any) => <List.Item><Space><Tag>{a.code}</Tag><span>{a.source}</span><span className="muted">{a.compliance_status}</span></Space></List.Item>}
                  />
                </>
              ) : null}
            </Card>
          ) : null}
        </Col>
        <Col xs={24} lg={8}>
          <Card className="soft-card ai-card" title="SEO 与检查">
            <Descriptions
              size="small"
              column={1}
              items={[
                { key: 'seo', label: '站点 SEO', children: seoState.data ? <Tag color="green">已配置</Tag> : <Tag color="orange">未配置</Tag> },
                { key: 'assets', label: '引用素材', children: `${draft?.referenced_asset_ids?.length || draft?.referenced_assets?.length || 0} 个` },
                { key: 'seo_check', label: 'SEO 检查', children: checks?.seo?.status ? <Tag color={checks.seo.status === 'passed' ? 'green' : 'red'}>{checks.seo.status === 'passed' ? '通过' : '未通过'}</Tag> : '未检查' },
                { key: 'compliance', label: '合规', children: checks?.compliance?.status ? <Tag color={checks.compliance.status === 'passed' ? 'green' : 'red'}>{checks.compliance.status === 'passed' ? '通过' : '未通过'}</Tag> : '未检查' },
                { key: 'version', label: '版本', children: draft ? `rev${draft.revision} · v${draft.version}` : '—' },
                { key: 'published', label: '发布时间', children: formatTime(draft?.published_at) },
              ]}
            />
            {checks?.seo?.issues?.length ? (
              <>
                <Divider />
                <div className="section-title">SEO 问题</div>
                {checks.seo.issues.map((i: any, idx: number) => <div key={idx} className="muted">{i.field}：{i.message}</div>)}
              </>
            ) : null}
            {checks?.compliance?.issues?.length ? (
              <>
                <Divider />
                <div className="section-title">合规问题</div>
                {checks.compliance.issues.map((i: any, idx: number) => <div key={idx} className="muted">{i.field}：{i.message}</div>)}
              </>
            ) : null}
            {draft?.ai_meta ? (
              <>
                <Divider />
                <div className="muted">AI 元信息：{draft.ai_meta.model_version || '—'} · {draft.ai_meta.prompt_version || '—'} · 置信度 {draft.ai_meta.confidence || '—'}</div>
              </>
            ) : null}
            <Divider />
            <Space wrap>
              {draft && draft.status !== 'published' ? <Button size="small" onClick={runCheck} loading={busy === 'check'}>重新检查</Button> : null}
              {draft && draft.status !== 'published' ? <Button size="small" type="primary" disabled={!checksPassed} onClick={publish} loading={busy === 'publish'}>确认发布</Button> : null}
              <Button size="small" onClick={() => navigate(`/product-media-gen?spu=${spuId}`)}>去素材生成</Button>
              <Button size="small" onClick={() => navigate(`/product-listing?spu=${spuId}`)}>去上架</Button>
            </Space>
            {!checksPassed && draft && draft.status !== 'published' ? <div className="muted" style={{ marginTop: 8 }}>需先运行检查且 SEO/合规均通过，编辑后需重新检查。</div> : null}
          </Card>
        </Col>
      </Row>
    </div>
  );
}
