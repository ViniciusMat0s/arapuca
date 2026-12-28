import { zodResolver } from '@hookform/resolvers/zod';
import { ArrowRight, Eye, EyeOff, LoaderCircle, ShieldCheck } from 'lucide-react';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { loginSchema, type LoginFormValues } from '../schemas/login';
import { ApiError } from '../services/api';

export function LoginPage() {
  const { isAuthenticated, isLoading, hasSessionError, login, retrySession } = useAuth();
  const navigate = useNavigate();
  const [showPassword, setShowPassword] = useState(false);
  const [requestError, setRequestError] = useState<string | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '', mfa_code: '' },
  });

  if (isLoading) return <div className="session-status" role="status">Verificando sessão…</div>;
  if (hasSessionError) {
    return (
      <div className="session-status" role="alert">
        <p>Não foi possível verificar sua sessão. Tente novamente.</p>
        <button className="button button-primary" onClick={() => void retrySession()} type="button">Tentar novamente</button>
      </div>
    );
  }
  if (isAuthenticated) return <Navigate replace to="/dashboard" />;

  async function submit(values: LoginFormValues) {
    setRequestError(null);
    try {
      const mfaCode = values.mfa_code?.trim();
      await login({ email: values.email, password: values.password, ...(mfaCode ? { mfa_code: mfaCode } : {}) });
      navigate('/dashboard', { replace: true });
    } catch (error) {
      setRequestError(error instanceof ApiError ? error.message : 'Não foi possível autenticar. Tente novamente.');
    }
  }

  return (
    <div className="login-form-wrap">
      <div className="login-form-heading">
        <span className="login-form-icon"><ShieldCheck size={22} aria-hidden="true" /></span>
        <span className="eyebrow">ACESSO À PLATAFORMA</span>
        <h2>Entrar no AuthLab</h2>
        <p>Use sua conta administrativa para continuar.</p>
      </div>
      <form className="login-form" noValidate onSubmit={(event) => void handleSubmit(submit)(event)}>
        {requestError && <div className="form-alert" role="alert">{requestError}</div>}
        <div className="form-field">
          <label htmlFor="email">E-mail</label>
          <input autoComplete="username" aria-describedby={errors.email ? 'email-error' : undefined} aria-invalid={Boolean(errors.email)} id="email" placeholder="nome@organizacao.com" type="email" {...register('email')} />
          {errors.email && <span className="field-error" id="email-error">{errors.email.message}</span>}
        </div>
        <div className="form-field">
          <label htmlFor="password">Senha</label>
          <div className="password-input-wrap">
            <input autoComplete="current-password" aria-describedby={errors.password ? 'password-error' : undefined} aria-invalid={Boolean(errors.password)} id="password" placeholder="Digite sua senha" type={showPassword ? 'text' : 'password'} {...register('password')} />
            <button aria-label={showPassword ? 'Ocultar senha' : 'Mostrar senha'} className="password-toggle" onClick={() => setShowPassword((visible) => !visible)} type="button">{showPassword ? <EyeOff size={17} /> : <Eye size={17} />}</button>
          </div>
          {errors.password && <span className="field-error" id="password-error">{errors.password.message}</span>}
        </div>
        <div className="form-field">
          <label htmlFor="mfa-code">Código de verificação <span className="optional-label">opcional</span></label>
          <input autoComplete="one-time-code" aria-describedby={errors.mfa_code ? 'mfa-help mfa-error' : 'mfa-help'} aria-invalid={Boolean(errors.mfa_code)} id="mfa-code" maxLength={64} placeholder="TOTP ou código de recuperação" {...register('mfa_code')} />
          <span className="field-help" id="mfa-help">Obrigatório para contas administrativas. Códigos de recuperação são de uso único.</span>
          {errors.mfa_code && <span className="field-error" id="mfa-error">{errors.mfa_code.message}</span>}
        </div>
        <button className="button button-primary login-submit" disabled={isSubmitting} type="submit">
          {isSubmitting ? <><LoaderCircle className="spin" size={18} aria-hidden="true" /> Verificando…</> : <>Entrar com segurança <ArrowRight size={17} aria-hidden="true" /></>}
        </button>
      </form>
      <div className="login-form-foot"><span className="secure-label"><span className="secure-dot" /> Controles de sessão no servidor</span><Link to="/access-help">Precisa de ajuda?</Link></div>
      <p className="login-authorization">Acesso permitido apenas a operadores autorizados. Todas as operações são validadas e registradas pelo servidor.</p>
    </div>
  );
}
