import { Component, signal, OnInit, HostListener } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { forkJoin } from 'rxjs';
import { MonacoEditorModule } from 'ngx-monaco-editor-v2';
import { QueryService } from '../../services/query.service';
import { McpServer, AgentConfig, Workflow } from '../../models';

type ConfigTab = 'agents' | 'workflows' | 'mcp';

@Component({
  selector: 'app-configurations',
  standalone: true,
  imports: [CommonModule, FormsModule, MonacoEditorModule],
  templateUrl: './configurations.component.html',
  styleUrl: './configurations.component.scss',
})
export class ConfigurationsComponent implements OnInit {
  activeTab = signal<ConfigTab>('mcp');

  agents = signal<AgentConfig[]>([]);
  workflows = signal<Workflow[]>([]);
  servers = signal<McpServer[]>([]);
  loading = signal(true);
  error = signal('');
  restartNotice = signal(false);

  expandedServers = signal<Set<string>>(new Set());
  expandedTools = signal<Set<string>>(new Set());

  // ── Agent detail panel ────────────────────────────────────────────────────
  selectedAgent = signal<AgentConfig | null>(null);
  editingAgent = signal<string | null>(null);
  editingSections = signal<Array<{key: string; title: string; content: string}>>([]);
  sectionDrafts: Record<string, string> = {};
  sectionTitleDrafts: Record<string, string> = {};
  savingPrompt = signal(false);

  // Agent create/edit modal
  showAgentModal = signal(false);
  agentModalMode = signal<'add' | 'edit'>('add');
  agentFormName = '';
  agentFormDisplayName = '';
  agentFormDescription = '';
  agentFormRole = 'specialist';
  agentFormIcon = 'smart_toy';
  agentFormColor = '#1B4F8A';
  agentFormMcpServers = '';
  agentMcpDropdownOpen = false;
  agentMcpFilter = '';
  agentFormError = signal('');
  savingAgent = signal(false);
  confirmingDeleteAgent = signal<string | null>(null);
  deletingAgent = signal(false);

  // ── Workflow panel ────────────────────────────────────────────────────────
  selectedWorkflow = signal<Workflow | null>(null);
  showWorkflowModal = signal(false);
  workflowModalMode = signal<'add' | 'edit'>('add');
  workflowFormName = '';
  workflowFormCode = '';
  workflowFormDescription = '';
  workflowFormType = 'multi';
  workflowFormOrchestrator = '';
  workflowFormSpecialists = '';
  workflowSpecialistDropdownOpen = false;
  workflowSpecialistFilter = '';
  workflowFormError = signal('');
  savingWorkflow = signal(false);
  confirmingDeleteWorkflow = signal<number | null>(null);
  deletingWorkflow = signal(false);

  // ── MCP servers ───────────────────────────────────────────────────────────
  showModal = signal(false);
  modalMode = signal<'add' | 'edit'>('add');
  editingServerName = signal('');
  formName = '';
  formDisplayName = '';
  formDescription = '';
  formError = signal('');
  saving = signal(false);

  showCodeEditor = signal(false);
  codeEditorServer = signal<McpServer | null>(null);
  sourceCode = '';
  sourceLoading = signal(false);
  sourceSaving = signal(false);
  sourceError = signal('');
  private editorInstance: any = null;
  editorOptions = {
    theme: 'vs-dark', language: 'python', fontSize: 13,
    minimap: { enabled: false }, scrollBeyondLastLine: false,
    automaticLayout: true, lineNumbers: 'on', tabSize: 4, wordWrap: 'on',
  };

  confirmingDelete = signal<string | null>(null);
  deleting = signal(false);

  // ── Swagger import ────────────────────────────────────────────────────────
  swaggerExpanded = signal(false);
  swaggerInputMode: 'url' | 'paste' = 'url';
  swaggerUrl = '';
  swaggerPaste = '';
  swaggerGeneratedCode = '';
  swaggerToolNames: string[] = [];
  swaggerToolCount = signal(0);
  swaggerPreviewing = signal(false);
  swaggerLoadingStep = signal('');
  swaggerGenerationMethod = signal('');
  swaggerLlmNotes = signal<string | null>(null);
  private _loadingStepTimer: ReturnType<typeof setInterval> | null = null;
  swaggerError = signal('');
  swaggerAuthType: 'none' | 'bearer' | 'apikey' | 'basic' = 'none';
  swaggerAuthToken = '';
  swaggerAuthHeaderName = 'X-API-Key';
  swaggerAuthHeaderValue = '';
  swaggerAuthUsername = '';
  swaggerAuthPassword = '';
  swaggerAuthDetecting = signal(false);
  swaggerAuthDetected = signal(false);
  swaggerAuthMessage = '';

