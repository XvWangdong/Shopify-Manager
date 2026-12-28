export type PageDef = {
  id: string;
  domain: string;
  group?: string;
  name: string;
  type: string;
  desc: string;
  path?: string;
  prd?: string;
  actions?: string[];
  [key: string]: any;
};

export const DOMAIN_ORDER = ['工作', '商品', '营销', '交易', '客服', '财务', '数据', '平台', 'Agent'];

export const DOMAIN_AGENT: Record<string, string> = {
  工作: '主 Agent',
  商品: 'Product Agent',
  营销: 'Marketing Agent',
  交易: 'Trade Agent',
  客服: 'Service Agent',
  财务: 'Finance Agent',
  数据: 'Intelligence Agent',
  平台: '主 Agent',
  Agent: '主 Agent',
};

export const MODULE_META: Record<string, { label: string; mark: string; desc: string }> = {
  '商品::选品': { label: '选品', mark: 'SL', desc: '商品抓取动作 → 商品候选库 → 查看候选库详情 → 转尽调' },
  '商品::尽调': { label: '尽调', mark: 'DD', desc: '候选商品尽调子模块 · 测算 / 风控 / 结论 / 留痕' },
  '商品::公司商品库': { label: '公司商品库', mark: 'SP', desc: '尽调保存 / 手动上传 → 商品库 / 手动上传商品 / 商品详情' },
  '营销::营销增长': { label: '营销增长', mark: 'MK', desc: '广告 / 复盘参考库 / 邮件营销' },
};

