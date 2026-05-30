import { Component, signal, OnInit, computed } from '@angular/core';
import { CommonModule, DecimalPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { QueryService } from '../../services/query.service';
import { SettingsService } from '../../services/settings.service';
import {
  TokenAnalyzerInvocation, TokenAnalyzerInvocationDetail,
  TokenAnalyzerSummaryItem, AIFeature, InvocationLog,
} from '../../models';
import { MarkdownPipe } from '../../pipes/markdown.pipe';

type AnalyzerTab = 'invocations' | 'feature' | 'agent' | 'workflow';

@Component({
  selector: 'app-token-analyzer',
  standalone: true,
  imports: [CommonModule, FormsModule, DecimalPipe, MarkdownPipe],
  templateUrl: './token-analyzer.component.html',
  styleUrl: './token-analyzer.component.scss',
})
export class TokenAnalyzerComponent implements OnInit {
  activeTab = signal<AnalyzerTab>('invocations');

  // Invocations tab
  invocations = signal<TokenAnalyzerInvocation[]>([]);
  invTotal = signal(0);
  invPage = signal(1);
  invPageSize = 20;
  invTotalPages = signal(1);
  invLoading = signal(false);
  invError = signal('');

  // Filters
  filterCorrelationId = '';
  filterSearch = '';
  filterStatus = 'All';
  filterFeatureId: number | null = null;
  filterAgentName = '';
  filterDateFrom = '';
  filterDateTo = '';

  // Summary tabs
  summaryItems = signal<TokenAnalyzerSummaryItem[]>([]);
  summaryLoading = signal(false);

  // Log detail modal
  showLogModal = signal(false);
  logDetail = signal<TokenAnalyzerInvocationDetail | null>(null);
  logLoading = signal(false);
  expandedLogId = signal<number | null>(null);

  // Copy feedback
  copiedId = signal<string | null>(null);

  constructor(
    private queryService: QueryService,
    public settings: SettingsService,
  ) {}

  ngOnInit() {
    this.loadInvocations();
  }

  setTab(tab: AnalyzerTab) {
    this.activeTab.set(tab);
    if (tab !== 'invocations') {
      const groupBy = tab as 'feature' | 'agent' | 'workflow';
      this.loadSummary(groupBy);
    }
  }

  // ── Invocations ────────────────────────────────────────────────────────────
  loadInvocations() {
    this.invLoading.set(true);
    this.invError.set('');
    this.queryService.getTokenAnalyzerInvocations({
      page: this.invPage(),
      page_size: this.invPageSize,
      correlation_id: this.filterCorrelationId.trim() || undefined,
      search: this.filterSearch || undefined,
      status: this.filterStatus !== 'All' ? this.filterStatus : undefined,
      agent_name: this.filterAgentName || undefined,
      feature_id: this.filterFeatureId ?? undefined,
      date_from: this.filterDateFrom || undefined,
      date_to: this.filterDateTo || undefined,
    }).subscribe({
      next: (res) => {
        this.invocations.set(res.items);
        this.invTotal.set(res.total);
        this.invTotalPages.set(res.total_pages);
        this.invLoading.set(false);
      },
      error: () => {
        this.invError.set('Failed to load invocations.');
        this.invLoading.set(false);
      },
    });
  }

  applyFilters() {
    this.invPage.set(1);
    this.loadInvocations();
  }

  clearFilters() {
    this.filterCorrelationId = '';
    this.filterSearch = '';
    this.filterStatus = 'All';
    this.filterFeatureId = null;
    this.filterAgentName = '';
    this.filterDateFrom = '';
    this.filterDateTo = '';
    this.invPage.set(1);
    this.loadInvocations();
  }

  goToPage(p: number) {
    if (p >= 1 && p <= this.invTotalPages()) {
      this.invPage.set(p);
      this.loadInvocations();
    }
  }

  get pages(): number[] {
    return Array.from({ length: this.invTotalPages() }, (_, i) => i + 1);
  }

  // ── Summary ────────────────────────────────────────────────────────────────
  loadSummary(groupBy: 'feature' | 'agent' | 'workflow') {
    this.summaryLoading.set(true);
    this.queryService.getTokenAnalyzerSummary(groupBy).subscribe({
      next: (items) => {
        this.summaryItems.set(items);
        this.summaryLoading.set(false);
      },
      error: () => this.summaryLoading.set(false),
    });
  }

  // ── Log detail ────────────────────────────────────────────────────────────
  openLog(correlationId: string) {
    this.logDetail.set(null);
    this.expandedLogId.set(null);
    this.logLoading.set(true);
    this.showLogModal.set(true);
    this.queryService.getInvocationDetail(correlationId).subscribe({
      next: (detail) => {
        this.logDetail.set(detail);
        this.logLoading.set(false);
      },
      error: () => this.logLoading.set(false),
    });
  }

  closeLog() { this.showLogModal.set(false); }

  toggleLogStep(id: number) {
    this.expandedLogId.set(this.expandedLogId() === id ? null : id);
  }

  // ── Copy correlation ID ───────────────────────────────────────────────────
  copyCorrelationId(id: string) {
    navigator.clipboard.writeText(id).then(() => {
      this.copiedId.set(id);
      setTimeout(() => this.copiedId.set(null), 2000);
    });
  }

  // ── Display helpers ───────────────────────────────────────────────────────
  shortId(id: string): string {
    return id.slice(0, 8) + '…';
  }

  stepIcon(stepType: string): string {
    const map: Record<string, string> = {
      user_query:     'person',
      tool_call:      'build',
      agent_response: 'smart_toy',
    };
    return map[stepType] ?? 'circle';
  }

  stepLabel(stepType: string): string {
    const map: Record<string, string> = {
      user_query:     'User Query',
      tool_call:      'Tool Call',
      agent_response: 'Agent Response',
    };
    return map[stepType] ?? stepType;
  }

  agentLabel(name?: string): string {
    return name ? name.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase()) : '—';
  }

  formatMs(ms?: number): string {
    if (ms == null) return '—';
    if (ms >= 1000) return (ms / 1000).toFixed(2) + 's';
    return ms.toFixed(0) + 'ms';
  }

  formatTokens(n?: number): string {
    if (n == null) return '—';
    if (n >= 1_000_000) return (n / 1_000_000).toFixed(1) + 'M';
    if (n >= 1_000) return (n / 1_000).toFixed(1) + 'K';
    return n.toString();
  }

  estimateCost(item: { prompt_tokens?: number; candidates_tokens?: number; total_tokens?: number }): string {
    const val = this.settings.estimateCost(item.prompt_tokens, item.candidates_tokens, item.total_tokens);
    return this.settings.formatCost(val);
  }

  // ── Cost alert threshold ──────────────────────────────────────────────────
  readonly invAlertCutoff     = computed(() => this._alertCutoff(this.invocations()));
  readonly summaryAlertCutoff = computed(() => this._alertCutoff(this.summaryItems()));

  private _alertCutoff(
    items: Array<{ prompt_tokens?: number; candidates_tokens?: number; total_tokens?: number }>
  ): number | null {
    const { costAlertMode, costAlertValue } = this.settings.settings();
    if (costAlertMode === 'disabled' || !costAlertValue) return null;
    if (costAlertMode === 'absolute') return costAlertValue;

    const costs = items
      .map(i => this.settings.estimateCost(i.prompt_tokens, i.candidates_tokens, i.total_tokens))
      .filter((c): c is number => c !== null);
    if (!costs.length) return null;

    if (costAlertMode === 'pct_above_avg') {
      const avg = costs.reduce((a, b) => a + b, 0) / costs.length;
      return (costAlertValue / 100) * avg;
    }

    // top_percentile: sort ascending, pick value at the (1 - pct/100) index
    const sorted = [...costs].sort((a, b) => a - b);
    const idx = Math.max(0, Math.floor(sorted.length * (1 - costAlertValue / 100)));
    return sorted[idx];
  }

  isCostAlert(
    item: { prompt_tokens?: number; candidates_tokens?: number; total_tokens?: number },
    cutoff: number | null
  ): boolean {
    if (cutoff === null) return false;
    const val = this.settings.estimateCost(item.prompt_tokens, item.candidates_tokens, item.total_tokens);
    return val !== null && val > cutoff;
  }

  uniqueAgents(logs: InvocationLog[]): string[] {
    const seen = new Set<string>();
    for (const log of logs) {
      if (log.agent_name) seen.add(log.agent_name);
    }
    return Array.from(seen);
  }

  summaryGroupIcon(groupType: string): string {
    if (groupType.startsWith('feature')) return 'auto_awesome';
    if (groupType === 'agent') return 'smart_toy';
    if (groupType === 'workflow') return 'account_tree';
    return 'label';
  }

  get summaryTabLabel(): string {
    const t = this.activeTab();
    if (t === 'feature') return 'By Feature';
    if (t === 'agent')   return 'By Agent';
    return 'By Workflow';
  }
}