  constructor(private queryService: QueryService) {}

  ngOnInit() {
    forkJoin({
      agents: this.queryService.getAllAgents(),
      workflows: this.queryService.getWorkflows(),
      servers: this.queryService.getMcpServers(),
    }).subscribe({
      next: ({ agents, workflows, servers }) => {
        this.agents.set(agents);
        this.workflows.set(workflows);
        this.servers.set(servers);
        if (agents.length > 0) this.selectedAgent.set(agents[0]);
        if (workflows.length > 0) this.selectedWorkflow.set(workflows[0]);
        this.loading.set(false);
      },
      error: () => {
        this.error.set('Failed to load configuration. Ensure the backend is running.');
        this.loading.set(false);
      },
    });
  }

  // ── Tab ───────────────────────────────────────────────────────────────────
  setTab(tab: ConfigTab) { this.activeTab.set(tab); }

  // ── Agent helpers ─────────────────────────────────────────────────────────
  selectAgent(agent: AgentConfig) {
    this.selectedAgent.set(agent);
    this.editingAgent.set(null);
  }

  startEditAgent(agent: AgentConfig) {
    const secs = agent.sections.map(s => ({ key: s.key, title: s.title, content: s.content }));
    this.editingSections.set(secs);
    this.sectionDrafts = {};
    this.sectionTitleDrafts = {};
    secs.forEach(s => {
      this.sectionDrafts[s.key] = s.content;
      this.sectionTitleDrafts[s.key] = s.title;
    });
    this.editingAgent.set(agent.name);
  }

  cancelEditAgent() { this.editingAgent.set(null); }

  addSection() {
    const key = 'section_' + Date.now();
    this.editingSections.update(secs => [...secs, { key, title: 'New Section', content: '' }]);
    this.sectionDrafts[key] = '';
    this.sectionTitleDrafts[key] = 'New Section';
  }

  removeSection(key: string) {
    this.editingSections.update(secs => secs.filter(s => s.key !== key));
    delete this.sectionDrafts[key];
    delete this.sectionTitleDrafts[key];
  }

  trackByKey(_: number, s: {key: string}) { return s.key; }

  saveAgent(agentName: string) {
    this.savingPrompt.set(true);
    const sections = this.editingSections().map(s => ({
      key: s.key,
      title: this.sectionTitleDrafts[s.key] ?? s.title,
      content: this.sectionDrafts[s.key] ?? s.content,
      locked: false,
    }));
    this.queryService.updateAgent(agentName, { sections }).subscribe({
      next: (updated) => {
        this.agents.set(this.agents().map(a => a.name === agentName ? updated : a));
        this.selectedAgent.set(updated);
        this.editingAgent.set(null);
        this.savingPrompt.set(false);
      },
      error: () => { this.savingPrompt.set(false); },
    });
  }

  isEditing(agentName: string) { return this.editingAgent() === agentName; }

  agentRoleLabel(role: string) {
    return role === 'orchestrator' ? 'Orchestrator' : role === 'specialist' ? 'Specialist' : 'Standalone';
  }

  @HostListener('document:click', ['$event.target'])
  onDocumentClick(target: EventTarget | null) {
    const el = target as HTMLElement | null;
    if (!el?.closest('.mcp-multiselect')) {
      this.agentMcpDropdownOpen = false;
    }
    if (!el?.closest('.specialist-multiselect')) {
      this.workflowSpecialistDropdownOpen = false;
    }
  }

  get agentSelectedMcpList(): string[] {
    return this.agentFormMcpServers.split(',').map(s => s.trim()).filter(Boolean);
  }

  get filteredMcpServerNames(): string[] {
    const f = this.agentMcpFilter.toLowerCase();
    return this.servers().map(s => s.name).filter(n => !f || n.toLowerCase().includes(f));
  }

  isMcpSelected(name: string): boolean {
    return this.agentSelectedMcpList.includes(name);
  }

