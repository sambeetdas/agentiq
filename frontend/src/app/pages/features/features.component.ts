import { Component, signal, OnInit, ViewChild } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { QueryService } from '../../services/query.service';
import { QueryBoxComponent } from '../../components/query-box/query-box.component';
import { QueryHistoryComponent } from '../../components/query-history/query-history.component';
import { FilterPanelComponent } from '../../components/filter-panel/filter-panel.component';
import { AgentConfig, AIFeature, ApiToken, InvokeResponse, QueryRecord, Workflow, HistoryFilter } from '../../models';

type FeatureTab = 'query' | 'history' | 'api';

@Component({
  selector: 'app-features',
  standalone: true,
  imports: [CommonModule, FormsModule, QueryBoxComponent, QueryHistoryComponent, FilterPanelComponent],
  templateUrl: './features.component.html',
  styleUrl: './features.component.scss',
})
export class FeaturesComponent implements OnInit {
  @ViewChild(QueryBoxComponent) private queryBox!: QueryBoxComponent;

  features = signal<AIFeature[]>([]);
  workflows = signal<Workflow[]>([]);
  agents = signal<AgentConfig[]>([]);
  selectedFeature = signal<AIFeature | null>(null);
  loading = signal(true);
  error = signal('');

  // Feature workspace
  activeTab = signal<FeatureTab>('query');
  queryLoading = signal(false);
  queryResult = signal<InvokeResponse | null>(null);
  queryError = signal('');
  currentSessionId: string | undefined;

  // History
  records = signal<QueryRecord[]>([]);
  historyTotal = signal(0);
  historyPage = signal(1);
  historyTotalPages = signal(1);
  historyLoading = signal(false);
  showFilter = signal(false);
  searchQuery = signal('');
  activeFilter = signal<HistoryFilter>({});

  // API tab
  apiToken = signal<ApiToken | null>(null);
  apiTokenLoaded = signal(false);
  apiTokenVisible = signal(false);
  generatingToken = signal(false);
  copiedField = signal<string | null>(null);

  // View modal
  showViewModal = signal(false);
  viewingFeature = signal<AIFeature | null>(null);

  // Feature CRUD modal
  showFeatureModal = signal(false);
  featureModalMode = signal<'add' | 'edit'>('add');
  formName = '';
  formFeatureCode = '';
  formDescription = '';
  formIcon = 'search';
  formColor = '#CC2131';
  formFeatureType = 'workflow';
  formAgentName = '';
  formWorkflowId: number | null = null;
  formError = signal('');
  savingFeature = signal(false);
  confirmingDelete = signal<number | null>(null);
  deletingFeature = signal(false);

  constructor(private queryService: QueryService) {}

  ngOnInit() {
    this.queryService.getWorkflows().subscribe(wf => this.workflows.set(wf));
    this.queryService.getAllAgents().subscribe(agents => this.agents.set(agents));
    this.queryService.getFeatures().subscribe({
      next: (features) => {
        this.features.set(features);
        if (features.length > 0) this.selectFeature(features[0]);
        this.loading.set(false);
      },
      error: () => {
        this.error.set('Failed to load features.');
        this.loading.set(false);
      },
    });
  }

  selectFeature(feature: AIFeature) {
    this.selectedFeature.set(feature);
    this.activeTab.set('query');
    this.queryResult.set(null);
    this.queryError.set('');
    this.currentSessionId = undefined;
    this.historyPage.set(1);
    this.records.set([]);
    this.historyTotal.set(0);
    this.queryBox?.clear();
  }

  setTab(tab: FeatureTab) {
    this.activeTab.set(tab);
    if (tab === 'history') this.loadHistory();
    if (tab === 'api') this.loadApiToken();
  }

  // ── API Token management ──────────────────────────────────────────────────
  loadApiToken() {
    if (this.apiTokenLoaded()) return;
    this.queryService.getApiToken().subscribe({
      next: (t) => { this.apiToken.set(t); this.apiTokenLoaded.set(true); },
      error: () => this.apiTokenLoaded.set(true),
    });
  }

  generateToken() {
    this.generatingToken.set(true);
    this.queryService.generateApiToken().subscribe({
      next: (t) => {
        this.apiToken.set(t);
        this.apiTokenVisible.set(true);
        this.generatingToken.set(false);
      },
      error: () => this.generatingToken.set(false),
    });
  }

  copyText(text: string, field: string) {
    navigator.clipboard.writeText(text).then(() => {
      this.copiedField.set(field);
      setTimeout(() => this.copiedField.set(null), 2000);
    });
  }

