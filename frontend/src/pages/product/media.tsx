import React, { useEffect, useMemo, useState } from 'react';
import { Alert, Button, Card, Col, Divider, Input, InputNumber, Progress, Row, Select, Space, Tag, message } from 'antd';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { useNavigate, useSearchParams } from 'react-router-dom';
import type { PageDef } from '../../types';
import { PageHeader } from '../../components';
import {
  cancelMediaTask,
  createMediaDraft,
  createMediaTask,
  errorMessage,
  getMediaTask,
  listAssets,
  mediaAiSuggest,
  rejectMediaCandidate,
  retryMediaCandidate,
  selectMediaCandidate,
  type Asset,
  type MediaCandidate,
  type MediaTask,
} from '../../api/product';
import {
  ErrorAlert,
  ProductSelect,
  ProductStatusTag,
  StoreSelect,
  formatTime,
  pageItems,
  useAsync,
} from './common';

const STYLE_OPTIONS = [
  { value: 'real_scene', label: '真实场景' },
  { value: 'minimal_studio', label: '极简棚拍' },
  { value: 'premium', label: '高端质感' },
  { value: 'ugc_mobile', label: 'UGC 手机感' },
  { value: 'infographic', label: '信息图' },
  { value: 'holiday_promo', label: '节日促销' },
];

const BG_OPTIONS = [
  { value: 'solid', label: '纯色' },
  { value: 'scene', label: '场景背景' },
  { value: 'gradient', label: '渐变' },
  { value: 'transparent', label: '透明底' },
  { value: 'keep_original', label: '保留原背景' },
];

const TERMINAL = new Set(['succeeded', 'partially_succeeded', 'failed', 'cancelled']);

function ParamHint({ desc, common }: { desc: string; common: string }) {
  return <div className="muted" style={{ marginTop: 4 }}>参数说明：{desc}｜常用填写：{common}</div>;
}

