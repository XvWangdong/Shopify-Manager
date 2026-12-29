export type ApiEnvelope<T> = {
  code: string;
  message: string;
  data: T;
  request_id?: string;
  trace_id?: string;
};

export type PageResult<T> = {
  items: T[];
  page: number;
  page_size: number;
  total: number;
  has_next?: boolean;
};

export type Dict = Record<string, any>;
export type ListParams = Dict;

export class ApiError extends Error {
  code: string;
  status: number;
  details?: any;

  constructor(code: string, message: string, status = 0, details?: any) {
    super(message);
    this.name = 'ApiError';
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

const API_ROOT = (((import.meta as any).env?.VITE_API_BASE as string | undefined) || '/api/v1').replace(/\/$/, '');

export function newIdempotencyKey(prefix = 'web'): string {
  const uuid = (globalThis as any).crypto?.randomUUID?.();
  const fallback = `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  return `${prefix}-${uuid || fallback}`;
}

type RequestOptions = {
  method?: string;
  body?: any;
  form?: FormData;
  idempotencyKey?: string;
  headers?: Record<string, string>;
  signal?: AbortSignal;
};

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json', ...(options.headers || {}) };
  let body: BodyInit | undefined;
  if (options.form) {
    body = options.form;
  } else if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(options.body);
  }
  if (options.idempotencyKey) {
    headers['Idempotency-Key'] = options.idempotencyKey;
  }
  const method = options.method || (body !== undefined ? 'POST' : 'GET');
  let response: Response;
  try {
    response = await fetch(`${API_ROOT}${path}`, { method, headers, body, signal: options.signal });
  } catch (err: any) {
    if (err?.name === 'AbortError') throw err;
    throw new ApiError('NETWORK_ERROR', '无法连接后端服务，请确认后端已启动', 0);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  const text = await response.text();
  let payload: any = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = null;
    }
  }
  if (!response.ok || (payload && typeof payload === 'object' && payload.code && payload.code !== 'OK')) {
    throw new ApiError(
      payload?.code || `HTTP_${response.status}`,
      payload?.message || `请求失败（HTTP ${response.status}）`,
      response.status,
      payload?.details,
    );
  }
  return (payload && typeof payload === 'object' && 'data' in payload ? payload.data : payload) as T;
}

export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    const details = Array.isArray(err.details)
      ? err.details
          .map((item: any) => (typeof item === 'string' ? item : item?.message || item?.field || ''))
          .filter(Boolean)
          .join('；')
      : '';
    const base = err.status === 0 ? err.message : `${err.message}（${err.code}）`;
    return details ? `${base}：${details}` : base;
  }
  return err instanceof Error ? err.message : String(err);
}

function qs(params?: Dict): string {
  if (!params) return '';
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === null || value === '') return;
    search.append(key, String(value));
  });
  const text = search.toString();
  return text ? `?${text}` : '';
}

// ---------------------------------------------------------------- stores/shared

export type Store = {
  id: string;
  code: string;
  name: string;
  platform?: string;
  timezone?: string;
  currency?: string;
  status?: string;
  [key: string]: any;
};

export function listStores(params: { status?: string; page?: number; page_size?: number } = {}) {
  return apiRequest<PageResult<Store>>(`/shared/stores${qs({ page_size: 100, ...params })}`);
}

export function uploadSharedFile(
  file: File | Blob,
  options: { purpose?: string; storeId?: string; isShared?: boolean; filename?: string; idempotencyKey?: string } = {},
) {
  const form = new FormData();
  const name = options.filename || (file as File).name || 'upload.bin';
  form.append('file', file, name);
  form.append('purpose', options.purpose || 'product_upload');
  if (options.storeId) form.append('store_id', options.storeId);
  if (options.isShared) form.append('is_shared', 'true');
  return apiRequest<Dict>('/shared/files', {
    form,
    idempotencyKey: options.idempotencyKey || newIdempotencyKey('upload'),
  });
}

// ---------------------------------------------------------------- crawl

export type CrawlTemplate = Dict;
export type CrawlTask = Dict;
export type CrawlPreviewItem = Dict;

export function listCrawlTemplates(params: Dict = {}) {
  return apiRequest<PageResult<CrawlTemplate>>(`/product/crawl-templates${qs(params)}`);
}
export function createCrawlTemplate(body: Dict) {
  return apiRequest<CrawlTemplate>('/product/crawl-templates', { body, idempotencyKey: newIdempotencyKey('crawl-tpl') });
}
export function deleteCrawlTemplate(templateId: string) {
  return apiRequest<void>(`/product/crawl-templates/${encodeURIComponent(templateId)}`, { method: 'DELETE' });
}
export function createCrawlTask(body: Dict) {
  return apiRequest<CrawlTask>('/product/crawl-tasks', { body, idempotencyKey: newIdempotencyKey('crawl') });
}
export function listCrawlTasks(params: Dict = {}) {
  return apiRequest<PageResult<CrawlTask>>(`/product/crawl-tasks${qs(params)}`);
}
export function getCrawlTask(taskId: string) {
  return apiRequest<CrawlTask>(`/product/crawl-tasks/${encodeURIComponent(taskId)}`);
}
export function getCrawlPreview(taskId: string, params: Dict = {}) {
  return apiRequest<PageResult<CrawlPreviewItem>>(`/product/crawl-tasks/${encodeURIComponent(taskId)}/preview${qs(params)}`);
}
export function confirmCrawlTask(taskId: string, body: Dict) {
  return apiRequest<Dict>(`/product/crawl-tasks/${encodeURIComponent(taskId)}/actions/confirm`, {
    body,
    idempotencyKey: newIdempotencyKey('crawl-confirm'),
  });
}
export function cancelCrawlTask(taskId: string) {
  return apiRequest<CrawlTask>(`/product/crawl-tasks/${encodeURIComponent(taskId)}/actions/cancel`, { method: 'POST' });
}
export function discardCrawlTask(taskId: string) {
  return apiRequest<CrawlTask>(`/product/crawl-tasks/${encodeURIComponent(taskId)}/actions/discard`, { method: 'POST' });
}

// ---------------------------------------------------------------- candidates

export type Candidate = Dict;

export function listCandidates(params: Dict = {}) {
  return apiRequest<PageResult<Candidate>>(`/product/candidates${qs(params)}`);
}
export function getCandidatesSummary(params: Dict = {}) {
  return apiRequest<Dict>(`/product/candidates/summary${qs(params)}`);
}
export function getCandidate(candidateId: string) {
  return apiRequest<Candidate>(`/product/candidates/${encodeURIComponent(candidateId)}`);
}
export function transferCandidateToDd(candidateId: string, body: Dict = {}) {
  return apiRequest<Dict>(`/product/candidates/${encodeURIComponent(candidateId)}/actions/transfer-to-dd`, { body });
}
export function requestCandidateManualReview(candidateId: string, body: Dict = {}) {
  return apiRequest<Candidate>(`/product/candidates/${encodeURIComponent(candidateId)}/actions/request-manual-review`, { body });
}
export function markCandidateDuplicate(candidateId: string, body: Dict = {}) {
  return apiRequest<Candidate>(`/product/candidates/${encodeURIComponent(candidateId)}/actions/mark-duplicate`, { body });
}
export function batchTransferCandidatesToDd(body: { ids: string[] }) {
  return apiRequest<Dict>('/product/candidates/actions/batch-transfer-dd', { body });
}
export function batchMarkCandidatesDuplicate(body: { ids: string[]; note?: string }) {
  return apiRequest<Dict>('/product/candidates/actions/batch-mark-duplicate', { body });
}
export function getCandidateRawArtifacts(candidateId: string) {
  return apiRequest<Dict>(`/product/candidates/${encodeURIComponent(candidateId)}/raw-artifacts`);
}

// ---------------------------------------------------------------- due diligence

export type DueDiligence = Dict;

export function listDueDiligences(params: Dict = {}) {
  return apiRequest<PageResult<DueDiligence>>(`/product/due-diligences${qs(params)}`);
}
export function getDueDiligenceSummary(params: Dict = {}) {
  return apiRequest<Dict>(`/product/due-diligences/summary${qs(params)}`);
}
export function createDueDiligence(body: Dict) {
  return apiRequest<DueDiligence>('/product/due-diligences', { body });
}
export function getDueDiligence(ddId: string) {
  return apiRequest<DueDiligence>(`/product/due-diligences/${encodeURIComponent(ddId)}`);
}
export function patchDueDiligence(ddId: string, body: Dict) {
  return apiRequest<DueDiligence>(`/product/due-diligences/${encodeURIComponent(ddId)}`, { method: 'PATCH', body });
}
export function generateDueDiligenceAi(ddId: string, body: Dict = {}) {
  return apiRequest<Dict>(`/product/due-diligences/${encodeURIComponent(ddId)}/actions/generate-ai`, {
    body,
    idempotencyKey: newIdempotencyKey('dd-ai'),
  });
}
export function saveDueDiligenceDraft(ddId: string, body: Dict = {}) {
  return apiRequest<DueDiligence>(`/product/due-diligences/${encodeURIComponent(ddId)}/actions/save-draft`, { body });
}
export function submitDueDiligence(ddId: string, body: Dict = {}) {
  return apiRequest<DueDiligence>(`/product/due-diligences/${encodeURIComponent(ddId)}/actions/submit`, { body });
}
export function returnDueDiligence(ddId: string, body: Dict = {}) {
  return apiRequest<DueDiligence>(`/product/due-diligences/${encodeURIComponent(ddId)}/actions/return-to-candidate`, { body });
}
export function saveDueDiligenceToLibrary(ddId: string, body: Dict = {}) {
  return apiRequest<Dict>(`/product/due-diligences/${encodeURIComponent(ddId)}/actions/save-to-library`, {
    body,
    idempotencyKey: newIdempotencyKey('dd-save'),
  });
}
export function adoptDueDiligenceSuggestedPrice(ddId: string, body: Dict = {}) {
  return apiRequest<DueDiligence>(`/product/due-diligences/${encodeURIComponent(ddId)}/actions/adopt-suggested-price`, { body });
}
export function getDueDiligenceEvidence(ddId: string) {
  return apiRequest<Dict>(`/product/due-diligences/${encodeURIComponent(ddId)}/evidence`);
}

// ---------------------------------------------------------------- catalog

export type Product = Dict;
export type Sku = Dict;
export type Asset = Dict;

export function listProducts(params: Dict = {}) {
  return apiRequest<PageResult<Product>>(`/product/products${qs(params)}`);
}
export function getProduct(productId: string) {
  return apiRequest<Product>(`/product/products/${encodeURIComponent(productId)}`);
}
export function patchProduct(productId: string, body: Dict) {
  return apiRequest<Product>(`/product/products/${encodeURIComponent(productId)}`, { method: 'PATCH', body });
}
export function manualUploadProduct(body: Dict) {
  return apiRequest<Dict>('/product/products/manual-uploads', { body });
}
export function getProductProvenance(productId: string) {
  return apiRequest<Dict>(`/product/products/${encodeURIComponent(productId)}/provenance`);
}
export function getProductAssets(productId: string, params: Dict = {}) {
  return apiRequest<Dict>(`/product/products/${encodeURIComponent(productId)}/assets${qs(params)}`);
}
export function getProductSkus(productId: string) {
  return apiRequest<Dict>(`/product/products/${encodeURIComponent(productId)}/skus`);
}
export function addProductSku(productId: string, body: Dict) {
  return apiRequest<Sku>(`/product/products/${encodeURIComponent(productId)}/skus`, { body });
}
export function getSiteSeo(storeId: string) {
  return apiRequest<Dict>(`/product/sites/${encodeURIComponent(storeId)}/seo`);
}
export function upsertSiteSeo(storeId: string, body: Dict) {
  return apiRequest<Dict>(`/product/sites/${encodeURIComponent(storeId)}/seo`, { method: 'PUT', body });
}

// ---------------------------------------------------------------- content

export type ContentDraft = Dict;

export function listProductContents(spuId: string, params: Dict = {}) {
  return apiRequest<PageResult<ContentDraft>>(`/product/products/${encodeURIComponent(spuId)}/contents${qs(params)}`);
}
export function generateProductContent(spuId: string, body: Dict) {
  return apiRequest<ContentDraft>(`/product/products/${encodeURIComponent(spuId)}/contents`, { body });
}
export function getContent(contentId: string) {
  return apiRequest<ContentDraft>(`/product/contents/${encodeURIComponent(contentId)}`);
}
export function patchContent(contentId: string, body: Dict) {
  return apiRequest<ContentDraft>(`/product/contents/${encodeURIComponent(contentId)}`, { method: 'PATCH', body });
}
export function checkContent(contentId: string) {
  return apiRequest<Dict>(`/product/contents/${encodeURIComponent(contentId)}/actions/check`, { method: 'POST' });
}
export function publishContent(contentId: string, body: Dict) {
  return apiRequest<ContentDraft>(`/product/contents/${encodeURIComponent(contentId)}/actions/publish`, { body });
}

// ---------------------------------------------------------------- media

export type MediaDraft = Dict;
export type MediaTask = Dict;
export type MediaCandidate = Dict;

export function listAssets(params: Dict = {}) {
  return apiRequest<PageResult<Asset>>(`/product/assets${qs(params)}`);
}
export function listMediaDrafts(params: Dict = {}) {
  return apiRequest<MediaDraft[]>(`/product/media-gen/drafts${qs(params)}`);
}
export function createMediaDraft(body: Dict) {
  return apiRequest<MediaDraft>('/product/media-gen/drafts', { body });
}
export function createMediaTask(body: Dict) {
  return apiRequest<MediaTask>('/product/media-gen/tasks', {
    body,
    idempotencyKey: newIdempotencyKey('media-task'),
  });
}
export function listMediaTasks(params: Dict = {}) {
  return apiRequest<PageResult<MediaTask>>(`/product/media-gen/tasks${qs(params)}`);
}
export function getMediaTask(taskId: string) {
  return apiRequest<MediaTask>(`/product/media-gen/tasks/${encodeURIComponent(taskId)}`);
}
export function cancelMediaTask(taskId: string) {
  return apiRequest<MediaTask>(`/product/media-gen/tasks/${encodeURIComponent(taskId)}/actions/cancel`, { method: 'POST' });
}
export function retryMediaCandidate(candidateId: string) {
  return apiRequest<MediaCandidate>(`/product/media-gen/candidates/${encodeURIComponent(candidateId)}/actions/retry`, { method: 'POST' });
}
export function rejectMediaCandidate(candidateId: string, body: Dict = {}) {
  return apiRequest<MediaCandidate>(`/product/media-gen/candidates/${encodeURIComponent(candidateId)}/actions/reject`, { body });
}
export function selectMediaCandidate(candidateId: string, body: Dict = {}) {
  return apiRequest<Dict>(`/product/media-gen/candidates/${encodeURIComponent(candidateId)}/actions/select`, { body });
}
export function mediaAiSuggest(body: Dict) {
  return apiRequest<Dict>('/product/media-gen/ai-suggest', { body });
}

// ---------------------------------------------------------------- listing

export type Listing = Dict;
export type ListingPublishRecord = Dict;

export function listListings(params: Dict = {}) {
  return apiRequest<PageResult<Dict>>(`/product/listings${qs(params)}`);
}
export function publishListings(body: Dict) {
  return apiRequest<Dict>('/product/listings/publish', {
    body,
    idempotencyKey: newIdempotencyKey('listing-publish'),
  });
}
export function getListing(listingId: string) {
  return apiRequest<Listing>(`/product/listings/${encodeURIComponent(listingId)}`);
}
export function retryListing(listingId: string, body: Dict = {}) {
  return apiRequest<Dict>(`/product/listings/${encodeURIComponent(listingId)}/actions/retry`, {
    body,
    idempotencyKey: newIdempotencyKey('listing-retry'),
  });
}
export function unpublishListing(listingId: string, body: Dict) {
  return apiRequest<Dict>(`/product/listings/${encodeURIComponent(listingId)}/actions/unpublish`, {
    body,
    idempotencyKey: newIdempotencyKey('listing-unpublish'),
  });
}
export function listListingRecords(listingId: string, params: Dict = {}) {
  return apiRequest<PageResult<ListingPublishRecord>>(`/product/listings/${encodeURIComponent(listingId)}/records${qs(params)}`);
}
export function getApproval(approvalId: string) {
  return apiRequest<Dict>(`/platform/approvals/${encodeURIComponent(approvalId)}`);
}
export function approveApproval(approvalId: string, body: Dict = {}) {
  return apiRequest<Dict>(`/platform/approvals/${encodeURIComponent(approvalId)}/actions/approve`, { body });
}
export function rejectApproval(approvalId: string, body: Dict = {}) {
  return apiRequest<Dict>(`/platform/approvals/${encodeURIComponent(approvalId)}/actions/reject`, { body });
}