  toggleMcpServer(name: string): void {
    const selected = new Set(this.agentSelectedMcpList);
    selected.has(name) ? selected.delete(name) : selected.add(name);
    this.agentFormMcpServers = Array.from(selected).join(', ');
  }

  removeMcpServer(name: string): void {
    this.toggleMcpServer(name);
  }

  // ── Specialist agent multi-select helpers ─────────────────────────────────
  get workflowSelectedSpecialistList(): string[] {
    return this.workflowFormSpecialists.split(',').map(s => s.trim()).filter(Boolean);
  }

  get filteredSpecialistAgentNames(): string[] {
    const f = this.workflowSpecialistFilter.toLowerCase();
    return this.agents().map(a => a.name).filter(n => !f || n.toLowerCase().includes(f));
  }

  isSpecialistSelected(name: string): boolean {
    return this.workflowSelectedSpecialistList.includes(name);
  }

  toggleSpecialistAgent(name: string): void {
    const selected = new Set(this.workflowSelectedSpecialistList);
    selected.has(name) ? selected.delete(name) : selected.add(name);
    this.workflowFormSpecialists = Array.from(selected).join(', ');
  }

  removeSpecialistAgent(name: string): void {
    this.toggleSpecialistAgent(name);
  }

  // ── Agent CRUD modal ──────────────────────────────────────────────────────
  openAddAgentModal() {
    this.agentModalMode.set('add');
    this.agentFormName = '';
    this.agentFormDisplayName = '';
    this.agentFormDescription = '';
    this.agentFormRole = 'specialist';
    this.agentFormIcon = 'smart_toy';
    this.agentFormColor = '#1B4F8A';
    this.agentFormMcpServers = '';
    this.agentFormError.set('');
    this.showAgentModal.set(true);
  }

  openEditAgentModal(agent: AgentConfig) {
    this.agentModalMode.set('edit');
    this.agentFormName = agent.name;
    this.agentFormDisplayName = agent.display_name || agent.name.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
    this.agentFormDescription = agent.description || '';
    this.agentFormRole = agent.role;
    this.agentFormIcon = agent.icon;
    this.agentFormColor = agent.color;
    this.agentFormMcpServers = (agent.mcp_server_names || []).join(', ');
    this.agentFormError.set('');
    this.showAgentModal.set(true);
  }

  closeAgentModal() {
    this.agentMcpDropdownOpen = false;
    this.agentMcpFilter = '';
    this.showAgentModal.set(false);
  }

  saveAgentModal() {
    this.agentFormError.set('');
    const mcpServers = this.agentFormMcpServers.split(',').map(s => s.trim()).filter(Boolean);
    if (this.agentModalMode() === 'add') {
      if (!this.agentFormName.trim()) { this.agentFormError.set('Name is required.'); return; }
      if (!/^[a-z][a-z0-9_-]*$/.test(this.agentFormName)) {
        this.agentFormError.set('Name must use lowercase letters, digits, underscores, and hyphens only.');
        return;
      }
      this.savingAgent.set(true);
      this.queryService.createAgent({
        name: this.agentFormName.trim(),
        display_name: this.agentFormDisplayName.trim() || this.agentFormName.trim(),
        description: this.agentFormDescription.trim(),
        sections: [],
        role: this.agentFormRole,
        icon: this.agentFormIcon.trim() || 'smart_toy',
        color: this.agentFormColor || '#1B4F8A',
        mcp_server_names: mcpServers,
      }).subscribe({
        next: (agent) => {
          this.agents.set([...this.agents(), agent]);
          this.selectedAgent.set(agent);
          this.savingAgent.set(false);
          this.closeAgentModal();
        },
        error: (err) => {
          this.agentFormError.set(err.error?.detail ?? 'Failed to create agent.');
          this.savingAgent.set(false);
        },
      });
    } else {
      this.savingAgent.set(true);
      this.queryService.updateAgent(this.agentFormName, {
        display_name: this.agentFormDisplayName.trim() || undefined,
        description: this.agentFormDescription.trim(),
        role: this.agentFormRole,
        icon: this.agentFormIcon.trim() || 'smart_toy',
        color: this.agentFormColor || '#1B4F8A',
        mcp_server_names: mcpServers,
      }).subscribe({
        next: (updated) => {
          this.agents.set(this.agents().map(a => a.name === this.agentFormName ? updated : a));
          if (this.selectedAgent()?.name === this.agentFormName) this.selectedAgent.set(updated);
          this.savingAgent.set(false);
          this.closeAgentModal();
        },
        error: (err) => {
          this.agentFormError.set(err.error?.detail ?? 'Failed to update agent.');
          this.savingAgent.set(false);
        },
      });
    }
  }