export function MediaGenPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [spuId, setSpuId] = useState<string | undefined>(params.get('spu') || undefined);
  const [storeId, setStoreId] = useState<string | undefined>();
  const [points, setPoints] = useState('');
  const [details, setDetails] = useState('');
  const [selectedRefs, setSelectedRefs] = useState<string[]>([]);
  const [refUsage, setRefUsage] = useState('subject_fidelity');
  const [refStrength, setRefStrength] = useState(65);
  const [stylePreset, setStylePreset] = useState('real_scene');
  const [styleExtra, setStyleExtra] = useState('');
  const [avoidElements, setAvoidElements] = useState('文字乱码, 商品变形, 水印');
  const [backgroundType, setBackgroundType] = useState('scene');
  const [backgroundColor, setBackgroundColor] = useState('#FFFFFF');
  const [backgroundScene, setBackgroundScene] = useState('明亮现代厨房台面，浅木纹，绿植点缀，柔和自然光');
  const [composition, setComposition] = useState('center_whitespace');
  const [assetType, setAssetType] = useState('image');
  const [aspectRatio, setAspectRatio] = useState('1:1');
  const [resolution, setResolution] = useState(1536);
  const [count, setCount] = useState(4);
  const [workflowTemplate, setWorkflowTemplate] = useState('product_scene_v2');
  const [workflowVersion, setWorkflowVersion] = useState('1.0.0');
  const [draftId, setDraftId] = useState('');
  const [task, setTask] = useState<MediaTask | null>(null);
  const [busy, setBusy] = useState('');
  const [aiResult, setAiResult] = useState<Record<string, any> | null>(null);
  const [taskError, setTaskError] = useState<unknown>(null);

  const assetsState = useAsync(() => listAssets({ status: 'active', page_size: 100 }), []);
  const assets = pageItems(assetsState.data);

  const selectedAssets = useMemo(
    () => selectedRefs.map((id) => assets.find((a: Asset) => a.id === id)).filter(Boolean) as Asset[],
    [selectedRefs, assets],
  );

  const toggleRef = (id: string) => {
    setSelectedRefs((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const buildParams = () => ({
    spu_id: spuId || null,
    store_id: storeId || null,
    core_selling_points: points.split(/[,，]/).map((x) => x.trim()).filter(Boolean),
    product_details: details.trim() || null,
    reference_images: selectedRefs.map((id, idx) => ({
      asset_id: id,
      role: idx === 0 ? 'main' : 'detail',
      is_primary: idx === 0,
    })),
    reference_usage: refUsage,
    reference_strength: refStrength / 100,
    style_preset: stylePreset,
    style_extra: styleExtra.trim() || null,
    avoid_elements: avoidElements.split(/[,，]/).map((x) => x.trim()).filter(Boolean),
    background_type: backgroundType,
    background_color: backgroundType === 'solid' || backgroundType === 'gradient' ? backgroundColor : null,
    background_scene: backgroundType === 'scene' ? backgroundScene.trim() || null : null,
    composition,
    asset_type: assetType,
    aspect_ratio: aspectRatio,
    resolution,
    count,
    workflow_template: workflowTemplate,
    workflow_version: workflowVersion,
    draft_id: draftId || null,
  });

  const taskId = task?.id || '';
  const taskFinished = !!task && TERMINAL.has(String(task.status));

  useEffect(() => {
    if (!taskId || taskFinished) return undefined;
    const timer = window.setTimeout(() => {
      getMediaTask(taskId)
        .then((next) => setTask(next))
        .catch((err) => setTaskError(err));
    }, 1200);
    return () => window.clearTimeout(timer);
  }, [taskId, taskFinished, task?.progress]);

  const saveDraft = async () => {
    if (!spuId) {
      message.warning('请先选择关联商品');
      return;
    }
    setBusy('draft');
    try {
      const draft = await createMediaDraft({ spu_id: spuId, store_id: storeId || null, params: buildParams() });
      setDraftId(draft.id);
      message.success('参数草稿已保存');
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setBusy('');
    }
  };

  const startGenerate = async () => {
    if (!spuId) {
      message.warning('请先选择关联商品');
      return;
    }
    if (!selectedRefs.length) {
      message.warning('请先选择至少 1 张参考图片');
      return;
    }
    setBusy('generate');
    setTaskError(null);
    try {
      const created = await createMediaTask(buildParams());
      setTask(created);
      message.success('素材生成任务已提交，进入 product.media 队列');
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setBusy('');
    }
  };

  const cancelTask = async () => {
    if (!taskId) return;
    try {
      const updated = await cancelMediaTask(taskId);
      setTask(updated);
      message.success('任务已取消');
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const refreshTask = async () => {
    if (!taskId) return;
    try {
      setTask(await getMediaTask(taskId));
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const selectCandidate = async (candidate: MediaCandidate) => {
    if (!spuId) {
      message.warning('请先选择关联商品');
      return;
    }
    try {
      const result = await selectMediaCandidate(candidate.id, { spu_id: spuId, store_id: storeId || undefined, role: 'scene' });
      message.success(`已选用入库${result.asset?.code ? `：${result.asset.code}` : ''}`);
      refreshTask();
      assetsState.reload();
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const retryCandidate = async (candidate: MediaCandidate) => {
    try {
      await retryMediaCandidate(candidate.id);
      message.success('候选已重新生成');
      refreshTask();
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const rejectCandidate = async (candidate: MediaCandidate) => {
    try {
      await rejectMediaCandidate(candidate.id, { reason: '人工弃用' });
      message.success('候选已弃用');
      refreshTask();
    } catch (err) {
      message.error(errorMessage(err));
    }
  };

  const askAi = async () => {
    if (!spuId) {
      message.warning('请先选择关联商品');
      return;
    }
    setBusy('ai');
    try {
      const result = await mediaAiSuggest({ spu_id: spuId, store_id: storeId || null, current_params: buildParams() });
      setAiResult(result);
      message.success('已生成 AI 建议');
    } catch (err) {
      message.error(errorMessage(err));
    } finally {
      setBusy('');
    }
  };

  const adoptAi = () => {
    const s = aiResult?.suggestion || {};
    if (s.style_preset) setStylePreset(s.style_preset);
    if (s.style_extra) setStyleExtra(s.style_extra);
    if (s.background_type) setBackgroundType(s.background_type);
    if (s.background_scene) setBackgroundScene(s.background_scene);
    if (s.composition) setComposition(s.composition);
    if (s.aspect_ratio) setAspectRatio(s.aspect_ratio);
    if (s.count) setCount(Number(s.count));
    if (s.avoid_elements) setAvoidElements((s.avoid_elements || []).join(', '));
    message.success('已采纳 AI 建议');
  };

  const candidates: MediaCandidate[] = task?.candidates || [];
  const progress = Number(task?.progress || 0);

  return (
    <div>
      <PageHeader
        page={{ ...page, actions: [] }}
        extra={
          <Space wrap>
            <Button onClick={() => navigate(spuId ? `/product-content?id=${spuId}` : '/product-content')}>去详情页</Button>
            <Button loading={busy === 'draft'} onClick={saveDraft}>保存草稿</Button>
            <Button type="primary" loading={busy === 'generate'} onClick={startGenerate}>开始生成</Button>
          </Space>
        }
      />
      <Alert type="info" showIcon message="仅生成候选草稿，不自动上线；人工挑选入库后用于详情页/广告。" style={{ marginBottom: 10 }} />
      <Row gutter={12}>
        <Col xs={24} lg={15}>
          <Card className="soft-card" title="1 · 商品信息">
            <Row gutter={10}>
              <Col span={12}>
                <div className="muted">关联商品（必填）</div>
                <ProductSelect value={spuId} onChange={setSpuId} />
                <ParamHint desc="从公司商品库选择素材要表现的商品主体，自动带出卖点与合规词" common="搜索 SPU / 商品名；由 Agent 继承当前商品" />
              </Col>
              <Col span={6}>
                <div className="muted">目标站点</div>
                <StoreSelect value={storeId} onChange={setStoreId} placeholder="不指定站点" />
                <ParamHint desc="决定站点合规词与素材使用范围" common="单选 S01 / S02；不指定则生成原始素材" />
              </Col>
              <Col span={6}>
                <div className="muted">素材类型</div>
                <Select value={assetType} onChange={setAssetType} style={{ width: '100%' }} options={[{ value: 'image', label: '静态图片' }, { value: 'video', label: '短视频（P1）' }]} />
                <ParamHint desc="输出静态图片或短视频" common="静态图片（默认）；短视频 P1" />
              </Col>
              <Col span={12}>
                <div className="muted">核心卖点（逗号分隔）</div>
                <Input value={points} onChange={(e) => setPoints(e.target.value)} placeholder="轻便, 耐用, 高性价比" />
                <ParamHint desc="用于画面主体表达与文案叠加，默认取商品库可微调不回写" common="自动带入；选 2–3 个短卖点" />
              </Col>
              <Col span={12}>
                <div className="muted">商品细节 / 规格</div>
                <Input value={details} onChange={(e) => setDetails(e.target.value)} placeholder="白色哑光外壳" />
                <ParamHint desc="约束外观、比例、材质与颜色，避免生成走样" common="补充颜色/尺寸/材质；留空由参考图决定" />
              </Col>
            </Row>
          </Card>

          <Card
            className="soft-card"
            title="2 · 参考图片"
            style={{ marginTop: 12 }}
            extra={<Tag color="blue">已选 {selectedRefs.length} 张</Tag>}
          >
            <ErrorAlert error={assetsState.error} onRetry={assetsState.reload} />
            <Space wrap>
              {assets.map((asset: Asset) => (
                <Button
                  key={asset.id}
                  type={selectedRefs.includes(asset.id) ? 'primary' : 'default'}
                  onClick={() => toggleRef(asset.id)}
                >
                  {asset.code}{selectedRefs.includes(asset.id) ? ' ✓' : ''}
                </Button>
              ))}
              <Button icon={<PlusOutlined />} onClick={() => navigate(`/product-media-gen`)} disabled>本地上传</Button>
              <Button icon={<ReloadOutlined />} size="small" onClick={assetsState.reload}>刷新素材</Button>
            </Space>
            {!assets.length && !assetsState.loading ? <div className="muted" style={{ marginTop: 8 }}>暂无可用素材，请先在商品库/素材生成中选用入库素材。</div> : null}
            <div className="muted" style={{ marginTop: 8 }}>
              {selectedAssets.length ? `首张主参考：${selectedAssets[0].code}（其余为辅助参考，最多 5 张）` : '未选择参考图；点击素材按钮多选，首张为主参考。'}
              {selectedRefs.length > 5 ? <Tag color="red" style={{ marginLeft: 8 }}>最多 5 张</Tag> : null}
            </div>
            <ParamHint desc="作为外观、构图或风格参考；首张为主参考，优先保持主体不变形" common="勾选主图/细节图；从素材库选；最多 5 张" />
            <Divider />
            <Row gutter={10}>
              <Col span={8}>
                <div className="muted">参考用途</div>
                <Select value={refUsage} onChange={setRefUsage} style={{ width: '100%' }} options={[
                  { value: 'subject_fidelity', label: '主体保真' },
                  { value: 'appearance_composition', label: '外观+构图' },
                  { value: 'style_transfer', label: '风格迁移' },
                ]} />
                <ParamHint desc="决定参考图影响生成的方式" common="默认主体保真；要氛围感选风格迁移" />
              </Col>
              <Col span={8}>
                <div className="muted">参考强度（{refStrength}%）</div>
                <InputNumber value={refStrength} min={0} max={100} onChange={(v) => setRefStrength(Number(v ?? 65))} style={{ width: '100%' }} />
                <ParamHint desc="越高越贴近参考图，但创意空间变小" common="30–50% 借氛围；60–75% 外观+构图；80%+ 严格复刻" />
              </Col>
              <Col span={8}>
                <div className="muted">避免元素</div>
                <Input value={avoidElements} onChange={(e) => setAvoidElements(e.target.value)} />
                <ParamHint desc="不希望出现的元素" common="逗号分隔；默认文字乱码/商品变形/水印" />
              </Col>
            </Row>
          </Card>

          <Card className="soft-card" title="3 · 素材风格" style={{ marginTop: 12 }}>
            <div className="muted">预设风格</div>
            <Space wrap style={{ marginBottom: 8 }}>
              {STYLE_OPTIONS.map((s) => (
                <Button key={s.value} type={stylePreset === s.value ? 'primary' : 'default'} size="small" onClick={() => setStylePreset(s.value)}>{s.label}</Button>
              ))}
            </Space>
            <ParamHint desc="决定光线、构图、色彩与画面氛围" common="真实场景；极简棚拍；高端质感；UGC 手机感；信息图；节日促销" />
            <div className="muted" style={{ marginTop: 10 }}>风格补充描述</div>
            <Input value={styleExtra} onChange={(e) => setStyleExtra(e.target.value)} placeholder="warm sunlight, cozy kitchen" />
            <ParamHint desc="自然语言微调氛围、材质与光线，不得改变商品外形" common="形容词+场景+光线；留空用预设" />
          </Card>

          <Card className="soft-card" title="4 · 背景设置" style={{ marginTop: 12 }}>
            <Space wrap style={{ marginBottom: 10 }}>
              {BG_OPTIONS.map((b) => (
                <Button key={b.value} type={backgroundType === b.value ? 'primary' : 'default'} size="small" onClick={() => setBackgroundType(b.value)}>{b.label}</Button>
              ))}
            </Space>
            <ParamHint desc="决定商品所处环境与用途" common="商品主图用纯白/浅灰；广告用场景背景；详情页拼版用透明底" />
            <Row gutter={10} style={{ marginTop: 10 }}>
              {(backgroundType === 'solid' || backgroundType === 'gradient') ? (
                <Col span={8}>
                  <div className="muted">背景颜色（HEX）</div>
                  <Input value={backgroundColor} onChange={(e) => setBackgroundColor(e.target.value)} placeholder="#FFFFFF" />
                  <ParamHint desc="仅纯色/渐变背景生效" common="#FFFFFF、#F5F7FB、#0F1B2D" />
                </Col>
              ) : null}
              {backgroundType === 'scene' ? (
                <Col span={16}>
                  <div className="muted">背景场景描述</div>
                  <Input.TextArea rows={2} value={backgroundScene} onChange={(e) => setBackgroundScene(e.target.value)} />
                  <ParamHint desc="描述背景环境与陈设，商品主体由参考图约束" common="场景+材质+装饰；留空由风格预设生成" />
                </Col>
              ) : null}
              {backgroundType === 'transparent' || backgroundType === 'keep_original' ? (
                <Col span={24}><div className="muted">当前背景类型无需场景/颜色参数。</div></Col>
              ) : null}
              <Col span={8}>
                <div className="muted">构图留白</div>
                <Select value={composition} onChange={setComposition} style={{ width: '100%' }} options={[
                  { value: 'center_whitespace', label: '居中留白' },
                  { value: 'image_left_text_right', label: '左图右文' },
                  { value: 'image_right_text_left', label: '右图左文' },
                  { value: 'full_bleed', label: '满版' },
                ]} />
                <ParamHint desc="为文案叠加或平台裁切预留空间" common="居中留白（通用主图）；满版（纯图）" />
              </Col>
            </Row>
          </Card>

          <Card className="soft-card" title="5 · 输出与生成" style={{ marginTop: 12 }}>
            <Row gutter={10}>
              <Col span={6}>
                <div className="muted">画幅比例</div>
                <Select value={aspectRatio} onChange={setAspectRatio} style={{ width: '100%' }} options={['1:1', '4:5', '9:16', '16:9'].map((x) => ({ value: x, label: x }))} />
                <ParamHint desc="按投放渠道选择画幅" common="1:1 Meta Feed/主图；4:5 IG/详情页；9:16 TikTok/Story" />
              </Col>
              <Col span={6}>
                <div className="muted">清晰度</div>
                <Select value={resolution} onChange={setResolution} style={{ width: '100%' }} options={[1024, 1536, 2048].map((x) => ({ value: x, label: x === 1536 ? '1536（推荐）' : String(x) }))} />
                <ParamHint desc="输出分辨率，越高耗时与成本越高" common="1024 试风格；1536 常规；2048 定稿" />
              </Col>
              <Col span={6}>
                <div className="muted">生成数量（1–8）</div>
                <InputNumber value={count} min={1} max={8} onChange={(v) => setCount(Number(v || 4))} style={{ width: '100%' }} />
                <ParamHint desc="一次生成的候选张数，每张可单独重试" common="2 张试风格；4 张常规；6–8 张批量挑选" />
              </Col>
              <Col span={6}>
                <div className="muted">工作流模板（锁版本）</div>
                <Select value={workflowTemplate} onChange={setWorkflowTemplate} style={{ width: '100%' }} options={[{ value: 'product_scene_v2', label: 'product_scene_v2' }]} />
                <ParamHint desc="ComfyUI 工作流及版本，节点受白名单约束" common="默认 product_scene_v2" />
              </Col>
              <Col span={6}>
                <div className="muted">工作流版本</div>
                <Input value={workflowVersion} onChange={(e) => setWorkflowVersion(e.target.value)} />
              </Col>
            </Row>
            <Space style={{ marginTop: 12 }}>
              <Button type="primary" loading={busy === 'generate'} onClick={startGenerate}>开始生成</Button>
              <Button loading={busy === 'draft'} onClick={saveDraft}>保存参数草稿</Button>
              {draftId ? <Tag color="green">草稿 {draftId.slice(0, 8)}</Tag> : null}
            </Space>
          </Card>
        </Col>

        <Col xs={24} lg={9}>
          <Card
            className="soft-card"
            title="生成预览"
            extra={<Space><ProductStatusTag status={task?.status || 'draft'} /><Button size="small" icon={<ReloadOutlined />} onClick={refreshTask} disabled={!taskId}>刷新</Button></Space>}
          >
            <ErrorAlert error={taskError} onRetry={refreshTask} />
            <Progress percent={progress} size="small" style={{ marginBottom: 10 }} />
            <div className="muted" style={{ marginBottom: 10 }}>
              队列 {task?.queue || 'product.media'} · 工作流 {task?.workflow_template || workflowTemplate} · {task?.candidate_count ?? count} 张 · {aspectRatio}
            </div>
            {task ? (
              <Space wrap style={{ marginBottom: 10 }}>
                <span className="muted">任务 {task.id.slice(0, 8)} · 成功 {task.succeeded_count ?? 0} / 失败 {task.failed_count ?? 0}</span>
                {!taskFinished ? <Button size="small" danger onClick={cancelTask}>取消任务</Button> : null}
              </Space>
            ) : <div className="muted" style={{ marginBottom: 10 }}>提交后在此显示进度与候选结果。</div>}
            <div className="media-grid">
              {candidates.length ? candidates.map((c: MediaCandidate) => (
                <div key={c.id} className={`media-shot ${c.status === 'generated' || c.status === 'selected' ? 'done' : ''}`}>
                  <div>
                    <div style={{ fontWeight: 700 }}>候选 {c.seq}</div>
                    <div className="muted">{c.status} · 合规 {c.compliance_status}</div>
                    {c.object_ref ? <div className="muted" style={{ wordBreak: 'break-all' }}>{c.object_ref}</div> : null}
                    {c.error_message ? <div style={{ color: '#cf1322' }}>{c.error_message}</div> : null}
                    <Space wrap style={{ marginTop: 6 }}>
                      {c.status === 'generated' && c.compliance_status === 'passed' ? (
                        <Button size="small" type={c.selected_asset_id ? 'default' : 'primary'} onClick={() => selectCandidate(c)}>
                          {c.selected_asset_id ? '已选用' : '选用入库'}
                        </Button>
                      ) : null}
                      {c.status === 'failed' ? <Button size="small" onClick={() => retryCandidate(c)}>重试</Button> : null}
                      {c.status !== 'selected' && c.status !== 'rejected' ? <Button size="small" onClick={() => rejectCandidate(c)}>弃用</Button> : null}
                    </Space>
                  </div>
                </div>
              )) : Array.from({ length: Math.min(count, 4) }).map((_, i) => (
                <div key={i} className="media-shot">
                  <div>
                    <div style={{ fontWeight: 700 }}>候选 {i + 1}</div>
                    <div className="muted">{task ? '等待生成…' : '待提交'}</div>
                  </div>
                </div>
              ))}
            </div>
            <div className="muted" style={{ marginTop: 10 }}>未选用候选不进入素材库；选用即写入素材库并关联商品。</div>
          </Card>

          <Card className="soft-card ai-card" title="AI 建议" style={{ marginTop: 12 }} extra={<Tag color="blue">Product Agent</Tag>}>
            {aiResult ? (
              <>
                <div>建议风格：{aiResult.suggestion?.style_preset || '—'} · 背景：{aiResult.suggestion?.background_type || '—'}</div>
                {aiResult.suggestion?.background_scene ? <div className="muted" style={{ marginTop: 6 }}>{aiResult.suggestion.background_scene}</div> : null}
                {aiResult.evidence?.length ? <div className="muted" style={{ marginTop: 6 }}>依据：{aiResult.evidence.join('；')}</div> : null}
                <div className="muted" style={{ marginTop: 6 }}>置信度 {aiResult.confidence || '—'} · {aiResult.model_version || ''}</div>
                <Space style={{ marginTop: 8 }}>
                  <Button size="small" onClick={adoptAi}>采纳建议</Button>
                  <Button size="small" onClick={() => setAiResult(null)}>忽略</Button>
                </Space>
              </>
            ) : (
              <>
                <div className="muted">根据商品卖点与当前参数给出风格/背景建议（仅建议，不自动修改投放）。</div>
                <Button size="small" type="primary" style={{ marginTop: 8 }} loading={busy === 'ai'} onClick={askAi}>获取 AI 建议</Button>
              </>
            )}
          </Card>
        </Col>
      </Row>
    </div>
  );
}
