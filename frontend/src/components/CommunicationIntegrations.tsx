import { useCallback, useEffect, useState } from 'react';
import {
  MessageCircle, Send, Hash, ShieldCheck, PlugZap, Loader2, Save, Trash2,
  QrCode, RefreshCw, Unplug, Radio,
} from 'lucide-react';
import { QRCodeSVG } from 'qrcode.react';
import {
  fetchAvailableTools,
  saveToolCredentials,
  deleteToolCredential,
  fetchChannelRuntimeStatus,
  startWhatsAppBaileysPairing,
  fetchWhatsAppBaileysStatus,
  disconnectWhatsAppBaileys,
  type ToolInfo,
  type ChannelRuntimeStatus,
  type WhatsAppBaileysStatus,
} from '../lib/api';

type ChannelId = 'whatsapp' | 'telegram' | 'discord' | 'slack';

const CHANNELS: Array<{
  id: ChannelId;
  title: string;
  subtitle: string;
  description: string;
  accent: string;
  icon: typeof MessageCircle;
  fields: Array<{ key: string; label: string; placeholder: string }>;
}> = [
  {
    id: 'whatsapp',
    title: 'WhatsApp Cloud',
    subtitle: 'META CLOUD API · ENVIO',
    description: 'Canal de envio via Meta Cloud API. Para receber mensagens e conversar pelo WhatsApp pessoal, use o pareamento QR abaixo.',
    accent: '#25D366',
    icon: MessageCircle,
    fields: [
      { key: 'WHATSAPP_ACCESS_TOKEN', label: 'Access token', placeholder: 'Token permanente ou temporário da Meta' },
      { key: 'WHATSAPP_PHONE_NUMBER_ID', label: 'Phone Number ID', placeholder: 'ID do número no WhatsApp Manager' },
    ],
  },
  {
    id: 'telegram',
    title: 'Telegram',
    subtitle: 'BOT API · ACESSO RESTRITO',
    description: 'O bot só aceitará mensagens dos Chat IDs autorizados abaixo.',
    accent: '#2AABEE',
    icon: Send,
    fields: [
      { key: 'TELEGRAM_BOT_TOKEN', label: 'Bot token', placeholder: '123456:ABC...' },
      { key: 'TELEGRAM_ALLOWED_CHAT_IDS', label: 'Chat IDs autorizados', placeholder: 'Ex.: 123456789,987654321' },
    ],
  },
  {
    id: 'discord',
    title: 'Discord',
    subtitle: 'BOT GATEWAY · ACESSO RESTRITO',
    description: 'O bot só processará mensagens dos IDs de usuário autorizados.',
    accent: '#7289DA',
    icon: MessageCircle,
    fields: [
      { key: 'DISCORD_BOT_TOKEN', label: 'Bot token', placeholder: 'Discord bot token' },
      { key: 'DISCORD_ALLOWED_USER_IDS', label: 'User IDs autorizados', placeholder: 'IDs separados por vírgula' },
    ],
  },
  {
    id: 'slack',
    title: 'Slack',
    subtitle: 'SOCKET MODE · ACESSO RESTRITO',
    description: 'Configure os tokens do bot/app e limite as mensagens aos usuários autorizados.',
    accent: '#B794F4',
    icon: Hash,
    fields: [
      { key: 'SLACK_BOT_TOKEN', label: 'Bot token', placeholder: 'xoxb-...' },
      { key: 'SLACK_APP_TOKEN', label: 'App token', placeholder: 'xapp-...' },
      { key: 'SLACK_ALLOWED_USER_IDS', label: 'User IDs autorizados', placeholder: 'IDs separados por vírgula' },
    ],
  },
];

function statusLabel(status?: string) {
  if (status === 'connected') return 'ONLINE';
  if (status === 'connecting') return 'CONECTANDO';
  if (status === 'error') return 'ERRO';
  if (status === 'disconnected') return 'OFFLINE';
  if (status === 'not_started') return 'NÃO PAREADO';
  if (status === 'restart_required') return 'AGUARDANDO REINÍCIO';
  return 'NÃO INICIADO';
}

