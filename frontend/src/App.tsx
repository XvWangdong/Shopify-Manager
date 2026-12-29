import React from 'react';
import { ConfigProvider } from 'antd';
import { HashRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AUTH_TYPES, PAGES } from './data';
import type { PageDef } from './types';
import {
  AppShell, ApprovalPage, ChatPage, DashboardPage, DetailPage, EditorPage, GenericListPage,
  InboxPage, MatrixPage, WizardPage,
} from './components';
import { AuthPage } from './pages/auth';
import { WorkbenchPage } from './pages/workbench';
import { AgentPage } from './pages/agent';
import { TradePage } from './pages/trade';
import { FinancePage } from './pages/finance';
import { IntelligencePage } from './pages/intelligence';
import { PlatformPage } from './pages/platform';
import { Customer360Page, ServiceInboxPage } from './pages/service';
import { AdsPage, EmailPage, ReviewPage } from './pages/marketing';
import {
  CandidateDetailPage, ContentPage, DdDetailPage, DdPage, DdRecordsPage, ListingPage, ManualUploadPage,
  MediaGenPage, ProductDetailPage, ProductLibraryPage, SelectionCandidatesPage, SelectionCrawlPage,
} from './pages/product';

function ProductPage({ page }: { page: PageDef }) {
  switch (page.id) {
    case 'product-discovery': return <SelectionCrawlPage page={page} />;
    case 'product-candidates': return <SelectionCandidatesPage page={page} />;
    case 'product-candidate-detail': return <CandidateDetailPage page={page} />;
    case 'product-due-diligence': return <DdPage page={page} />;
    case 'product-dd-records': return <DdRecordsPage page={page} />;
    case 'product-dd-detail': return <DdDetailPage page={page} />;
    case 'product-products': return <ProductLibraryPage page={page} />;
    case 'product-manual-upload': return <ManualUploadPage page={page} />;
    case 'product-detail': return <ProductDetailPage page={page} />;
    case 'product-content': return <ContentPage page={page} />;
    case 'product-media-gen': return <MediaGenPage page={page} />;
    case 'product-listing': return <ListingPage page={page} />;
    default:
      if (page.type === 'editor') return <EditorPage page={page} />;
      if (page.type === 'matrix') return <MatrixPage page={page} />;
      return <GenericListPage page={page} />;
  }
}

function PageRenderer({ page }: { page: PageDef }) {
  if (page.id === 'workbench') return <WorkbenchPage page={page} />;
  if (page.id === 'agent-copilot') return <AgentPage page={page} />;
  if (page.domain === '商品') return <ProductPage page={page} />;
  if (page.domain === '营销') {
    if (page.id === 'marketing-ads') return <AdsPage page={page} />;
    if (page.id === 'marketing-review') return <ReviewPage page={page} />;
    if (page.id === 'marketing-email') return <EmailPage page={page} />;
  }
  if (page.domain === '交易') return <TradePage page={page} />;
  if (page.domain === '客服') {
    if (page.id === 'service-inbox') return <ServiceInboxPage page={page} />;
    if (page.id === 'service-customer360') return <Customer360Page page={page} />;
  }
  if (page.domain === '财务') return <FinancePage page={page} />;
  if (page.domain === '数据') return <IntelligencePage page={page} />;
  if (page.domain === '平台') {
    if (page.type === 'approval' || page.type === 'wizard') return <PlatformPage page={page} />;
    if (page.type === 'list') return <PlatformPage page={page} />;
  }
  switch (page.type) {
    case 'dashboard': return <DashboardPage page={page} />;
    case 'editor': return <EditorPage page={page} />;
    case 'detail': return <DetailPage page={page} />;
    case 'inbox': return <InboxPage page={page} />;
    case 'approval': return <ApprovalPage page={page} />;
    case 'wizard': return <WizardPage page={page} />;
    case 'matrix': return <MatrixPage page={page} />;
    case 'chat': return <ChatPage page={page} />;
    default: return <GenericListPage page={page} />;
  }
}

export default function App() {
  const businessPages = PAGES.filter((p) => !AUTH_TYPES.has(p.type));
  const authPages = PAGES.filter((p) => AUTH_TYPES.has(p.type));
  return (
    <ConfigProvider theme={{ token: { colorPrimary: '#2f6bff', borderRadius: 8, fontSize: 13 } }}>
      <HashRouter>
        <Routes>
          {authPages.map((p) => <Route key={p.id} path={p.path || `/${p.id}`} element={<AuthPage page={p} />} />)}
          <Route element={<AppShell />}>
            {businessPages.map((p) => <Route key={p.id} path={p.path || `/${p.id}`} element={<PageRenderer page={p} />} />)}
          </Route>
          <Route path="/" element={<Navigate to="/workbench" replace />} />
          <Route path="*" element={<Navigate to="/404" replace />} />
        </Routes>
      </HashRouter>
    </ConfigProvider>
  );
}