export const PAGES: PageDef[] = [
  {
    id: 'workbench', domain: '工作', name: '工作台', type: 'dashboard', path: '/workbench', prd: 'F14 · P0',
    desc: '今日概览 · 待办 · 站点表现 · Agent 建议', actions: ['抓取商品', '生成广告'],
    kpis: [['今日 GMV', '$128,400', '+8.2%'], ['订单', '1,842', '+5.1%'], ['广告花费', '$41,200', '+12.4%'], ['ROAS', '2.1', '-0.2'], ['待办', '12', '3 个高优先']],
    columns: ['站点', '运营', 'GMV', 'ROAS', '库存预警', '状态'],
    rows: [['S01', '张三', '$12,400', '2.3', '2', '正常'], ['S02', '李四', '$9,800', '1.9', '0', '关注'], ['S03', '王五', '$8,200', '2.0', '1', '正常'], ['S04', '赵六', '$7,100', '1.6', '3', '异常']],
    todo: [['待确认', '3 个商品解析置信度低', '商品 / 商品候选库'], ['待审批', '2 个广告暂停态发布', '营销 / 广告'], ['超 SLA', '5 个客服会话超时', '客服 / 会话'], ['已完成', '今日抓取 42 个商品', '商品 / 商品抓取动作']],
  },
  { id: 'product-discovery', domain: '商品', group: '选品', name: '商品抓取动作', type: 'selection-crawl', prd: 'F1 · P0', desc: '来源差异化查询 → 抓取 → AI 解析 → 去重 → 预览 → 人工确认入候选库', actions: [] },
  { id: 'product-candidates', domain: '商品', group: '选品', name: '商品候选库', type: 'selection-candidates', prd: 'F1 · P0', desc: '候选商品信息 · 来源 · 价格 · 置信度 · 去重 · 批量转尽调', actions: [] },
  { id: 'product-candidate-detail', domain: '商品', group: '选品', name: '查看候选库详情', type: 'selection-candidate-detail', prd: 'F1 · P0', desc: '查看候选商品完整信息：来源、价格、字段置信度、去重、关联尽调与下一步动作', actions: [] },
  { id: 'product-due-diligence', domain: '商品', group: '尽调', name: '尽调', type: 'selection-dd', prd: 'F2 · P0', desc: '成本与利润测算、风险检查、AI 建议 vs 运营建议；保存后生成尽调历史记录', actions: [] },
  {
    id: 'product-dd-records', domain: '商品', group: '尽调', name: '尽调历史记录', type: 'list', prd: 'F2 · P0', desc: '历史尽调记录列表 · 查看尽调详情 · 按建议保存到商品库', actions: ['导出历史'],
    filters: ['全部', '草稿', '待确认', '已入商品库', '已退回候选'],
    columns: ['记录编号', '候选商品', '潜力分', '预估毛利', '建议售价', '运营结论', '状态'],
    rows: [['DD-2001', 'Example A', '86', '$11.09', '$21.99', '—', '草稿'], ['DD-2002', 'Example E', '92', '$17.79', '$31.99', '可上架', '待确认'], ['DD-2003', 'Example G', '62', '$8.90', '$24.99', '不建议', '已退回候选'], ['DD-2004', 'Example C', '84', '$6.10', '$13.99', '可上架', '已入商品库']],
    side: { title: '尽调记录', items: [['记录','DD-2001'], ['候选','Example A'], ['状态','草稿'], ['下一步','继续尽调']], actions: ['查看详情'] },
  },
  { id: 'product-dd-detail', domain: '商品', group: '尽调', name: '尽调详情', type: 'selection-dd-detail', prd: 'F2 · P0', desc: '只读查看尽调记录：测算结果、风险检查、AI 建议、运营建议与留痕', actions: [] },
  {
    id: 'product-products', domain: '商品', group: '公司商品库', name: '商品库', type: 'product-library', prd: 'F3 · P0', desc: '公司商品库 · 通过尽调保存或手动上传入库 · 保留来源与尽调记录引用', actions: [],
  },
  { id: 'product-manual-upload', domain: '商品', group: '公司商品库', name: '手动上传商品', type: 'product-manual-upload', prd: 'F3 · P0', desc: '手动上传商品 · 自主研发直接上传 · 免尽调免审核 · 保留上传留痕', actions: [] },
  { id: 'product-detail', domain: '商品', group: '公司商品库', name: '商品详情', type: 'product-detail', prd: 'F3 · P0', desc: '查看商品库中商品：来源、成本售价、Listing、关联尽调与操作留痕', actions: [] },
  {
    id: 'product-content', domain: '商品', name: '详情页', type: 'editor', prd: 'F4 · P0', desc: '商品信息 + 站点 SEO → 详情页草稿（引用素材库）', actions: ['生成草稿', '确认发布'],
    sections: [
      { title: '商品信息', fields: [['商品', 'Example A'], ['卖点', '轻便 / 耐用 / 高性价比'], ['目标站点', 'S01']] },
      { title: '站点 SEO', fields: [['标题', 'Example A - 轻便家用'], ['关键词', 'example, home, lightweight'], ['描述', '...']] },
      { title: '详情页草稿', fields: [['版本', 'v3'], ['合规检查', '通过'], ['引用素材', '来自素材库（3 个）']] },
    ],
    aside: { title: 'SEO 与检查', items: [['站点 SEO', '已配置'], ['素材引用', '3 个'], ['SEO 检查', '通过'], ['合规', '通过']], actions: ['预览详情页', '去素材生成', '确认发布'] },
  },
  { id: 'product-media-gen', domain: '商品', name: '素材生成', type: 'media-gen', prd: 'F4 · P0', desc: '商品信息 + 参考图片 + 素材风格 + 背景设置 → ComfyUI 候选素材 → 人工挑选入库', actions: ['保存草稿', '开始生成'] },
  {
    id: 'product-listing', domain: '商品', name: '上架', type: 'matrix', prd: 'F5 · P0', desc: '商品 × 店铺 · Listing 状态 · 失败重试', actions: ['批量发布', '批量下架'],
    storeColumns: ['S01', 'S02', 'S03'],
    matrixRows: [['Example A', ['ok', 'ok', 'wait']], ['Example B', ['ok', 'bad', 'wait']], ['Example C', ['wait', 'wait', 'wait']]],
  },
  {
    id: 'marketing-ads', domain: '营销', name: '广告', type: 'marketing-ads', prd: 'F6 · P0', desc: 'AI 广告草稿 → 合规与人工确认 → 提交审批 → 暂停态发布；开启由运营在平台后台手动完成', actions: [],
  },
  { id: 'marketing-review', domain: '营销', name: '复盘参考库', type: 'marketing-review', prd: 'F7 · P0', desc: '投放指标复盘 · AI 诊断建议（带依据 / 样本 / 置信度）· 加入参考库 · 人工决策', actions: [] },
  { id: 'marketing-email', domain: '营销', name: '邮件营销', type: 'marketing-email', prd: 'F8 · P2', desc: '人群与模板 → 发送前检查（域名认证 / 退订抑制 / 频控）→ 人工审批 → 平台发信', actions: [] },
  {
    id: 'trade-orders', domain: '交易', name: '订单', type: 'list', prd: 'F9 · P1', desc: '订单 · 状态 · 履约 · 物流', actions: ['同步订单', '导出'],
    filters: ['店铺', '状态', '日期', '风险'],
    columns: ['订单号', '店铺', '客户', '金额', '状态', '物流'],
    rows: [['SO-8821', 'S01', 'C-102', '$59.98', '待发货', '未生成'], ['SO-8822', 'S01', 'C-103', '$24.00', '已发货', 'SF123...'], ['SO-8823', 'S02', 'C-104', '$19.99', '异常', '—']],
    side: { title: '订单详情', items: [['客户', 'C-102'], ['商品', 'Example A × 3'], ['支付', '已支付'], ['风险', '低'], ['履约', '待拣货']], actions: ['履约', '标记异常'] },
  },
  {
    id: 'trade-purchase', domain: '交易', name: '采购', type: 'list', prd: 'F10 · P1', desc: '国内备货 · 审批 · 到货', actions: ['新建采购', '批量审批'],
    filters: ['状态', '供应商', '日期'],
    columns: ['采购单', '供应商', 'SKU', '数量', '金额', '状态'],
    rows: [['PO-102', '供应商 A', 'SKU-001', '200', '$3,200', '待审批'], ['PO-101', '供应商 B', 'SKU-014', '80', '$1,120', '已审批'], ['PO-100', '供应商 A', 'SKU-009', '150', '$2,400', '已入库']],
    side: { title: '采购详情', items: [['采购单', 'PO-102'], ['供应商', '供应商 A'], ['补货点', '低于安全库存'], ['审批', '待平台审批']], actions: ['提交审批', '取消'] },
  },
  {
    id: 'trade-inventory', domain: '交易', name: '库存', type: 'list', prd: 'F10 · P1', desc: 'SKU · 仓库 · 可用 · 预留 · 安全库存 · 预警', actions: ['库存调整', '补货', '导出'],
    filters: ['SKU', '类目', '预警'],
    columns: ['SKU', '商品', '仓库', '可用', '预留', '安全库存', '状态'],
    rows: [['SKU-001', 'Example A', '国内单仓', '320', '40', '100', '正常'], ['SKU-014', 'Example B', '国内单仓', '28', '20', '80', '缺货'], ['SKU-009', 'Example C', '国内单仓', '640', '0', '120', '正常']],
    side: { title: '库存详情', items: [['SKU', 'SKU-001'], ['可用', '320'], ['预留', '40'], ['安全库存', '100'], ['预警', '无']], actions: ['调整库存', '查看流水'] },
  },
  {
    id: 'trade-fulfillment', domain: '交易', name: '履约', type: 'list', prd: 'F9 · P1', desc: '订单 · 拣货 · 打包 · 发货 · 运单 · 轨迹', actions: ['拣货', '发货', '打印', '回写'],
    filters: ['状态', '承运商', '日期'],
    columns: ['订单号', '拣货', '打包', '发货', '运单', '状态'],
    rows: [['SO-8821', '待拣货', '—', '—', '—', '待处理'], ['SO-8822', '已完成', '已完成', '已发货', 'SF123...', '已发货'], ['SO-8824', '已拣货', '待打包', '—', '—', '处理中']],
    side: { title: '履约详情', items: [['订单', 'SO-8821'], ['包裹', '1'], ['承运商', '待选择'], ['轨迹', '—']], actions: ['生成运单', '标记发货'] },
  },
  {
    id: 'trade-aftersales', domain: '交易', name: '售后', type: 'list', prd: 'F11 · P1', desc: '售后单 · 订单 · 客户 · 类型 · 金额 · 状态', actions: ['审核', '审批', '退款'],
    filters: ['状态', '类型', '日期'],
    columns: ['售后单', '订单', '客户', '类型', '金额', '状态'],
    rows: [['AS-301', 'SO-8821', 'C-102', '未收到货', '$59.98', '待审批'], ['AS-300', 'SO-8790', 'C-098', '质量问题', '$24.00', '处理中'], ['AS-299', 'SO-8755', 'C-081', '仅退款', '$19.99', '已完成']],
    side: { title: '售后详情', items: [['售后单', 'AS-301'], ['订单', 'SO-8821'], ['原因', '未收到货'], ['审批', '待财务/负责人审批'], ['退款', '不可自动']], actions: ['提交审批', '拒绝'] },
  },
  { id: 'service-inbox', domain: '客服', name: '客服会话', type: 'inbox', prd: 'F12 · P1', desc: '统一收件箱 · 会话 · 工单 · 客户上下文', actions: ['新建会话', '转工单'] },
  {
    id: 'service-tickets', domain: '客服', name: '工单', type: 'list', prd: 'F12 · P1', desc: '工单 · SLA · 负责人 · 状态', actions: ['新建工单', '分配工单'],
    filters: ['状态', 'SLA', '负责人'],
    columns: ['工单号', '客户', '类型', 'SLA', '状态', '负责人'],
    rows: [['TK-501', 'C-102', '物流咨询', '2h', '处理中', '客服 A'], ['TK-500', 'C-103', '退款售后', '4h', '待处理', '客服 B'], ['TK-499', 'C-081', '商品咨询', '24h', '已完成', '客服 A']],
    side: { title: '工单详情', items: [['工单号', 'TK-501'], ['客户', 'C-102'], ['类型', '物流咨询'], ['SLA', '2h'], ['会话', '查看会话']], actions: ['回复', '关闭'] },
  },
  { id: 'service-customer360', domain: '客服', name: '客户 360', type: 'detail', prd: 'F12 · P1', desc: '档案 · 身份 · 订单 · 会话 · 工单 · 黑名单', actions: ['合并身份', '加入黑名单', '导出'] },
  {
    id: 'finance-assignment', domain: '财务', name: '站点归属', type: 'list', prd: 'F13 · P1', desc: '站点 · 运营 · 期间状态', actions: ['分配运营', '生成快照'],
    filters: ['期间', '运营'],
    columns: ['站点', '运营', '期间', '状态', '更新时间'],
    rows: [['S01', '张三', '2026-11', '生效', '11-18'], ['S02', '李四', '2026-11', '生效', '11-18'], ['S03', '王五', '2026-11', '待确认', '11-18']],
    side: { title: '归属详情', items: [['站点', 'S01'], ['运营', '张三'], ['期间', '2026-11'], ['快照', '已生成']], actions: ['查看历史', '生成快照'] },
  },
  {
    id: 'finance-recharge', domain: '财务', name: '充值管理', type: 'list', prd: 'F13 · P1', desc: '充值提报 · 审批 · 统一充值 · 分摊', actions: ['新建提报', '审批', '分摊'],
    filters: ['状态', '日期', '店铺'],
    columns: ['提报单', '站点', '运营', '金额', '状态'],
    rows: [['RC-201', 'S01', '张三', '$2,000', '待审批'], ['RC-200', 'S02', '李四', '$1,500', '已审批'], ['RC-199', 'S01', '张三', '$800', '已分摊']],
    side: { title: '充值详情', items: [['提报单', 'RC-201'], ['站点', 'S01'], ['金额', '$2,000'], ['审批', '待审批']], actions: ['提交审批', '查看审批单'] },
  },
  {
    id: 'finance-cost', domain: '财务', name: '成本', type: 'list', prd: 'F13 · P1', desc: '商品 / 物流 / 平台 / 其他成本', actions: ['导入成本', '调整', '导出'],
    filters: ['类型', '站点', '期间'],
    columns: ['类型', '站点', 'SKU', '金额', '期间', '来源'],
    rows: [['商品成本', 'S01', 'SKU-001', '$6.80', '2026-11', '商品库'], ['物流成本', 'S01', 'SKU-001', '$2.10', '2026-11', '物流导入'], ['平台费', 'S01', '—', '$3,200', '2026-11', '平台账单'], ['退款', 'S01', '—', '$120', '2026-11', '订单事件']],
    side: { title: '成本明细', items: [['类型', '商品成本'], ['SKU', 'SKU-001'], ['金额', '$6.80'], ['期间', '2026-11'], ['来源', '商品库']], actions: ['调整', '查看来源'] },
  },
  {
    id: 'finance-profit', domain: '财务', name: '利润', type: 'dashboard', prd: 'F13 · P1', desc: '销售额 · 广告费 · 成本 · 物流 · 退款 · 净利润', actions: ['导出', '下钻'],
    filters: ['期间', '站点'],
    kpis: [['销售额', '$300,000', '+6.1%'], ['广告费', '$120,000', '+8.4%'], ['成本', '$124,000', '+3.2%'], ['净利润', '$32,520', '-2.3%']],
    columns: ['站点', '销售额', '广告费', '成本', '退款', '净利润'],
    rows: [['S01', '$120,000', '$41,000', '$52,000', '$1,200', '$25,800'], ['S02', '$98,000', '$33,000', '$44,000', '$800', '$20,200'], ['S03', '$82,000', '$28,000', '$36,000', '$500', '$17,500']],
  },
  {
    id: 'finance-commission', domain: '财务', name: '提成', type: 'list', prd: 'F13 · P1', desc: '净利润 × 8% · 月结 · 审批', actions: ['计算提成', '提交审批'],
    filters: ['期间', '运营'],
    columns: ['运营', '站点', '净利润', '提成 8%', '期间', '状态'],
    rows: [['张三', 'S01', '$25,800', '$2,064', '2026-11', '待确认'], ['李四', 'S02', '$20,200', '$1,616', '2026-11', '待确认'], ['王五', 'S03', '$17,500', '$1,400', '2026-11', '已通过']],
    side: { title: '结算详情', items: [['口径版本', 'v1.2'], ['期间', '2026-11'], ['对账差异', '2 条'], ['审批', '小组负责人']], actions: ['查看口径', '提交审批'] },
  },
  {
    id: 'finance-reconcile', domain: '财务', name: '对账', type: 'list', prd: 'F13 · P1', desc: '批次 · 差异 · 处理', actions: ['开始对账', '导出差异'],
    filters: ['期间', '类型', '状态'],
    columns: ['批次', '报表', '差异', '状态', '更新时间'],
    rows: [['REC-01', '2026-11 利润', '2', '待处理', '11-18'], ['REC-02', '2026-11 提成', '0', '已完成', '11-18'], ['REC-03', '2026-10 成本', '5', '已完成', '11-01']],
    side: { title: '差异明细', items: [['批次', 'REC-01'], ['差异', '退款跨期 2 条'], ['影响', '净利润 -$120'], ['处理', '待财务确认']], actions: ['标记已处理', '导出'] },
  },
  {
    id: 'data-dashboard', domain: '数据', name: '经营看板', type: 'dashboard', prd: 'F14 · P0', desc: 'GMV · 订单 · 广告 · 利润 · 排名', actions: ['导出', '下钻'],
    filters: ['期间', '站点'],
    kpis: [['GMV', '$300,000', '+6.1%'], ['订单', '18,420', '+5.0%'], ['广告花费', '$120,000', '+8.4%'], ['ROAS', '2.1', '-0.2'], ['净利润', '$46,000', '-2.3%']],
    columns: ['站点', 'GMV', 'ROAS', '广告费', '净利润', '排名'],
    rows: [['S01', '$120,000', '2.3', '$41,000', '$25,800', '1'], ['S02', '$98,000', '1.9', '$33,000', '$20,200', '2'], ['S03', '$82,000', '2.0', '$28,000', '$17,500', '3']],
  },
  {
    id: 'data-funnel', domain: '数据', name: '站内漏斗', type: 'dashboard', prd: 'F14 · P0', desc: '流量 → 加购 → 下单 → 支付', actions: ['对比', '下钻'],
    filters: ['站点', '日期', '渠道'],
    kpis: [['访问', '120,000', '+3.2%'], ['加购', '18,000', '+1.8%'], ['下单', '6,200', '-2.1%'], ['支付', '5,800', '-1.9%'], ['转化率', '4.8%', '-0.2%']],
    columns: ['步骤', '人数', '转化率', '环比'],
    rows: [['访问', '120,000', '—', '+3.2%'], ['加购', '18,000', '15.0%', '+1.8%'], ['下单', '6,200', '34.4%', '-2.1%'], ['支付', '5,800', '93.5%', '-1.9%']],
  },
  { id: 'data-semantic', domain: '数据', name: '语义问答', type: 'chat', prd: 'F16 · P1', desc: '自然语言问数 · 语义层 · 依据 · 下钻', actions: ['保存为报告', '问 Agent'], question: 'S01 最近 7 天 ROAS 下降的原因是什么？', metrics: [['ROAS', '1.9', '-18%'], ['花费', '$12,400', '+12%'], ['转化', '182', '-9%']], answer: '素材 A 点击率下降；Meta 账户 B 花费上升；客单价持平。', evidence: '语义层 v1.2 · 2026-11-11..18 · 样本 7 天' },
  {
    id: 'data-semantic-layer', domain: '数据', name: '指标口径 / 语义层', type: 'list', prd: 'F16 · P1', desc: '指标定义 · 版本 · owner · 权限 · 血缘', actions: ['新增指标', '发布版本'],
    filters: ['主题', '状态', 'owner'],
    columns: ['指标', '口径版本', 'owner', '维度', '状态', '更新时间'],
    rows: [['GMV', 'v1.2', '数据组', '站点/期间', '生效', '11-18'], ['净利润', 'v1.2', '财务', '站点/期间', '生效', '11-18'], ['广告费', 'v1.1', '营销', '站点/平台', '生效', '11-10'], ['提成', 'v1.2', '财务', '运营/期间', '草稿', '11-18']],
    side: { title: '指标详情', items: [['指标', '净利润'], ['定义', '销售额 - 广告费 - 成本 - 物流 - 退款'], ['版本', 'v1.2'], ['owner', '财务'], ['权限', '按站点'], ['血缘', '订单/广告/成本/退款']], actions: ['查看血缘', '发布版本'] },
  },
  { id: 'platform-login', domain: '平台', group: '登录认证', name: '登录', type: 'auth-login', path: '/login', prd: 'F15 · P0', desc: '账号密码 / SSO 登录 · 忘记密码 · 失败提示 · 登录审计', actions: [] },
  { id: 'platform-forgot', domain: '平台', group: '登录认证', name: '忘记密码', type: 'auth-forgot', path: '/forgot-password', prd: 'F15 · P0', desc: '输入邮箱发送重置链接（不暴露账号是否存在）', actions: [] },
  { id: 'platform-reset', domain: '平台', group: '登录认证', name: '重置密码', type: 'auth-reset', path: '/reset-password', prd: 'F15 · P0', desc: '新密码 + 确认 · 强度校验 · token 失效提示', actions: [] },
  { id: 'platform-sso', domain: '平台', group: '登录认证', name: 'SSO/OIDC 回调', type: 'auth-sso', path: '/auth/callback', prd: 'F15 · P0', desc: '处理 OIDC Code + PKCE · 换取会话 · state/nonce 校验', actions: [] },
  { id: 'platform-mfa', domain: '平台', group: '登录认证', name: '二次验证', type: 'auth-mfa', path: '/mfa', prd: 'F15 · P0', desc: 'TOTP/验证码 · 失败次数限制', actions: [] },
  { id: 'platform-first-login', domain: '平台', group: '登录认证', name: '首次登录/强制改密', type: 'auth-first-login', path: '/first-login', prd: 'F15 · P0', desc: '临时密码首次登录强制改密', actions: [] },
  { id: 'platform-403', domain: '平台', group: '登录认证', name: '无权访问', type: 'auth-403', path: '/403', prd: 'F15 · P0', desc: '无权限说明、返回工作台/切换账号', actions: [] },
  { id: 'platform-404', domain: '平台', group: '登录认证', name: '页面不存在', type: 'auth-404', path: '/404', prd: 'F15 · P0', desc: '页面不存在，返回工作台', actions: [] },
  {
    id: 'platform-connections', domain: '平台', name: '连接', type: 'list', prd: 'F15 · P0', desc: 'Shopify / 广告 / 物流 / 邮件连接', actions: ['新增连接', '批量同步'],
    filters: ['平台', '状态'],
    columns: ['平台', '店铺', '状态', '最后同步', '错误'],
    rows: [['Shopify', 'S01', '正常', '11-18 10:40', '—'], ['Meta', 'S01', '正常', '11-18 10:30', '—'], ['Shopify', 'S02', '异常', '11-18 09:10', 'token 过期'], ['物流', 'S01', '正常', '11-18 10:20', '—']],
    side: { title: '连接详情', items: [['平台', 'Shopify'], ['店铺', 'S01'], ['API 版本', '2026-10'], ['限流', '正常'], ['错误', '无']], actions: ['重新授权', '立即同步'] },
  },
  {
    id: 'platform-users', domain: '平台', name: '用户与权限', type: 'list', prd: 'F15 · P0', desc: '用户 · 角色 · 站点范围', actions: ['邀请用户', '批量停用'],
    filters: ['角色', '状态'],
    columns: ['用户', '角色', '站点', '状态', '最近登录'],
    rows: [['张三', '运营', 'S01, S02', '正常', '11-18 10:20'], ['李四', '采购', '全部', '正常', '11-18 09:50'], ['王五', '客服', 'S01', '停用', '11-10 16:00']],
    side: { title: '权限详情', items: [['角色', '运营'], ['站点', 'S01, S02'], ['数据范围', '按站点'], ['审批', '无'], ['最近登录', '今天']], actions: ['编辑权限', '停用'] },
  },
  {
    id: 'platform-approvals', domain: '平台', name: '审批中心', type: 'approval', prd: 'F15 · P0', desc: '采购 / 退款 / 充值 / 发布 / Skill', actions: ['批量通过'],
    filters: ['类型', '状态', '日期'],
    items: [['采购单 PO-102', '高风险', '李四'], ['广告发布 AD-88', 'R2', '张三'], ['提成结算 2026-11', 'R2', '财务'], ['Skill 发布 ad_launch', 'R2', 'Marketing']],
    detail: [['对象', '采购单 PO-102'], ['申请人', '李四'], ['风险', 'R3'], ['影响', '金额 $12,000 / 供应商 A'], ['理由', '安全库存低于补货点']],
    timeline: ['提交', '审批中'],
  },
  {
    id: 'platform-scheduler', domain: '平台', name: '调度', type: 'list', prd: 'F15 · P0', desc: '任务 · 队列 · 计划 · 重试', actions: ['立即运行', '暂停'],
    filters: ['队列', '状态'],
    columns: ['任务', '队列', '计划', '上次运行', '状态'],
    rows: [['商品抓取', 'product.crawl', '每 2h', '10:00 成功', '正常'], ['广告采数', 'integrations', '每天 02:00', '02:00 成功', '正常'], ['月结', 'finance.scheduled', '每月 1 日', '11-01 成功', '正常'], ['素材生成', 'product.media', '按队列', '10:20 运行中', '运行中']],
    side: { title: '运行详情', items: [['队列', 'product.crawl'], ['并发', '5'], ['上次耗时', '4m 12s'], ['失败', '0'], ['下次', '12:00']], actions: ['立即运行', '查看日志'] },
  },
  {
    id: 'platform-migration', domain: '平台', name: '迁移', type: 'wizard', prd: 'F15 · P0', desc: '店小秘 → 自建 ERP · 映射 · 对账', actions: ['开始迁移', '暂停'],
    steps: ['来源', '映射', '预览', '执行', '对账'], current: 1,
    fields: [['来源', '店小秘'], ['目标', '自建 ERP'], ['数据范围', '商品 / 订单 / 客户 / 库存'], ['并行运行', '开启']],
  },
  {
    id: 'platform-skills', domain: '平台', name: 'Skill 管理', type: 'list', prd: '架构扩展', desc: 'Agent 能力定义 · 版本 · 评测 · 发布审批（架构扩展）', actions: ['新建 Skill', '批量审批'],
    filters: ['状态', 'owner', '风险'],
    columns: ['Skill', '版本', 'owner', '风险', '状态', '更新时间'],
    rows: [['ad_launch', '1.3.0', 'Marketing', 'R2', '生效', '11-18'], ['due_diligence', '1.2.0', 'Product', 'R1', '生效', '11-17'], ['semantic_qa', '1.0.0', 'Intelligence', 'R0', '评测中', '11-18']],
    side: { title: 'Skill 详情', items: [['Skill', 'ad_launch'], ['版本', '1.3.0'], ['风险', 'R2'], ['审批', '小组负责人'], ['评测', '通过'], ['工具', 'PublishAdPaused']], actions: ['查看评测', '提交审批'] },
  },
  {
    id: 'agent-copilot', domain: 'Agent', name: 'Agent 副驾驶', type: 'chat', prd: 'Agent · 跨域', desc: '上下文 · Agent 切换 · 建议 · 任务卡 · 审批', actions: ['新会话'],
    question: '把这个商品做尽调并上架到 S01',
    metrics: [['当前 Agent', 'Product Agent', 'direct'], ['上下文', '商品 P123', 'S01'], ['任务', '3/4', '待审批']],
    answer: '已路由到 Product Agent（direct）。尽调：建议售价 $21.99，风险低，置信度 0.82；详情页：草稿已生成；上架：需要审批。',
    evidence: '上下文：商品 P123 · 站点 S01 · 来源 商品详情页',
  },
];

export const PAGE_BY_ID: Record<string, PageDef> = Object.fromEntries(PAGES.map((p) => [p.id, p]));
export const PAGE_BY_PATH: Record<string, PageDef> = Object.fromEntries(PAGES.map((p) => [p.path || `/${p.id}`, p]));
export const AUTH_TYPES = new Set(['auth-login', 'auth-forgot', 'auth-reset', 'auth-sso', 'auth-mfa', 'auth-first-login', 'auth-403', 'auth-404']);
