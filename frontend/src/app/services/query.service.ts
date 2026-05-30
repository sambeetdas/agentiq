import { Injectable } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import {
  InvokeResponse, QueryHistoryResponse, HistoryFilter, McpServer,
  AgentConfig, User, AnalyticsResponse, Workflow, AIFeature, ApiToken,
  TokenAnalyzerListResponse, TokenAnalyzerInvocationDetail, TokenAnalyzerSummaryItem,
} from '../models';

@Injectable({ providedIn: 'root' })
export class QueryService {
  constructor(private http: HttpClient) {}

  invoke(query: string, sessionId?: string, featureId?: number) {
    return this.http.post<InvokeResponse>('/api/invoke', {
      query,
      session_id: sessionId ?? null,
      feature_id: featureId ?? null,
    });
  }

  getHistory(filter: HistoryFilter = {}, page = 1, pageSize = 10, featureId?: number) {
    let params = new HttpParams().set('page', page).set('page_size', pageSize);
    if (filter.search) params = params.set('search', filter.search);
    if (filter.status && filter.status !== 'All') params = params.set('status', filter.status);
    if (filter.date_from) params = params.set('date_from', filter.date_from);
    if (filter.date_to) params = params.set('date_to', filter.date_to);
    if (featureId != null) params = params.set('feature_id', featureId);
    return this.http.get<QueryHistoryResponse>('/api/history', { params });
  }

  deleteRecord(id: number) {
    return this.http.delete(`/api/history/${id}`);
  }

  // ── MCP Servers ───────────────────────────────────────────────────────────
  getMcpServers() { return this.http.get<McpServer[]>('/api/mcp'); }
  createMcpServer(data: { name: string; display_name: string; description: string }) {
    return this.http.post<McpServer>('/api/mcp', data);
  }
  updateMcpServer(name: string, data: { display_name: string; description: string }) {
    return this.http.put<McpServer>(`/api/mcp/${name}`, data);
  }
  deleteMcpServer(name: string) { return this.http.delete(`/api/mcp/${name}`); }
  getMcpSource(name: string) { return this.http.get<{ content: string }>(`/api/mcp/${name}/source`); }
  saveMcpSource(name: string, content: string) {
    return this.http.put<McpServer>(`/api/mcp/${name}/source`, { content });
  }
  previewFromSwagger(data: {
    url?: string; spec?: string; name: string; display_name: string; description: string;
    auth_type?: string; auth_token?: string;
    auth_header_name?: string; auth_header_value?: string;
    auth_username?: string; auth_password?: string;
  }) {
    return this.http.post<{
      source_code: string; tool_count: number; tool_names: string[];
      detected_auth_type: string; detected_auth_header_name: string | null; detected_auth_message: string;
      generation_method: string; llm_notes: string | null;
    }>('/api/mcp/preview-from-swagger', data);
  }

  detectSwaggerAuth(data: { url?: string; spec?: string }) {
    return this.http.post<{ auth_type: string; header_name: string | null; message: string }>(
      '/api/mcp/detect-swagger-auth', data
    );
  }

  // ── Agents ────────────────────────────────────────────────────────────────
  getAllAgents() { return this.http.get<AgentConfig[]>('/api/agent/all'); }
  getAgentByName(name: string) { return this.http.get<AgentConfig>(`/api/agent/${name}`); }
  createAgent(data: {
    name: string; display_name?: string; description: string; sections: any[];
    role: string; icon: string; color: string; mcp_server_names: string[];
  }) { return this.http.post<AgentConfig>('/api/agent', data); }
  updateAgent(name: string, data: {
    display_name?: string; description?: string;
    sections?: { key: string; title: string; content: string; locked: boolean }[];
    role?: string; icon?: string; color?: string; mcp_server_names?: string[];
  }) { return this.http.put<AgentConfig>(`/api/agent/${name}`, data); }
  deleteAgent(name: string) { return this.http.delete(`/api/agent/${name}`); }