  private get baseUrl(): string {
    return `${window.location.protocol}//${window.location.hostname}:8000`;
  }

  get apiEndpointUrl(): string {
    return `${this.baseUrl}/api/external/invoke`;
  }

  get tokenStatusUrl(): string {
    return `${this.baseUrl}/api/token`;
  }

  get tokenGenerateUrl(): string {
    return `${this.baseUrl}/api/token/generate`;
  }

  get getTokenExample(): string {
    return [
      `curl -X GET ${this.tokenStatusUrl} \\`,
      `  -H "Authorization: Bearer YOUR_SESSION_JWT"`,
    ].join('\n');
  }

  get generateTokenExample(): string {
    return [
      `curl -X POST ${this.tokenGenerateUrl} \\`,
      `  -H "Authorization: Bearer YOUR_SESSION_JWT"`,
    ].join('\n');
  }

  requestBodyExample(feature: AIFeature): string {
    return JSON.stringify({
      feature_code: feature.feature_code ?? 'your_feature_code',
      user_input: 'Your query here',
      session_id: 'optional-session-uuid',
      user_id: 'optional-caller-identifier',
    }, null, 2);
  }

  curlExample(feature: AIFeature): string {
    const url = this.apiEndpointUrl;
    const code = feature.feature_code ?? 'your_feature_code';
    return [
      `curl -X POST ${url} \\`,
      `  -H "Authorization: Bearer YOUR_API_TOKEN" \\`,
      `  -H "Content-Type: application/json" \\`,
      `  -d '{"feature_code":"${code}","user_input":"Your query here"}'`,
    ].join('\n');
  }

  responseExample(feature: AIFeature): string {
    return JSON.stringify({
      query: 'Your query here',
      response: 'Agent response text...',
      session_id: 'uuid-string',
      processing_time_ms: 1234.5,
      agent_name: 'query_agent',
      feature_id: feature.id,
      tools_executed: [{ tool_name: 'search_employee', agent_name: 'query_agent', status: 'success', duration_ms: 320 }],
    }, null, 2);
  }

  tokenDisplayValue(token: ApiToken): string {
    if (token.token === '__exists__') return '●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●';
    return this.apiTokenVisible() ? token.token : token.token.slice(0, 12) + '●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●●';
  }

  tokenIsNew(token: ApiToken): boolean {
    return token.token !== '__exists__';
  }

  onQuerySubmit(query: string) {
    const feature = this.selectedFeature();
    if (!feature) return;
    this.queryLoading.set(true);
    this.queryResult.set(null);
    this.queryError.set('');
    this.queryService.invoke(query, this.currentSessionId, feature.id).subscribe({
      next: (res) => {
        this.currentSessionId = res.session_id;
        this.queryResult.set(res);
        this.queryLoading.set(false);
      },
      error: (err) => {
        this.queryError.set(err.error?.detail ?? 'An error occurred. Please try again.');
        this.queryLoading.set(false);
      },
    });
  }

  newSession() {
    this.currentSessionId = undefined;
    this.queryResult.set(null);
    this.queryError.set('');
  }

  loadHistory() {
    const feature = this.selectedFeature();
    if (!feature) return;
    this.historyLoading.set(true);
    const filter = { ...this.activeFilter(), search: this.searchQuery() || undefined };
    this.queryService.getHistory(filter, this.historyPage(), 10, feature.id).subscribe({
      next: (res) => {
        this.records.set(res.items);
        this.historyTotal.set(res.total);
        this.historyTotalPages.set(res.total_pages);
        this.historyLoading.set(false);
      },
      error: () => this.historyLoading.set(false),
    });
  }

  onSearch(q: string) {
    this.searchQuery.set(q);
    this.historyPage.set(1);
    this.loadHistory();
  }

  onFilterApply(f: HistoryFilter) {
    this.activeFilter.set(f);
    this.showFilter.set(false);
    this.historyPage.set(1);
    this.loadHistory();
  }

  onPageChange(p: number) {
    this.historyPage.set(p);
    this.loadHistory();
  }

  onDeleteRecord(id: number) {
    this.queryService.deleteRecord(id).subscribe(() => this.loadHistory());
  }

  onRerun(query: string) {
    this.activeTab.set('query');
    this.onQuerySubmit(query);
  }

  // ── Feature CRUD ──────────────────────────────────────────────────────────
  openAddModal() {
    this.featureModalMode.set('add');
    this.formName = ''; this.formFeatureCode = ''; this.formDescription = '';
    this.formIcon = 'search'; this.formColor = '#CC2131';
    this.formFeatureType = 'workflow';
    this.formAgentName = ''; this.formWorkflowId = null;
    this.formError.set('');
    this.showFeatureModal.set(true);
  }

