import { z } from 'zod';

export const loginSchema = z.object({
  email: z.email('Informe um e-mail válido.'),
  password: z.string().min(1, 'Informe sua senha.').max(1024, 'A senha excede o limite aceito.'),
  mfa_code: z.string().max(64, 'Código inválido.').refine((code) => code === '' || code.length >= 6, 'Informe um código válido.').optional(),
});

export type LoginFormValues = z.infer<typeof loginSchema>;