  // ── Workflows ─────────────────────────────────────────────────────────────
  getWorkflows() { return this.http.get<Workflow[]>('/api/workflows'); }
  createWorkflow(data: {
    name: string; workflow_code?: string; description: string; workflow_type: string;
    orchestrator_agent_name?: string; specialist_agent_names: string[];
  }) { return this.http.post<Workflow>('/api/workflows', data); }
  updateWorkflow(id: number, data: {
    name?: string; workflow_code?: string; description?: string; workflow_type?: string;
    orchestrator_agent_name?: string; specialist_agent_names?: string[];
  }) { return this.http.put<Workflow>(`/api/workflows/${id}`, data); }
  deleteWorkflow(id: number) { return this.http.delete(`/api/workflows/${id}`); }

  // ── AI Features ───────────────────────────────────────────────────────────
  getFeatures() { return this.http.get<AIFeature[]>('/api/features'); }
  createFeature(data: {
    name: string; feature_code: string; description: string; icon: string; color: string;
    feature_type: string; agent_name?: string; workflow_id?: number; sort_order?: number;
  }) { return this.http.post<AIFeature>('/api/features', data); }
  updateFeature(id: number, data: {
    name?: string; feature_code?: string; description?: string; icon?: string; color?: string;
    feature_type?: string; agent_name?: string; workflow_id?: number;
    is_active?: boolean; sort_order?: number;
  }) { return this.http.put<AIFeature>(`/api/features/${id}`, data); }
  deleteFeature(id: number) { return this.http.delete(`/api/features/${id}`); }

  // ── API Tokens ────────────────────────────────────────────────────────────
  getApiToken() { return this.http.get<ApiToken | null>('/api/token'); }
  generateApiToken() { return this.http.post<ApiToken>('/api/token/generate', {}); }

  // ── Analytics / Users ─────────────────────────────────────────────────────
  getAnalytics() { return this.http.get<AnalyticsResponse>('/api/analytics'); }
  getUsers() { return this.http.get<User[]>('/api/users'); }
  createUser(data: { email: string; full_name: string; password: string; role: string }) {
    return this.http.post<User>('/api/users', data);
  }
  deleteUser(id: number) { return this.http.delete(`/api/users/${id}`); }

  // ── Token Analyzer (admin only) ───────────────────────────────────────────
  getTokenAnalyzerInvocations(filters: {
    page?: number; page_size?: number;
    feature_id?: number; agent_name?: string;
    status?: string; date_from?: string; date_to?: string;
    search?: string; correlation_id?: string;
  } = {}) {
    let params = new HttpParams()
      .set('page', filters.page ?? 1)
      .set('page_size', filters.page_size ?? 20);
    if (filters.correlation_id) params = params.set('correlation_id', filters.correlation_id);
    if (filters.feature_id != null) params = params.set('feature_id', filters.feature_id);
    if (filters.agent_name)  params = params.set('agent_name', filters.agent_name);
    if (filters.status && filters.status !== 'All') params = params.set('status', filters.status);
    if (filters.date_from)   params = params.set('date_from', filters.date_from);
    if (filters.date_to)     params = params.set('date_to', filters.date_to);
    if (filters.search)      params = params.set('search', filters.search);
    return this.http.get<TokenAnalyzerListResponse>('/api/token-analyzer/invocations', { params });
  }

  getInvocationDetail(correlationId: string) {
    return this.http.get<TokenAnalyzerInvocationDetail>(`/api/token-analyzer/invocations/${correlationId}`);
  }

  getTokenAnalyzerSummary(groupBy: 'feature' | 'agent' | 'workflow' = 'feature') {
    const params = new HttpParams().set('group_by', groupBy);
    return this.http.get<TokenAnalyzerSummaryItem[]>('/api/token-analyzer/summary', { params });
  }

  // Legacy compat
  updateAgentPromptByName(name: string, sections: { key: string; title: string; content: string; locked: boolean }[]) {
    return this.updateAgent(name, { sections });
  }
  updateAgentPrompt(sections: { key: string; title: string; content: string; locked: boolean }[]) {
    return this.updateAgent('query_agent', { sections });
  }
  getAgentConfig() { return this.http.get<AgentConfig>('/api/agent'); }
}