  openEditModal(feature: AIFeature) {
    this.featureModalMode.set('edit');
    this.formName = feature.name;
    this.formFeatureCode = feature.feature_code || '';
    this.formDescription = feature.description || '';
    this.formIcon = feature.icon;
    this.formColor = feature.color;
    this.formFeatureType = feature.feature_type;
    this.formAgentName = feature.agent_name || '';
    this.formWorkflowId = feature.workflow_id ?? null;
    this.formError.set('');
    this.showFeatureModal.set(true);
  }

  onFormNameChange() {
    if (!this.formFeatureCode && this.featureModalMode() === 'add') {
      this.formFeatureCode = this.formName.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');
    }
  }

  closeModal() { this.showFeatureModal.set(false); }

  saveModal() {
    this.formError.set('');
    if (!this.formName.trim()) { this.formError.set('Name is required.'); return; }
    if (!this.formFeatureCode.trim()) { this.formError.set('Feature code is required.'); return; }
    if (!/^[a-z][a-z0-9_]*$/.test(this.formFeatureCode)) {
      this.formError.set('Feature code must start with a letter and use only lowercase letters, digits, and underscores.');
      return;
    }
    const payload = {
      name: this.formName.trim(),
      feature_code: this.formFeatureCode.trim(),
      description: this.formDescription.trim(),
      icon: this.formIcon.trim() || 'search',
      color: this.formColor || '#CC2131',
      feature_type: this.formFeatureType,
      agent_name: this.formFeatureType === 'agent' ? this.formAgentName.trim() || undefined : undefined,
      workflow_id: this.formFeatureType === 'workflow' ? this.formWorkflowId ?? undefined : undefined,
    };
    this.savingFeature.set(true);
    if (this.featureModalMode() === 'add') {
      this.queryService.createFeature(payload as any).subscribe({
        next: (f) => {
          this.features.set([...this.features(), f]);
          this.selectFeature(f);
          this.savingFeature.set(false);
          this.closeModal();
        },
        error: (err) => {
          this.formError.set(err.error?.detail ?? 'Failed to create feature.');
          this.savingFeature.set(false);
        },
      });
    } else {
      const editing = this.selectedFeature();
      if (!editing) return;
      this.queryService.updateFeature(editing.id, payload as any).subscribe({
        next: (updated) => {
          this.features.set(this.features().map(f => f.id === updated.id ? updated : f));
          if (this.selectedFeature()?.id === updated.id) this.selectedFeature.set(updated);
          this.savingFeature.set(false);
          this.closeModal();
        },
        error: (err) => {
          this.formError.set(err.error?.detail ?? 'Failed to update feature.');
          this.savingFeature.set(false);
        },
      });
    }
  }

  requestDelete(id: number) { this.confirmingDelete.set(id); }
  cancelDelete() { this.confirmingDelete.set(null); }

  confirmDeleteFeature(id: number) {
    this.deletingFeature.set(true);
    this.queryService.deleteFeature(id).subscribe({
      next: () => {
        const remaining = this.features().filter(f => f.id !== id);
        this.features.set(remaining);
        if (this.selectedFeature()?.id === id) {
          this.selectedFeature.set(remaining[0] ?? null);
          if (remaining[0]) this.selectFeature(remaining[0]);
        }
        this.confirmingDelete.set(null);
        this.deletingFeature.set(false);
      },
      error: (err) => {
        this.error.set(err.error?.detail ?? 'Failed to delete feature.');
        this.confirmingDelete.set(null);
        this.deletingFeature.set(false);
      },
    });
  }

  isSystem(entity: { is_deletable: boolean }): boolean { return !entity.is_deletable; }

  get sortedFeatures(): AIFeature[] {
    return [...this.features()].sort((a, b) => {
      const aSystem = !a.is_deletable ? 0 : 1;
      const bSystem = !b.is_deletable ? 0 : 1;
      return aSystem - bSystem;
    });
  }

  openViewModal(feature: AIFeature) {
    this.viewingFeature.set(feature);
    this.showViewModal.set(true);
  }

  closeViewModal() { this.showViewModal.set(false); }

  workflowName(id?: number): string {
    if (!id) return '—';
    return this.workflows().find(w => w.id === id)?.name ?? `Workflow #${id}`;
  }

  featureTypeBadge(f: AIFeature): string {
    if (f.feature_type === 'workflow') return this.workflowName(f.workflow_id);
    return f.agent_name ?? '—';
  }
}