export function CommunicationIntegrations() {
  const [tools, setTools] = useState<ToolInfo[]>([]);
  const [runtime, setRuntime] = useState<ChannelRuntimeStatus>({ status: 'not_configured', channels: {} });
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ id: string; text: string; error?: boolean } | null>(null);
  const [allowedJids, setAllowedJids] = useState('');
  const [pairing, setPairing] = useState(false);
  const [baileys, setBaileys] = useState<WhatsAppBaileysStatus>({ status: 'not_started', qr: '', paired: false });

  const refresh = useCallback(async () => {
    try {
      setTools(await fetchAvailableTools());
    } catch {
      setNotice({ id: 'global', text: 'Não foi possível consultar as credenciais das integrações.', error: true });
    }
    try {
      setRuntime(await fetchChannelRuntimeStatus());
    } catch {
      setRuntime({ status: 'unavailable', channels: {} });
    }
    try {
      setBaileys(await fetchWhatsAppBaileysStatus());
    } catch {
      // The current backend may need a restart to expose the pairing routes.
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  useEffect(() => {
    if (!pairing) return;
    const timer = window.setInterval(() => {
      void fetchWhatsAppBaileysStatus()
        .then((status) => {
          setBaileys(status);
          if (status.paired || status.status === 'error' || status.status === 'disconnected') {
            setPairing(false);
          }
        })
        .catch(() => {});
    }, 1800);
    return () => window.clearInterval(timer);
  }, [pairing]);

  const save = async (id: ChannelId) => {
    const channel = CHANNELS.find((item) => item.id === id)!;
    const payload: Record<string, string> = {};
    for (const field of channel.fields) {
      const value = values[field.key]?.trim();
      if (value) payload[field.key] = value;
    }
    if (Object.keys(payload).length === 0) {
      setNotice({ id, text: 'Preencha ao menos um campo para salvar.', error: true });
      return;
    }
    setBusy(id);
    setNotice(null);
    try {
      await saveToolCredentials(id, payload);
      setValues((prev) => {
        const next = { ...prev };
        channel.fields.forEach((field) => delete next[field.key]);
        return next;
      });
      await refresh();
      setNotice({ id, text: 'Campos preenchidos salvos. Complete os campos obrigatórios e reinicie o backend para ativar o canal.' });
    } catch (error) {
      setNotice({ id, text: error instanceof Error ? error.message : 'Falha ao salvar credenciais.', error: true });
    } finally {
      setBusy(null);
    }
  };

  const remove = async (id: ChannelId) => {
    const channel = CHANNELS.find((item) => item.id === id)!;
    setBusy(id);
    setNotice(null);
    try {
      await Promise.all(channel.fields.map((field) => deleteToolCredential(id, field.key)));
      await refresh();
      setNotice({ id, text: 'Credenciais removidas. Reinicie o backend para aplicar.' });
    } catch (error) {
      setNotice({ id, text: error instanceof Error ? error.message : 'Falha ao remover credenciais.', error: true });
    } finally {
      setBusy(null);
    }
  };

  const startPairing = async () => {
    const allowed = allowedJids.trim();
    if (!allowed) {
      setNotice({ id: 'baileys', text: 'Informe ao menos um número/JID autorizado antes do pareamento.', error: true });
      return;
    }
    setBusy('baileys');
    setNotice(null);
    try {
      await saveToolCredentials('whatsapp_baileys', { WHATSAPP_BAILEYS_ALLOWED_JIDS: allowed });
      const status = await startWhatsAppBaileysPairing();
      setBaileys(status);
      setPairing(!status.paired);
      setNotice({ id: 'baileys', text: status.paired ? 'WhatsApp já está pareado.' : 'Aguardando QR Code. Abra WhatsApp > Aparelhos conectados > Conectar aparelho.' });
    } catch (error) {
      setNotice({ id: 'baileys', text: error instanceof Error ? error.message : 'Falha ao iniciar pareamento.', error: true });
    } finally {
      setBusy(null);
    }
  };

  const stopPairing = async () => {
    setBusy('baileys');
    try {
      await disconnectWhatsAppBaileys();
      setPairing(false);
      setBaileys({ status: 'disconnected', qr: '', paired: false });
    } catch (error) {
      setNotice({ id: 'baileys', text: error instanceof Error ? error.message : 'Falha ao desconectar.', error: true });
    } finally {
      setBusy(null);
    }
  };

  return (
    <section className="cyber-integrations">
      <div className="cyber-section-heading">
        <div>
          <div className="cyber-eyebrow">CANAIS DE COMUNICAÇÃO</div>
          <h2>Conecte o Ultron aos seus aplicativos</h2>
          <p>Credenciais ficam no backend. Canais de entrada exigem allowlist para impedir que terceiros controlem seu agente.</p>
        </div>
        <button className="cyber-icon-button" title="Atualizar estado" onClick={() => void refresh()}><RefreshCw size={16} /></button>
      </div>

      <div className="cyber-integration-grid">
        {CHANNELS.map((channel) => {
          const tool = tools.find((item) => item.name === channel.id);
          const configured = !!tool?.configured;
          const Icon = channel.icon;
          const loading = busy === channel.id;
          const operational = runtime.channels[channel.id];
          return (
            <article className="cyber-integration-card" key={channel.id} style={{ '--integration-accent': channel.accent } as React.CSSProperties}>
              <div className="cyber-integration-top">
                <div className="cyber-integration-icon"><Icon size={21} /></div>
                <div className={`cyber-status ${configured ? 'is-configured' : ''}`}>
                  <span />{configured ? 'CREDENCIAIS SALVAS' : 'NÃO CONFIGURADO'}
                </div>
              </div>
              <div className="cyber-integration-title">{channel.title}</div>
              <div className="cyber-integration-subtitle">{channel.subtitle}</div>
              <p className="cyber-integration-description">{channel.description}</p>
              <div className="cyber-safe-note"><Radio size={13} /> Runtime: {statusLabel(operational || (configured ? 'restart_required' : 'not_started'))}</div>

              <div className="cyber-integration-fields">
                {channel.fields.map((field) => (
                  <label className="cyber-field" key={field.key}>
                    <span>{field.label}</span>
                    <input
                      type={field.key.includes('TOKEN') ? 'password' : 'text'}
                      autoComplete="new-password"
                      value={values[field.key] || ''}
                      onChange={(event) => setValues((prev) => ({ ...prev, [field.key]: event.target.value }))}
                      placeholder={configured && field.key.includes('TOKEN') ? '••••••••••••••••' : field.placeholder}
                    />
                  </label>
                ))}
              </div>

              {notice?.id === channel.id && (
                <div className={`cyber-notice ${notice.error ? 'is-error' : ''}`}>{notice.text}</div>
              )}

              <div className="cyber-integration-actions">
                <button className="cyber-primary-button" onClick={() => void save(channel.id)} disabled={loading}>
                  {loading ? <Loader2 size={15} className="animate-spin" /> : <Save size={15} />}
                  {configured ? 'Atualizar configuração' : 'Salvar configuração'}
                </button>
                {configured && (
                  <button className="cyber-icon-button" title="Remover credenciais" onClick={() => void remove(channel.id)} disabled={loading}>
                    <Trash2 size={16} />
                  </button>
                )}
              </div>
              {configured && <div className="cyber-safe-note"><ShieldCheck size={13} /> Segredos armazenados no backend</div>}
            </article>
          );
        })}
      </div>

      <article className="cyber-integration-card cyber-whatsapp-pairing">
        <div className="cyber-integration-top">
          <div className="cyber-integration-icon"><QrCode size={21} /></div>
          <div className={`cyber-status ${baileys.paired ? 'is-configured' : ''}`}>
            <span />{baileys.paired ? 'WHATSAPP PAREADO' : statusLabel(baileys.status)}
          </div>
        </div>
        <div className="cyber-integration-title">WhatsApp pessoal · QR</div>
        <div className="cyber-integration-subtitle">BAILEYS · MENSAGENS DE ENTRADA E SAÍDA</div>
        <p className="cyber-integration-description">Pareie seu aparelho como dispositivo conectado. O Ultron só processa mensagens dos números/JIDs autorizados.</p>
        <label className="cyber-field">
          <span>Números/JIDs autorizados</span>
          <input value={allowedJids} onChange={(event) => setAllowedJids(event.target.value)} placeholder="Ex.: 5511999999999,5511888888888" />
        </label>
        <div className="cyber-integration-actions">
          <button className="cyber-primary-button" onClick={() => void startPairing()} disabled={busy === 'baileys' || baileys.paired}>
            {busy === 'baileys' ? <Loader2 size={15} className="animate-spin" /> : <QrCode size={15} />}
            {pairing ? 'Atualizar pareamento' : 'Gerar QR Code'}
          </button>
          {(pairing || baileys.paired) && (
            <button className="cyber-icon-button" title="Desconectar WhatsApp" onClick={() => void stopPairing()} disabled={busy === 'baileys'}>
              <Unplug size={16} />
            </button>
          )}
        </div>
        {baileys.qr && !baileys.paired && (
          <div className="cyber-qr-panel">
            <QRCodeSVG value={baileys.qr} size={220} level="M" includeMargin />
            <span>Escaneie em WhatsApp → Aparelhos conectados → Conectar aparelho.</span>
          </div>
        )}
        {pairing && !baileys.qr && !baileys.paired && (
          <div className="cyber-notice"><Loader2 size={14} className="animate-spin" /> Aguardando o QR do WhatsApp…</div>
        )}
        {notice?.id === 'baileys' && (
          <div className={`cyber-notice ${notice.error ? 'is-error' : ''}`}>{notice.text}</div>
        )}
        <div className="cyber-safe-note"><ShieldCheck size={13} /> Allowlist obrigatória; mensagens de outros números são descartadas.</div>
      </article>

      {notice?.id === 'global' && <div className="cyber-notice is-error">{notice.text}</div>}
      <div className="cyber-integration-footnote"><PlugZap size={14} /> As credenciais são salvas no cofre local. Reinicie o backend para ativar Telegram, Discord, Slack e Meta Cloud. O pareamento Baileys pode ser iniciado aqui.</div>
    </section>
  );
}