  requestDeleteAgent(name: string) { this.confirmingDeleteAgent.set(name); }
  cancelDeleteAgent() { this.confirmingDeleteAgent.set(null); }

  confirmDeleteAgent(name: string) {
    this.deletingAgent.set(true);
    this.queryService.deleteAgent(name).subscribe({
      next: () => {
        const remaining = this.agents().filter(a => a.name !== name);
        this.agents.set(remaining);
        if (this.selectedAgent()?.name === name) {
          this.selectedAgent.set(remaining[0] ?? null);
        }
        this.confirmingDeleteAgent.set(null);
        this.deletingAgent.set(false);
      },
      error: (err) => {
        this.error.set(err.error?.detail ?? 'Failed to delete agent.');
        this.confirmingDeleteAgent.set(null);
        this.deletingAgent.set(false);
      },
    });
  }

  // ── Workflow helpers ──────────────────────────────────────────────────────
  selectWorkflow(wf: Workflow) { this.selectedWorkflow.set(wf); }

  openAddWorkflowModal() {
    this.workflowModalMode.set('add');
    this.workflowFormName = '';
    this.workflowFormCode = '';
    this.workflowFormDescription = '';
    this.workflowFormType = 'multi';
    this.workflowFormOrchestrator = '';
    this.workflowFormSpecialists = '';
    this.workflowSpecialistDropdownOpen = false;
    this.workflowSpecialistFilter = '';
    this.workflowFormError.set('');
    this.showWorkflowModal.set(true);
  }

  openEditWorkflowModal(wf: Workflow) {
    this.workflowModalMode.set('edit');
    this.workflowFormName = wf.name;
    this.workflowFormCode = wf.workflow_code || wf.name.toLowerCase().replace(/\s+/g, '_').replace(/[^a-z0-9_]/g, '');
    this.workflowFormDescription = wf.description || '';
    this.workflowFormType = wf.workflow_type;
    this.workflowFormOrchestrator = wf.orchestrator_agent_name || '';
    this.workflowFormSpecialists = (wf.specialist_agent_names || []).join(', ');
    this.workflowSpecialistDropdownOpen = false;
    this.workflowSpecialistFilter = '';
    this.workflowFormError.set('');
    this.showWorkflowModal.set(true);
  }

  closeWorkflowModal() {
    this.workflowSpecialistDropdownOpen = false;
    this.workflowSpecialistFilter = '';
    this.showWorkflowModal.set(false);
  }

  saveWorkflowModal() {
    this.workflowFormError.set('');
    if (!this.workflowFormName.trim()) { this.workflowFormError.set('Name is required.'); return; }
    const specialists = this.workflowFormSpecialists.split(',').map(s => s.trim()).filter(Boolean);
    this.savingWorkflow.set(true);
    const payload = {
      name: this.workflowFormName.trim(),
      workflow_code: this.workflowFormCode.trim() || undefined,
      description: this.workflowFormDescription.trim(),
      workflow_type: this.workflowFormType,
      orchestrator_agent_name: this.workflowFormOrchestrator.trim() || undefined,
      specialist_agent_names: specialists,
    };
    if (this.workflowModalMode() === 'add') {
      this.queryService.createWorkflow(payload as any).subscribe({
        next: (wf) => {
          this.workflows.set([...this.workflows(), wf]);
          this.selectedWorkflow.set(wf);
          this.savingWorkflow.set(false);
          this.closeWorkflowModal();
        },
        error: (err) => {
          this.workflowFormError.set(err.error?.detail ?? 'Failed to create workflow.');
          this.savingWorkflow.set(false);
        },
      });
    } else {
      const editing = this.selectedWorkflow();
      if (!editing) return;
      this.queryService.updateWorkflow(editing.id, payload as any).subscribe({
        next: (updated) => {
          this.workflows.set(this.workflows().map(w => w.id === updated.id ? updated : w));
          if (this.selectedWorkflow()?.id === updated.id) this.selectedWorkflow.set(updated);
          this.savingWorkflow.set(false);
          this.closeWorkflowModal();
        },
        error: (err) => {
          this.workflowFormError.set(err.error?.detail ?? 'Failed to update workflow.');
          this.savingWorkflow.set(false);
        },
      });
    }
  }

