import { ArrowLeft, CircleHelp, KeyRound } from 'lucide-react';
import { Link } from 'react-router-dom';

export function AccessHelpPage() {
  return (
    <section className="help-page">
      <Link className="back-link" to="/login"><ArrowLeft size={16} aria-hidden="true" /> Voltar ao acesso</Link>
      <span className="login-form-icon"><CircleHelp size={22} aria-hidden="true" /></span>
      <span className="eyebrow">RECUPERAÇÃO DE ACESSO</span>
      <h2>Fale com o responsável do laboratório</h2>
      <p>A recuperação de senha será conectada ao serviço de e-mail na próxima etapa de integração. Se você perdeu seu fator MFA, solicite suporte ao administrador responsável pelo ambiente.</p>
      <div className="help-note"><KeyRound size={18} aria-hidden="true" /><span>Não envie senha, código TOTP ou código de recuperação por canais de suporte.</span></div>
    </section>
  );
}
