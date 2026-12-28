import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import App from '../App';
import { GenericListPage, StatusTag, WizardPage } from '../components';
import type { PageDef } from '../types';

describe('App', () => {
  it('默认重定向到工作台', async () => {
    render(<App />);
    expect(await screen.findByRole('heading', { name: /工作台/ })).toBeInTheDocument();
    expect(screen.getByText('今日 GMV')).toBeInTheDocument();
  });
});

describe('StatusTag', () => {
  it('按状态映射 Tag 颜色', () => {
    render(<StatusTag value="已完成" />);
    expect(screen.getByText('已完成')).toHaveClass('ant-tag-green');
  });

  it('未知状态使用默认颜色', () => {
    render(<StatusTag value="未知状态" />);
    expect(screen.getByText('未知状态')).toBeInTheDocument();
  });
});

describe('GenericListPage', () => {
  const page: PageDef = {
    id: 'test-list',
    domain: '交易',
    name: '订单',
    type: 'list',
    desc: '测试列表',
    columns: ['订单号', '状态'],
    rows: [['SO-1', '待发货'], ['SO-2', '异常']],
  };

  it('渲染表头与数据行', () => {
    render(<GenericListPage page={page} />);
    expect(screen.getByText('订单号')).toBeInTheDocument();
    expect(screen.getByText('SO-1')).toBeInTheDocument();
    expect(screen.getByText('SO-2')).toBeInTheDocument();
  });

  it('搜索输入过滤数据行', async () => {
    const user = userEvent.setup();
    render(<GenericListPage page={page} />);
    await user.type(screen.getByPlaceholderText('搜索 / 筛选…'), '异常');
    expect(screen.queryByText('SO-1')).not.toBeInTheDocument();
    expect(screen.getByText('SO-2')).toBeInTheDocument();
  });
});

describe('WizardPage', () => {
  const page: PageDef = {
    id: 'test-wizard',
    domain: '平台',
    name: '迁移',
    type: 'wizard',
    desc: '测试向导',
    steps: ['来源', '映射', '预览'],
    current: 0,
    fields: [['来源', '店小秘']],
  };

  it('上一步/下一步切换步骤边界', async () => {
    const user = userEvent.setup();
    render(<WizardPage page={page} />);
    const prev = screen.getByRole('button', { name: '上一步' });
    const next = screen.getByRole('button', { name: '下一步' });
    expect(prev).toBeDisabled();
    expect(next).toBeEnabled();

    await user.click(next);
    expect(prev).toBeEnabled();
    expect(next).toBeEnabled();

    await user.click(next);
    expect(next).toBeDisabled();
  });
});