  requestDeleteWorkflow(id: number) { this.confirmingDeleteWorkflow.set(id); }
  cancelDeleteWorkflow() { this.confirmingDeleteWorkflow.set(null); }

  confirmDeleteWorkflow(id: number) {
    this.deletingWorkflow.set(true);
    this.queryService.deleteWorkflow(id).subscribe({
      next: () => {
        const remaining = this.workflows().filter(w => w.id !== id);
        this.workflows.set(remaining);
        if (this.selectedWorkflow()?.id === id) this.selectedWorkflow.set(remaining[0] ?? null);
        this.confirmingDeleteWorkflow.set(null);
        this.deletingWorkflow.set(false);
      },
      error: (err) => {
        this.error.set(err.error?.detail ?? 'Failed to delete workflow.');
        this.confirmingDeleteWorkflow.set(null);
        this.deletingWorkflow.set(false);
      },
    });
  }

  // ── Shared helpers ────────────────────────────────────────────────────────
  isSystem(entity: { is_deletable: boolean }) { return !entity.is_deletable; }

  get sortedAgents(): AgentConfig[] {
    return [...this.agents()].sort((a, b) => {
      const aSystem = !a.is_deletable ? 0 : 1;
      const bSystem = !b.is_deletable ? 0 : 1;
      return aSystem - bSystem;
    });
  }

  // ── MCP server helpers ────────────────────────────────────────────────────
  toggleServer(name: string) {
    const next = new Set(this.expandedServers());
    next.has(name) ? next.delete(name) : next.add(name);
    this.expandedServers.set(next);
  }
  isServerExpanded(name: string) { return this.expandedServers().has(name); }

  toggleTool(key: string) {
    const next = new Set(this.expandedTools());
    next.has(key) ? next.delete(key) : next.add(key);
    this.expandedTools.set(next);
  }
  isToolExpanded(key: string) { return this.expandedTools().has(key); }

  methodClass(method: string): string {
    const map: Record<string, string> = {
      GET: 'method-get', POST: 'method-post', PUT: 'method-put',
      PATCH: 'method-patch', DELETE: 'method-delete',
    };
    return map[method] ?? 'method-get';
  }

  openAddModal() {
    this.modalMode.set('add');
    this.editingServerName.set('');
    this.formName = ''; this.formDisplayName = ''; this.formDescription = '';
    this.formError.set('');
    this.swaggerExpanded.set(false);
    this._clearSwagger();
    this.showModal.set(true);
  }

  _clearSwagger() {
    this.swaggerUrl = '';
    this.swaggerPaste = '';
    this.swaggerGeneratedCode = '';
    this.swaggerToolNames = [];
    this.swaggerToolCount.set(0);
    this.swaggerGenerationMethod.set('');
    this.swaggerLlmNotes.set(null);
    this.swaggerLoadingStep.set('');
    if (this._loadingStepTimer) { clearInterval(this._loadingStepTimer); this._loadingStepTimer = null; }
    this.swaggerError.set('');
    this.swaggerAuthType = 'none';
    this.swaggerAuthToken = '';
    this.swaggerAuthHeaderName = 'X-API-Key';
    this.swaggerAuthHeaderValue = '';
    this.swaggerAuthUsername = '';
    this.swaggerAuthPassword = '';
    this.swaggerAuthDetecting.set(false);
    this.swaggerAuthDetected.set(false);
    this.swaggerAuthMessage = '';
  }

  onSwaggerUrlBlur() {
    const url = this.swaggerUrl.trim();
    if (!url) return;
    this.swaggerAuthDetecting.set(true);
    this.swaggerAuthDetected.set(false);
    this.queryService.detectSwaggerAuth({ url }).subscribe({
      next: (result) => this._applyDetectedAuth(result),
      error: () => this.swaggerAuthDetecting.set(false),
    });
  }

