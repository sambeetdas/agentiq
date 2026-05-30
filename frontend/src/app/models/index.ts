export interface User {
  id: number;
  email: string;
  full_name: string;
  role: string;
}

export interface ToolExecution {
  tool_name: string;
  agent_name: string;
  status: string;
  duration_ms: number;
}

export interface InvokeResponse {
  query: string;
  session_id: string;
  response: string;
  processing_time_ms: number;
  tools_executed: ToolExecution[];
  agent_name: string;
  feature_id?: number;
  prompt_tokens?:     number;
  candidates_tokens?: number;
  total_tokens?:      number;
}

export interface QueryRecord {
  id: number;
  session_id: string;
  query: string;
  response?: string;
  tools_executed?: string;
  processing_time_ms?: number;
  status: string;
  feature_id?: number;
  correlation_id?: string;
  created_at: string;
  prompt_tokens?:     number;
  candidates_tokens?: number;
  total_tokens?:      number;
}

// ── Token Analyzer ────────────────────────────────────────────────────────────

export interface InvocationLog {
  id:             number;
  correlation_id: string;
  feature_id?:    number;
  step_order:     number;
  step_type:      string;
  agent_name?:    string;
  step_name?:     string;
  input_text?:    string;
  output_text?:   string;
  status:         string;
  duration_ms?:   number;
  created_at:     string;
}

export interface TokenAnalyzerInvocation {
  correlation_id:     string;
  feature_id?:        number;
  feature_name?:      string;
  feature_type?:      string;
  agent_name?:        string;
  workflow_name?:     string;
  query:              string;
  status:             string;
  prompt_tokens?:     number;
  candidates_tokens?: number;
  total_tokens?:      number;
  processing_time_ms?: number;
  step_count:         number;
  created_at:         string;
}

export interface TokenAnalyzerInvocationDetail {
  correlation_id:     string;
  query:              string;
  agent_name?:        string;
  feature_name?:      string;
  status:             string;
  prompt_tokens?:     number;
  candidates_tokens?: number;
  total_tokens?:      number;
  processing_time_ms?: number;
  created_at:         string;
  logs:               InvocationLog[];
}

export interface TokenAnalyzerSummaryItem {
  group_key:         string;
  group_label:       string;
  group_type:        string;
  query_count:       number;
  prompt_tokens:     number;
  candidates_tokens: number;
  total_tokens:      number;
}

export interface TokenAnalyzerListResponse {
  items:       TokenAnalyzerInvocation[];
  total:       number;
  page:        number;
  page_size:   number;
  total_pages: number;
}

export interface QueryHistoryResponse {
  items: QueryRecord[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface HistoryFilter {
  search?: string;
  status?: string;
  date_from?: string;
  date_to?: string;
}

export interface McpArg {
  name: string;
  description: string;
}

export interface McpTool {
  name: string;
  description: string;
  method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  args: McpArg[];
}

export interface McpServer {
  name: string;
  display_name: string;
  description: string;
  tool_count: number;
  tools: McpTool[];
}

export interface DayBucket  { date: string; count: number; }
export interface TimeBucket { date: string; avg_ms: number; }
export interface ToolStat   { tool: string; count: number; }
export interface McpStat    { server: string; tool_count: number; }

export interface AgentTokenStat {
  agent_name:        string;
  total_tokens:      number;
  prompt_tokens:     number;
  candidates_tokens: number;
  query_count:       number;
}

export interface FeatureTokenStat {
  feature_id:        number;
  feature_name:      string;
  total_tokens:      number;
  prompt_tokens:     number;
  candidates_tokens: number;
  query_count:       number;
}

export interface AnalyticsResponse {
  total: number;
  today: number;
  week: number;
  success: number;
  error: number;
  success_rate: number;
  avg_processing_ms: number;
  queries_per_day: DayBucket[];
  avg_time_per_day: TimeBucket[];
  top_tools: ToolStat[];
  mcp_servers: McpStat[];
  total_tokens:      number;
  tokens_by_agent:   AgentTokenStat[];
  tokens_by_feature: FeatureTokenStat[];
}

export interface PromptSection {
  key: string;
  title: string;
  content: string;
  locked: boolean;
}

export interface AgentConfig {
  name: string;           // agent_name — machine code (e.g. query_agent)
  display_name: string;   // human-readable label (e.g. "Query Agent")
  description: string;
  instruction: string;
  sections: PromptSection[];
  role: 'orchestrator' | 'specialist' | 'standalone';
  icon: string;
  color: string;
  mcp_server_names: string[];
  is_deletable: boolean;
}

export interface Workflow {
  id: number;
  name: string;           // Workflow Name (display)
  workflow_code?: string; // Workflow Code (machine identifier)
  description?: string;
  workflow_type: 'single' | 'multi' | 'sequential';
  orchestrator_agent_name?: string;
  specialist_agent_names: string[];
  is_deletable: boolean;
  created_at: string;
}

export interface AIFeature {
  id: number;
  name: string;
  feature_code?: string;
  description?: string;
  icon: string;
  color: string;
  feature_type: 'agent' | 'workflow';
  agent_name?: string;
  workflow_id?: number;
  is_active: boolean;
  sort_order: number;
  is_deletable: boolean;
  created_at: string;
}

export interface ApiToken {
  token: string;
  created_at: string;
}
