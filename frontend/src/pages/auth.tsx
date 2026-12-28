import React, { useState } from 'react';
import { Alert, Button, Card, Checkbox, Divider, Form, Input, Result, Space, message } from 'antd';
import { LockOutlined, MailOutlined, SafetyOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import type { PageDef } from '../types';
import { StatusTag } from '../components';

function AuthShell({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  return (
    <div className="login-page">
      <Card className="login-card" variant="borderless">
        <div className="login-brand">
          <div className="brand-mark">E</div>
          <div><b>Shopify 管理后台</b><div className="muted">独立站 ERP · 登录认证</div></div>
        </div>
        <h2>{title}</h2>
        <div className="login-sub">{subtitle}</div>
        {children}
        <div className="login-note">登录规则：未登录访问业务页将重定向到登录页；登录成功后回到原页面；失败/禁用账号统一提示；登录与登出写入审计；登录前不加载业务数据与 Agent 能力。</div>
      </Card>
    </div>
  );
}

export function AuthPage({ page }: { page: PageDef }) {
  const navigate = useNavigate();
  const [msg, setMsg] = useState('');
  const [loading, setLoading] = useState(false);
  const [form] = Form.useForm();

  const login = (mode: 'password' | 'sso') => {
    setMsg('');
    if (mode === 'sso') {
      setLoading(true);
      setMsg('正在跳转 SSO / OIDC 登录（原型演示）…');
      setTimeout(() => { setLoading(false); navigate('/workbench'); }, 600);
      return;
    }
    const values = form.getFieldsValue();
    if (!values.account?.trim() || !values.password?.trim()) {
      setMsg('请输入账号和密码（账号或密码错误时统一提示，不区分账号是否存在）。');
      return;
    }
    setLoading(true);
    message.success('登录成功（原型演示），正在进入工作台…');
    setTimeout(() => { setLoading(false); navigate('/workbench'); }, 500);
  };

  if (page.type === 'auth-login') {
    return (
      <AuthShell title="登录" subtitle="使用公司账号登录，支持账号密码或 SSO / 企业账号。">
        <Form form={form} layout="vertical" requiredMark={false} onFinish={() => login('password')}>
          <Form.Item name="account" label="账号" rules={[{ required: true, message: '请输入账号' }]}>
            <Input size="large" prefix={<MailOutlined />} placeholder="邮箱 / 用户名" autoComplete="username" />
          </Form.Item>
          <Form.Item name="password" label="密码" rules={[{ required: true, message: '请输入密码' }]}>
            <Input.Password size="large" prefix={<LockOutlined />} placeholder="请输入密码" autoComplete="current-password" />
          </Form.Item>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
            <Checkbox>记住我</Checkbox>
            <Button type="link" style={{ padding: 0 }} onClick={() => navigate('/forgot-password')}>忘记密码？</Button>
          </div>
          <Button type="primary" htmlType="submit" block size="large" loading={loading}>登录</Button>
          <Divider plain>或</Divider>
          <Button block size="large" loading={loading} onClick={() => login('sso')}>使用 SSO / 企业账号登录</Button>
        </Form>
        {msg ? <Alert type="warning" showIcon message={msg} style={{ marginTop: 10 }} /> : null}
      </AuthShell>
    );
  }

  if (page.type === 'auth-forgot') {
    return (
      <AuthShell title="忘记密码" subtitle="输入邮箱发送重置链接（不暴露账号是否存在）。">
        <Form layout="vertical" onFinish={() => { message.success('若邮箱存在，重置链接已发送（原型）'); navigate('/login'); }}>
          <Form.Item name="email" label="邮箱" rules={[{ required: true, type: 'email', message: '请输入有效邮箱' }]}>
            <Input size="large" prefix={<MailOutlined />} placeholder="name@company.com" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block size="large">发送重置链接</Button>
          <Button type="link" block onClick={() => navigate('/login')} style={{ marginTop: 8 }}>返回登录</Button>
        </Form>
        <Alert type="info" showIcon style={{ marginTop: 10 }} message="发送频率限流；重置链接短时有效且一次性；操作写入审计。" />
      </AuthShell>
    );
  }

  if (page.type === 'auth-reset') {
    return (
      <AuthShell title="重置密码" subtitle="请设置新密码（令牌失效/过期会明确提示）。">
        <Form layout="vertical" onFinish={() => { message.success('密码已重置，请重新登录（原型）'); navigate('/login'); }}>
          <Form.Item name="password" label="新密码" rules={[{ required: true, min: 8, message: '至少 8 位密码' }]}>
            <Input.Password size="large" prefix={<LockOutlined />} placeholder="新密码" />
          </Form.Item>
          <Form.Item name="confirm" label="确认新密码" dependencies={['password']} rules={[
            { required: true, message: '请确认新密码' },
            ({ getFieldValue }) => ({ validator(_, value) { return !value || getFieldValue('password') === value ? Promise.resolve() : Promise.reject(new Error('两次密码不一致')); } }),
          ]}>
            <Input.Password size="large" prefix={<SafetyOutlined />} placeholder="确认新密码" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block size="large">重置密码</Button>
        </Form>
      </AuthShell>
    );
  }

  if (page.type === 'auth-sso') {
    return (
      <AuthShell title="SSO / OIDC 回调" subtitle="正在处理 OIDC Authorization Code + PKCE，校验 state / nonce 并换取会话。">
        <Alert type="info" showIcon message="处理中…" style={{ marginBottom: 10 }} />
        <Button type="primary" block size="large" onClick={() => navigate('/workbench')}>完成登录（原型演示）</Button>
        <Button type="link" block onClick={() => navigate('/login')}>返回登录</Button>
      </AuthShell>
    );
  }

  if (page.type === 'auth-mfa') {
    return (
      <AuthShell title="二次验证" subtitle="输入 TOTP / 验证码（仅对开启 MFA 的账号）。">
        <Form layout="vertical" onFinish={() => { message.success('二次验证通过（原型）'); navigate('/workbench'); }}>
          <Form.Item name="code" label="验证码" rules={[{ required: true, min: 6, max: 6, message: '请输入 6 位验证码' }]}>
            <Input size="large" prefix={<SafetyOutlined />} placeholder="6 位验证码" maxLength={6} />
          </Form.Item>
          <Button type="primary" htmlType="submit" block size="large">验证并登录</Button>
        </Form>
        <div className="login-note">失败次数限制；验证成功/失败写入审计。</div>
      </AuthShell>
    );
  }

  if (page.type === 'auth-first-login') {
    return (
      <AuthShell title="首次登录 / 强制改密" subtitle="使用初始密码/临时密码登录后，必须先修改密码才能进入业务页面。">
        <Form layout="vertical" onFinish={() => { message.success('密码已修改，进入工作台（原型）'); navigate('/workbench'); }}>
          <Form.Item name="password" label="新密码" rules={[{ required: true, min: 8, message: '至少 8 位密码' }]}>
            <Input.Password size="large" prefix={<LockOutlined />} placeholder="新密码" />
          </Form.Item>
          <Form.Item name="confirm" label="确认新密码" rules={[{ required: true, message: '请确认新密码' }]}>
            <Input.Password size="large" prefix={<SafetyOutlined />} placeholder="确认新密码" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block size="large">修改并继续</Button>
        </Form>
      </AuthShell>
    );
  }

  if (page.type === 'auth-403') {
    return (
      <Result
        status="403"
        title="403 · 无权访问"
        subTitle="当前账号或站点范围无权限访问该页面；越权请求已记录审计。"
        extra={<Space><Button type="primary" onClick={() => navigate('/workbench')}>返回工作台</Button><Button onClick={() => navigate('/login')}>切换账号</Button></Space>}
      />
    );
  }

  return (
    <Result
      status="404"
      title="404 · 页面不存在"
      subTitle="请检查地址或返回工作台。"
      extra={<Button type="primary" onClick={() => navigate('/workbench')}>返回工作台</Button>}
    />
  );
}
