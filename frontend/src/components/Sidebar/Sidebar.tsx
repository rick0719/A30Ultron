import { useState } from 'react';
import { useNavigate, useLocation } from 'react-router';
import {
  MessageSquare, Plus, BarChart3, Settings, Search, PanelLeftClose,
  PanelLeft, Cpu, Rocket, Bot, Sun, Moon, Monitor, Loader2, ScrollText,
  Network, AudioLines, Sparkles, ChevronRight,
} from 'lucide-react';
import { ConversationList } from './ConversationList';
import { useAppStore } from '../../lib/store';

const primaryItems = [
  { path: '/', icon: MessageSquare, label: 'Chat IA' },
  { path: '/ultron', icon: AudioLines, label: 'Modo voz' },
  { path: '/dashboard', icon: BarChart3, label: 'Visão geral' },
];

const platformItems = [
  { path: '/data-sources?tab=messaging', activePath: '/data-sources', icon: Network, label: 'Integrações', featured: true },
  { path: '/agents', icon: Bot, label: 'Agentes' },
  { path: '/logs', icon: ScrollText, label: 'Atividade e logs' },
];

export function Sidebar() {
  const navigate = useNavigate();
  const location = useLocation();
  const [searchQuery, setSearchQuery] = useState('');
  const sidebarOpen = useAppStore((s) => s.sidebarOpen);
  const toggleSidebar = useAppStore((s) => s.toggleSidebar);
  const createConversation = useAppStore((s) => s.createConversation);
  const selectedModel = useAppStore((s) => s.selectedModel);
  const serverInfo = useAppStore((s) => s.serverInfo);
  const setCommandPaletteOpen = useAppStore((s) => s.setCommandPaletteOpen);
  const modelLoading = useAppStore((s) => s.modelLoading);
  const deepResearch = useAppStore((s) => s.deepResearch);
  const settings = useAppStore((s) => s.settings);
  const updateSettings = useAppStore((s) => s.updateSettings);
  const messages = useAppStore((s) => s.messages);

  const ThemeIcon = settings.theme === 'light' ? Sun : settings.theme === 'dark' ? Moon : Monitor;
  const nextTheme = settings.theme === 'light' ? 'dark' : settings.theme === 'dark' ? 'system' : 'light';

  const handleNewChat = () => {
    if (messages.length === 0) {
      navigate('/');
      return;
    }
    createConversation(selectedModel);
    navigate('/');
  };

  const renderItem = (item: typeof primaryItems[number] | typeof platformItems[number]) => {
    const isActive = location.pathname === (('activePath' in item && item.activePath) || item.path.split('?')[0]);
    return (
      <button
        key={item.path}
        onClick={() => navigate(item.path)}
        className={`cyber-nav-item ${isActive ? 'is-active' : ''} ${'featured' in item && item.featured ? 'is-featured' : ''}`}
        title={item.label}
      >
        <item.icon size={17} strokeWidth={1.8} />
        <span>{item.label}</span>
        {('featured' in item && item.featured) && <span className="cyber-nav-dot" />}
        {isActive && <ChevronRight size={14} className="cyber-nav-chevron" />}
      </button>
    );
  };

  return (
    <>
      {!sidebarOpen && (
        <button
          onClick={toggleSidebar}
          className="fixed top-3 left-3 z-30 p-2 rounded-xl cursor-pointer"
          style={{ color: 'var(--color-text-secondary)', background: 'var(--color-bg-secondary)', border: '1px solid var(--color-border)' }}
          aria-label="Abrir menu"
        >
          <PanelLeft size={18} />
        </button>
      )}

      <aside className={`cyber-sidebar ${sidebarOpen ? 'is-open' : 'is-closed'}`}>
        <div className="cyber-sidebar-inner">
          <div className="cyber-brand-row">
            <div className="cyber-brand-mark"><Sparkles size={21} /></div>
            <div className="min-w-0 flex-1">
              <div className="cyber-brand-name">A30<span>ULTRON</span></div>
              <div className="cyber-brand-caption">INTELLIGENCE PLATFORM</div>
            </div>
            <button onClick={toggleSidebar} className="cyber-ghost-icon" title="Recolher menu">
              <PanelLeftClose size={17} />
            </button>
          </div>

          <button onClick={() => setCommandPaletteOpen(true)} className="cyber-model-card">
            <div className="cyber-model-icon">
              {modelLoading ? <Loader2 size={16} className="animate-spin" /> : <Cpu size={16} />}
            </div>
            <div className="min-w-0 flex-1 text-left">
              <div className="cyber-model-label">MODELO ATIVO</div>
              <div className="cyber-model-name">{deepResearch ? 'Deep Research' : selectedModel || serverInfo?.model || 'Selecionar modelo'}</div>
              {modelLoading && <div className="cyber-model-loading">Carregando modelo...</div>}
            </div>
            <kbd>⌘K</kbd>
          </button>

          <button onClick={handleNewChat} className="cyber-new-chat">
            <Plus size={17} />
            <span>Nova conversa</span>
            <span className="cyber-new-shortcut">N</span>
          </button>

          <div className="cyber-search">
            <Search size={15} />
            <input
              type="text"
              placeholder="Buscar conversas..."
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
            />
            <kbd>/</kbd>
          </div>

          <div className="cyber-nav-scroll">
            <div className="cyber-nav-label">WORKSPACE</div>
            <nav className="cyber-nav-group">{primaryItems.map(renderItem)}</nav>
            <div className="cyber-nav-label cyber-nav-label-spaced">ECOSSISTEMA</div>
            <nav className="cyber-nav-group">{platformItems.map(renderItem)}</nav>

            <div className="cyber-conversation-heading">
              <span>CONVERSAS RECENTES</span>
              <span className="cyber-conversation-count">{messages.length ? 'LIVE' : '—'}</span>
            </div>
            <div className="cyber-conversation-list">
              <ConversationList searchQuery={searchQuery} />
            </div>
          </div>

          <div className="cyber-sidebar-footer">
            <button onClick={() => navigate('/get-started')} className="cyber-footer-link">
              <Rocket size={16} /> Primeiros passos
            </button>
            <div className="cyber-footer-bottom">
              <button onClick={() => navigate('/settings')} className={`cyber-footer-link ${location.pathname === '/settings' ? 'is-active' : ''}`}>
                <Settings size={16} /> Configurações
              </button>
              <button
                onClick={() => updateSettings({ theme: nextTheme })}
                className="cyber-ghost-icon"
                title={`Tema: ${settings.theme}. Alternar para ${nextTheme}`}
              >
                <ThemeIcon size={17} />
              </button>
            </div>
            <div className="cyber-sidebar-version"><span /> SISTEMA LOCAL · A30 ENGINE LINKED</div>
          </div>
        </div>
      </aside>
    </>
  );
}