  onSwaggerPasteChange() {
    const spec = this.swaggerPaste.trim();
    if (!spec) return;
    this.swaggerAuthDetecting.set(true);
    this.swaggerAuthDetected.set(false);
    this.queryService.detectSwaggerAuth({ spec }).subscribe({
      next: (result) => this._applyDetectedAuth(result),
      error: () => this.swaggerAuthDetecting.set(false),
    });
  }

  _applyDetectedAuth(result: { auth_type: string; header_name: string | null; message: string }) {
    this.swaggerAuthType = (result.auth_type || 'none') as any;
    this.swaggerAuthHeaderName = result.header_name || 'X-API-Key';
    this.swaggerAuthMessage = result.message || '';
    this.swaggerAuthDetecting.set(false);
    this.swaggerAuthDetected.set(true);
  }

  get swaggerAuthLabel(): string {
    const map: Record<string, string> = {
      bearer: 'Bearer Token', apikey: `API Key (${this.swaggerAuthHeaderName})`,
      basic: 'Basic Auth', none: 'No Auth',
    };
    return map[this.swaggerAuthType] ?? 'Unknown';
  }

  toggleSwaggerSection() {
    const next = !this.swaggerExpanded();
    this.swaggerExpanded.set(next);
    if (!next) this._clearSwagger();
  }

  generateFromSwagger() {
    if (!this.formName.trim() || !this.formDisplayName.trim()) {
      this.swaggerError.set('Fill in Server Code and Server Name first.');
      return;
    }
    const url = this.swaggerInputMode === 'url' ? this.swaggerUrl.trim() : undefined;
    const spec = this.swaggerInputMode === 'paste' ? this.swaggerPaste.trim() : undefined;
    if (!url && !spec) {
      this.swaggerError.set('Enter a Swagger URL or paste the spec.');
      return;
    }
    this.swaggerError.set('');
    this.swaggerGeneratedCode = '';
    this.swaggerToolNames = [];
    this.swaggerToolCount.set(0);
    this.swaggerGenerationMethod.set('');
    this.swaggerLlmNotes.set(null);
    this.swaggerPreviewing.set(true);

    const steps = [
      'Fetching & parsing spec…',
      'Running engineering conversion…',
      'LLM enhancing & verifying…',
      'Finalising…',
    ];
    let stepIdx = 0;
    this.swaggerLoadingStep.set(steps[0]);
    this._loadingStepTimer = setInterval(() => {
      stepIdx = (stepIdx + 1) % steps.length;
      this.swaggerLoadingStep.set(steps[stepIdx]);
    }, 2500);

    this.queryService.previewFromSwagger({
      url,
      spec,
      name: this.formName.trim(),
      display_name: this.formDisplayName.trim(),
      description: this.formDescription.trim(),
      auth_type: this.swaggerAuthType,
      auth_token: this.swaggerAuthToken.trim() || undefined,
      auth_header_name: this.swaggerAuthHeaderName.trim() || undefined,
      auth_header_value: this.swaggerAuthHeaderValue.trim() || undefined,
      auth_username: this.swaggerAuthUsername.trim() || undefined,
      auth_password: this.swaggerAuthPassword || undefined,
    }).subscribe({
      next: (result) => {
        if (this._loadingStepTimer) { clearInterval(this._loadingStepTimer); this._loadingStepTimer = null; }
        this.swaggerGeneratedCode = result.source_code;
        this.swaggerToolNames = result.tool_names;
        this.swaggerToolCount.set(result.tool_count);
        this.swaggerGenerationMethod.set(result.generation_method ?? 'engineering');
        this.swaggerLlmNotes.set(result.llm_notes ?? null);
        if (result.detected_auth_type) {
          this._applyDetectedAuth({
            auth_type: result.detected_auth_type,
            header_name: result.detected_auth_header_name,
            message: result.detected_auth_message,
          });
        }
        this.swaggerPreviewing.set(false);
        this.swaggerLoadingStep.set('');
      },
      error: (err) => {
        if (this._loadingStepTimer) { clearInterval(this._loadingStepTimer); this._loadingStepTimer = null; }
        this.swaggerError.set(err.error?.detail ?? 'Failed to generate tools from spec.');
        this.swaggerPreviewing.set(false);
        this.swaggerLoadingStep.set('');
      },
    });
  }

  openEditModal(server: McpServer) {
    this.modalMode.set('edit');
    this.editingServerName.set(server.name);
    this.formName = server.name;
    this.formDisplayName = server.display_name;
    this.formDescription = server.description;
    this.formError.set('');
    this.showModal.set(true);
  }

  closeModal() { this.showModal.set(false); }

  saveModal() {
    this.formError.set('');
    if (this.modalMode() === 'add') {
      if (!this.formName.trim()) { this.formError.set('Server Code is required.'); return; }
      if (!/^[a-z][a-z0-9_-]*$/.test(this.formName)) {
        this.formError.set('Code must start with a letter and use only lowercase letters, digits, underscores, and hyphens.');
        return;
      }
    }
    if (!this.formDisplayName.trim()) { this.formError.set('Server Name is required.'); return; }
    this.saving.set(true);
    if (this.modalMode() === 'add') {
      this.queryService.createMcpServer({
        name: this.formName.trim(),
        display_name: this.formDisplayName.trim(),
        description: this.formDescription.trim(),
      }).subscribe({
        next: (server) => {
          if (this.swaggerGeneratedCode) {
            this.queryService.saveMcpSource(server.name, this.swaggerGeneratedCode).subscribe({
              next: (updated) => {
                this.servers.set([...this.servers(), updated]);
                this.saving.set(false);
                this.closeModal();
                this.restartNotice.set(true);
              },
              error: () => {
                this.servers.set([...this.servers(), server]);
                this.saving.set(false);
                this.closeModal();
              },
            });
          } else {
            this.servers.set([...this.servers(), server]);
            this.saving.set(false);
            this.closeModal();
          }
        },
        error: (err) => { this.formError.set(err.error?.detail ?? 'Failed to create server.'); this.saving.set(false); },
      });
    } else {
      this.queryService.updateMcpServer(this.editingServerName(), {
        display_name: this.formDisplayName.trim(),
        description: this.formDescription.trim(),
      }).subscribe({
        next: (updated) => {
          this.servers.set(this.servers().map(s => s.name === this.editingServerName() ? updated : s));
          this.saving.set(false); this.closeModal();
        },
        error: (err) => { this.formError.set(err.error?.detail ?? 'Failed to update server.'); this.saving.set(false); },
      });
    }
  }

  onEditorInit(editor: any) {
    this.editorInstance = editor;
    setTimeout(() => {
      editor.layout();
      if (this.sourceCode) editor.setValue(this.sourceCode);
    }, 50);
  }

  openCodeEditor(server: McpServer) {
    this.codeEditorServer.set(server);
    this.sourceCode = '';
    this.editorInstance = null;
    this.sourceError.set('');
    this.sourceLoading.set(true);
    this.showCodeEditor.set(true);
    this.queryService.getMcpSource(server.name).subscribe({
      next: ({ content }) => {
        this.sourceCode = content;
        this.sourceLoading.set(false);
      },
      error: () => { this.sourceError.set('Failed to load source file.'); this.sourceLoading.set(false); },
    });
  }

  closeCodeEditor() { this.editorInstance = null; this.showCodeEditor.set(false); }

  saveSource() {
    const server = this.codeEditorServer();
    if (!server) return;
    this.sourceSaving.set(true);
    this.queryService.saveMcpSource(server.name, this.sourceCode).subscribe({
      next: (updated) => {
        this.servers.set(this.servers().map(s => s.name === server.name ? updated : s));
        this.sourceSaving.set(false);
        this.closeCodeEditor();
        this.restartNotice.set(true);
      },
      error: () => { this.sourceError.set('Failed to save source file.'); this.sourceSaving.set(false); },
    });
  }

  get confirmingDeleteDisplayName(): string {
    const name = this.confirmingDelete();
    if (!name) return '';
    return this.servers().find(s => s.name === name)?.display_name ?? name;
  }

  requestDelete(name: string) { this.confirmingDelete.set(name); }
  cancelDelete() { this.confirmingDelete.set(null); }

  confirmDelete(name: string) {
    this.deleting.set(true);
    this.queryService.deleteMcpServer(name).subscribe({
      next: () => {
        this.servers.set(this.servers().filter(s => s.name !== name));
        this.confirmingDelete.set(null);
        this.deleting.set(false);
      },
      error: (err) => {
        this.error.set(err.error?.detail ?? 'Failed to delete server.');
        this.confirmingDelete.set(null);
        this.deleting.set(false);
      },
    });
  }
}
